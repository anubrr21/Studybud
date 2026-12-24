import random
import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from . import messaging, push, study, world
from .models import Buddy, Capsule, ExamPlan, Heist, HeistCrew, StudySession, Trip, WarPoint
from .world import now_ms

ROLES = {
    'lookout': ('Lookout', 'Everyone gets 40 seconds away before the alarm moves, not 20.', ''),
    'hacker': ('Hacker', 'Once per heist, takes 25 off the alarm.', 'Hack the alarm'),
    'cracker': ('Safecracker', 'Once per heist, freezes the alarm for 3 minutes.', 'Freeze the alarm'),
    'driver': ('Driver', 'Raises the alarm at half speed when away.', ''),
    'muscle': ('Muscle', 'The alarm can reach 130 before you’re caught, not 100.', ''),
}
VAULTS = ['The Midnight Bank', 'The Museum of Naps', 'The Exam Office', 'The Golden Library', 'The Diamond Tower', 'The Last Train Vault']
LOST_TOUCH = 50000


def _away_cost(member, until, roles, frozen):
    start = member.away or (member.seen if until - member.seen > LOST_TOUCH else 0)
    if not start or until <= start:
        return 0
    counted = until - start - (40000 if 'lookout' in roles else 20000)
    overlap = max(0, min(until, frozen) - max(start, frozen - 180000)) if frozen else 0
    counted = max(0, counted - overlap)
    return counted / 3000 * (.5 if member.role == 'driver' else 1)


def alarm_of(heist, crew, until):
    roles = {c.role for c in crew}
    return heist.alarm + sum(_away_cost(c, until, roles, heist.frozen) for c in crew)


def limit_of(crew):
    return 130 if any(c.role == 'muscle' for c in crew) else 100


def with_heist(heist_id, user, act=None):
    with transaction.atomic():
        heist = Heist.objects.select_for_update(of=('self',)).get(id=heist_id, chat__participants=user)
        crew = list(heist.crew.all())
        ended = _judge(heist, crew)
        out = act(heist, crew) if act and not ended else None
        crew = list(heist.crew.select_related('user'))
    if ended:
        messaging.push(messaging.member_ids(heist.chat_id), t='heist', id=heist.id, what='end')
        if heist.state == 'won':
            push.notify([c.user_id for c in crew if c.user_id != user.id], 'play', f'{heist.name} is cracked 💎',
                        'Your crew made it out clean. Come and see what you unlocked.', f'/heist/{heist.id}/', topic=f'heist-{heist.id}')
    return heist, crew, out


def _judge(heist, crew):
    if heist.state != 'running':
        return False
    until = min(now_ms(), heist.ends)
    alarm = alarm_of(heist, crew, until)
    if alarm >= limit_of(crew):
        heist.state, heist.alarm = 'lost', limit_of(crew)
    elif now_ms() >= heist.ends:
        heist.state, heist.alarm = 'won', alarm
    else:
        return False
    heist.save(update_fields=['state', 'alarm'])
    return True


def heist_json(heist, crew, user):
    looks, now = world.buddies([c.user_id for c in crew]), now_ms()
    running = heist.state == 'running'
    roles = {c.role for c in crew}
    return {
        'id': heist.id, 'name': heist.name, 'minutes': heist.minutes, 'state': heist.state, 'now': now, 'starts': heist.starts, 'ends': heist.ends,
        'alarm': round(alarm_of(heist, crew, now) if running else heist.alarm, 1), 'limit': limit_of(crew), 'frozen': heist.frozen, 'host': heist.host_id,
        'grace': 40 if 'lookout' in roles else 20,
        'crew': [{'id': c.user_id, 'name': c.user.username, 'role': c.role, 'buddy': looks[c.user_id], 'slips': c.slips, 'used': c.used, 'me': c.user_id == user.id,
                  'away': bool(running and (c.away or now - c.seen > LOST_TOUCH)), 'ready': now - c.seen < LOST_TOUCH} for c in crew],
        'roles': {k: {'name': v[0], 'does': v[1], 'button': v[2]} for k, v in ROLES.items()},
    }


def heist_act(action, user, role=''):
    def act(heist, crew):
        me, now = next((c for c in crew if c.user_id == user.id), None), now_ms()
        if action == 'join' and heist.state == 'waiting' and role in ROLES:
            if any(c.role == role and c.user_id != user.id for c in crew):
                return 'Someone just took that role.'
            HeistCrew.objects.update_or_create(heist=heist, user=user, defaults={'role': role, 'seen': now})
            return 'news'
        if not me:
            return 'Pick a role first.'
        if action == 'leave' and heist.state == 'waiting':
            me.delete()
            return 'news'
        if action == 'here':
            back = bool(me.away or now - me.seen > LOST_TOUCH)
            if heist.state == 'running' and back:
                cost = _away_cost(me, now, {c.role for c in crew}, heist.frozen)
                if cost:
                    heist.alarm += cost
                    me.slips += 1
                    heist.save(update_fields=['alarm'])
            me.seen, me.away = now, 0
            me.save(update_fields=['seen', 'away', 'slips'])
            return 'news' if back else None
        if action == 'away' and heist.state == 'running' and not me.away:
            me.away = now
            me.save(update_fields=['away'])
            return 'news'
        if action == 'start' and heist.state == 'waiting' and heist.host_id == user.id:
            here = [c for c in crew if now - c.seen < LOST_TOUCH]
            if len(here) < 2:
                return 'You need at least two people here, each with a role.'
            heist.crew.exclude(id__in=[c.id for c in here]).delete()
            heist.crew.update(seen=now + 5000, away=0)
            heist.state, heist.starts, heist.ends = 'running', now + 5000, now + 5000 + heist.minutes * 60000
            heist.save(update_fields=['state', 'starts', 'ends'])
            return 'news'
        if action == 'power' and heist.state == 'running' and not me.used and me.role in ('hacker', 'cracker'):
            if me.role == 'hacker':
                for c in crew:
                    cost = _away_cost(c, now, {x.role for x in crew}, heist.frozen)
                    if cost and c.user_id != me.user_id:
                        heist.alarm += cost
                        c.away = now - (40000 if any(x.role == 'lookout' for x in crew) else 20000)
                        c.save(update_fields=['away'])
                heist.alarm = max(0, heist.alarm - 25)
            else:
                heist.frozen = now + 180000
            me.used = True
            heist.save(update_fields=['alarm', 'frozen'])
            me.save(update_fields=['used'])
            return 'news'
        return None
    return act


HOUSES = [('Lantern', '#e0a21e'), ('Comet', '#d6427a'), ('Fern', '#2b9a5b'), ('Anchor', '#2f7be0')]
BUILDINGS = ['Library', 'Science block', 'Clock tower', 'Hostel', 'Arts house', 'Lab tower', 'Old hall', 'Night canteen']


def monday(day=None):
    day = day or timezone.localdate()
    return day - timedelta(days=day.weekday())


def war(week=None):
    rows = WarPoint.objects.filter(week=week or monday()).values('building', 'house').annotate(n=Sum('minutes'))
    score = [[0] * len(HOUSES) for _ in BUILDINGS]
    for r in rows:
        if r['building'] < len(BUILDINGS) and r['house'] < len(HOUSES):
            score[r['building']][r['house']] = r['n']
    owners = [s.index(max(s)) if max(s) and s.count(max(s)) == 1 else None for s in score]
    return {'score': score, 'owners': owners}


def winner(week):
    w = war(week)
    table = [(w['owners'].count(h), sum(s[h] for s in w['score']), h) for h in range(len(HOUSES))]
    best = max(table)
    return best[2] if best[1] else None


def war_json(user):
    week, mine = monday(), Buddy.objects.filter(user=user).first()
    house = mine.house if mine else None
    names = dict(WarPoint.objects.filter(week=week, house=house).values_list('user__username').annotate(n=Sum('minutes'))) if house is not None else {}
    counts = dict(Buddy.objects.exclude(house=None).values_list('house').annotate(n=Count('id')))
    end = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=7 - timezone.localdate().weekday())
    return {**war(week), 'houses': [{'name': n, 'colour': c, 'people': counts.get(i, 0)} for i, (n, c) in enumerate(HOUSES)], 'buildings': BUILDINGS,
            'house': house, 'target': mine.target if mine else 0, 'flag': winner(week - timedelta(days=7)), 'ends': int(end.timestamp() * 1000),
            'heroes': sorted(names.items(), key=lambda kv: -kv[1])[:6]}


def flags():
    return {'owners': war()['owners'], 'flag': winner(monday() - timedelta(days=7)), 'colours': [c for _, c in HOUSES], 'names': [n for n, _ in HOUSES]}


def join_house(user):
    mine, _ = Buddy.objects.get_or_create(user=user)
    if mine.house is None:
        counts = dict(Buddy.objects.exclude(house=None).values_list('house').annotate(n=Count('id')))
        low = min(counts.get(h, 0) for h in range(len(HOUSES)))
        mine.house = random.choice([h for h in range(len(HOUSES)) if counts.get(h, 0) == low])
        mine.save(update_fields=['house'])
    return mine.house


def fight_for(user, minutes):
    mine = Buddy.objects.filter(user=user).exclude(house=None).first()
    if not mine:
        return None
    week, building = monday(), min(mine.target, len(BUILDINGS) - 1)
    with transaction.atomic():
        before = war(week)['owners'][building]
        row, _ = WarPoint.objects.get_or_create(week=week, building=building, user=user, defaults={'house': mine.house})
        row = WarPoint.objects.select_for_update().get(id=row.id)
        row.minutes += minutes
        row.save(update_fields=['minutes'])
        after = war(week)['owners'][building]
    taken = after == mine.house and before != after
    messaging.push_live(t='war', building=building, owner=after, taken=taken, who=user.username, house=mine.house)
    return {'building': BUILDINGS[building], 'house': HOUSES[mine.house][0], 'taken': taken}


PLACES = {
    'meadow': ('Paper Meadow', 10, 'A paper kite', 'The grass here is folded by hand. I fell over twice.'),
    'harbour': ('Teapot Harbour', 10, 'A tiny lighthouse', 'The boats run on steam. The steam smells of chai.'),
    'noodle': ('Noodle Street', 10, 'A neon bowl', 'I ate one noodle. It was eleven metres long.'),
    'mushroom': ('Mushroom Wood', 10, 'A mushroom lamp', 'The mushrooms hum. I hummed back.'),
    'cloud': ('Cloud Station', 25, 'A station clock', 'Every train here is late. Nobody minds.'),
    'cactus': ('Cactus Flats', 25, 'A friendly cactus', 'Do not hug the locals. I know that now.'),
    'lake': ('Lantern Lake', 25, 'A paper lantern', 'I let one lantern go and made a wish about your exam.'),
    'snow': ('Snowglobe Peak', 25, 'A snow globe', 'If you look up, someone enormous is holding us.'),
    'whale': ('Whale Bay', 50, 'A little whale', 'She sang for the whole hour. You would have liked it.'),
    'clockwork': ('Clockwork City', 50, 'A brass gear', 'I found the gear that runs Tuesdays.'),
    'sunken': ('Sunken Library', 50, 'A dry book', 'The fish are very quiet. It is a library.'),
    'volcano': ('Volcano Café', 50, 'A lava lamp', 'Best hot chocolate on Earth. Worst seats.'),
    'moon': ('Moon Allotment', 90, 'A moon rock', 'They grow turnips up here. Nobody will say why.'),
    'comet': ('Comet Garden', 90, 'A comet in a jar', 'You have to catch them asleep.'),
    'upside': ('Upside-Down House', 90, 'A ceiling chair', 'I stood on the ceiling and finally understood algebra.'),
    'edge': ('Edge of the Map', 90, 'An old compass', 'There is nothing past here. So I drew something.'),
}


def travel(user, minutes):
    open_ = [k for k, p in PLACES.items() if p[1] <= minutes]
    if not open_:
        return None
    seen = set(Trip.objects.filter(user=user).values_list('place', flat=True))
    far = max(PLACES[k][1] for k in open_)
    weights = [(4 if PLACES[k][1] == far else 1) * (5 if k not in seen else 1) for k in open_]
    place = random.choices(open_, weights)[0]
    Trip.objects.create(user=user, place=place, minutes=minutes)
    return {**place_json(place), 'new': place not in seen, 'found': len(seen | {place}), 'total': len(PLACES)}


def place_json(key):
    name, minutes, item, note = PLACES[key]
    return {'id': key, 'name': name, 'min': minutes, 'item': item, 'note': note}


LOCKS = ('date', 'hours', 'streak', 'level', 'boss')


def capsule_line(c):
    return {'date': f'Opens on {c.open_on:%d %B %Y}'.replace(' 0', ' ') if c.open_on else 'Opens soon', 'hours': f'Opens after {c.target // 60} hours of study in all',
            'streak': f'Opens at a {c.target}-day streak', 'level': f'Opens at level {c.target}',
            'boss': f'Opens when {c.boss.name} is beaten or gone' if c.boss else 'Its boss is gone, so it’s open'}[c.lock]


def _reached(c, data, today):
    if c.lock == 'date':
        return c.open_on <= today
    if c.lock == 'boss':
        return not c.boss or c.boss.state != 'alive'
    return {'hours': data['total_minutes'], 'streak': study.streak(data['by_day'], today), 'level': study.level_for(data['xp'])['level']}[c.lock] >= c.target


def ripen(user, data=None):
    waiting = list(Capsule.objects.filter(owner=user, ready=None).select_related('boss'))
    if not waiting:
        return 0
    data, today = data or study.collect(user), timezone.localdate()
    ids = [c.id for c in waiting if _reached(c, data, today)]
    return Capsule.objects.filter(id__in=ids, ready=None).update(ready=timezone.now()) if ids else 0


def read_syllabus(text):
    out = []
    for line in text.splitlines()[:80]:
        line = re.sub(r'^\s*(?:[-*•]|\d+[.)])\s*', '', line).strip()
        found = re.search(r'[\s,:(-]+(\d+(?:\.\d+)?)\s*(h|hr|hrs|hours?|m|min|mins|minutes)\)?\s*$', line, re.I)
        minutes = 60
        if found:
            minutes = float(found[1]) * (60 if found[2].lower().startswith('h') else 1)
            line = line[:found.start()].strip(' -,:(')
        if line:
            out.append((line[:160], int(max(10, min(1200, minutes)))))
    return out


def credit(user, minutes, subject):
    for plan in ExamPlan.objects.filter(user=user, subject__iexact=subject.strip(), exam_on__gte=timezone.localdate()):
        left = minutes
        for topic in plan.topics.all():
            part = min(left, max(0, topic.minutes - topic.spent))
            if part:
                topic.spent += part
                topic.save(update_fields=['spent'])
                left -= part
            if not left:
                break


def forecast(plan):
    today, topics = timezone.localdate(), list(plan.topics.all())
    total = sum(t.minutes for t in topics)
    done = sum(min(t.spent, t.minutes) for t in topics)
    left, days = total - done, max(0, (plan.exam_on - today).days)
    logs = StudySession.objects.filter(user=plan.user, subject__iexact=plan.subject, duration__gt=0, start_time__date__gte=today - timedelta(days=13))
    by_day = {}
    for at, minutes in logs.values_list('start_time', 'duration'):
        day = timezone.localtime(at).date()
        by_day[day] = by_day.get(day, 0) + minutes
    age = min(14, (today - timezone.localtime(plan.created).date()).days + 1)
    pace = round(sum(by_day.values()) / max(age, min(14, len(by_day)) or 1))
    revise = 0 if days < 4 else max(1, days // 7)
    learn = max(1, days - revise)
    did = min(by_day.get(today, 0), done)
    quota = -(-(left + did) // learn)
    quota = min(left + did, -(-quota // 5) * 5)
    room, day, plan_days, queue = max(0, quota - did), today, [], [[t.id, t.title, t.minutes - t.spent] for t in topics if t.spent < t.minutes]
    for n in range(days):
        parts = []
        if n < learn:
            while room > 0 and queue:
                part = min(room, queue[0][2])
                parts.append({'topic': queue[0][1], 'min': part})
                queue[0][2] -= part
                room -= part
                if not queue[0][2]:
                    queue.pop(0)
        plan_days.append({'day': day, 'parts': parts, 'revise': n >= learn})
        day, room = day + timedelta(days=1), quota
    missed = 0
    first = timezone.localtime(plan.created).date()
    while missed < 14 and today - timedelta(days=missed + 1) > first and today - timedelta(days=missed + 1) not in by_day:
        missed += 1

    def future(speed):
        covered = min(total, done + speed * days)
        return {'speed': speed, 'percent': round(covered / total * 100) if total else 0, 'days': -(-left // speed) if speed and left else 0,
                'line': [round(min(total, done + speed * n) / total * 100, 1) if total else 0 for n in range(days + 1)]}
    return {'total': total, 'done': done, 'left': left, 'days': days, 'quota': quota, 'did': did, 'today_left': max(0, quota - did), 'plan': plan_days,
            'missed': missed if left else 0, 'heavy': quota > 240, 'futures': [future(pace), future(pace + 20)], 'percent': round(done / total * 100) if total else 0}


PALACE = 12


def palace_card(card, now):
    late = (now - card.due).total_seconds() / 86400
    state = 'new' if not card.reps and not card.lapses else 'cobweb' if late > 3 else 'dusty' if late >= 0 else 'glow' if card.interval >= 7 else 'clean'
    return {'id': card.id, 'q': card.front, 'a': card.back, 'state': state, 'look': card.id % PALACE}


def after_focus(user, minutes, subject, data):
    credit(user, minutes, subject)
    return {'trip': travel(user, minutes), 'war': fight_for(user, minutes), 'capsules': ripen(user, data)}


def show_json(show):
    return {'dj': show.dj.username, 'dj_id': show.dj_id, 'station': show.station, 'mix': show.mix, 'now': now_ms()} if show else None
