import random
from datetime import datetime, timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from . import messaging, presence, push, study
from .models import Boss, BossHit, Buddy, CardReview, Duel, HeistCrew, StudySession, Trip, User

COLOURS = ['#7566ee', '#d6427a', '#0e8a80', '#2f6fe0', '#a63fc0', '#cf4a34', '#2b8a4b', '#c77700']
NAMES = ['Pip', 'Momo', 'Bean', 'Kiwi', 'Noodle', 'Chai', 'Biscuit', 'Tuk', 'Pixel', 'Mango', 'Dot', 'Waffle']
STAGES = [('Doorstep', 1), ('Cottage', 3), ('Townhouse', 6), ('Tower', 10), ('Landmark', 15)]
WARDROBE = [
    ('hat', 'cap', 'Backwards cap', 'level', 2),
    ('hat', 'headphones', 'Headphones', 'level', 3),
    ('hat', 'beanie', 'Beanie', 'streak', 3),
    ('hat', 'wizard', 'Wizard hat', 'cards', 100),
    ('hat', 'flame', 'Flame', 'streak', 7),
    ('hat', 'grad', 'Graduation cap', 'level', 8),
    ('hat', 'crown', 'Crown', 'bosses', 1),
    ('hat', 'horns', 'Monster horns', 'bosses', 3),
    ('face', 'blush', 'Blush', 'level', 1),
    ('face', 'glasses', 'Round glasses', 'level', 2),
    ('face', 'shades', 'Shades', 'duels', 1),
    ('face', 'stars', 'Starry eyes', 'hours', 10),
    ('face', 'patch', 'Eye patch', 'duels', 5),
    ('face', 'bandit', 'Bandit mask', 'heists', 1),
    ('hat', 'fedora', 'Fedora', 'heists', 3),
    ('hat', 'diamond', 'Diamond', 'heists', 7),
    ('hat', 'explorer', 'Explorer hat', 'places', 6),
    ('hat', 'halo', 'Halo', 'places', 16),
]
NEEDS = {'level': 'Reach level {}', 'streak': 'Study {} days in a row', 'cards': 'Review {} flashcards',
         'bosses': 'Beat {} boss', 'duels': 'Win {} duel', 'hours': 'Study for {} hours', 'heists': 'Crack {} vault', 'places': 'Discover {} places'}
HEAL = 6
CARD_LIMIT = 100
MONSTERS = 6
DUEL_MS = 60000
EXTRA_MS = 8000
POWERS = ('fifty', 'double', 'time')


def stage(level):
    return sum(level >= at for _, at in STAGES)


def mood(studied, today=None):
    if not studied:
        return 'new'
    gap = ((today or timezone.localdate()) - studied).days
    return 'happy' if gap <= 0 else 'calm' if gap == 1 else 'sleepy' if gap == 2 else 'asleep'


def buddy_json(b):
    return {'n': b.name or NAMES[b.user_id % len(NAMES)], 'c': b.colour or COLOURS[b.user_id % len(COLOURS)],
            'h': b.hat, 'f': b.face, 's': stage(b.level), 'm': mood(b.studied)}


def buddies(user_ids):
    found = {b.user_id: b for b in Buddy.objects.filter(user_id__in=user_ids)}
    return {uid: buddy_json(found.get(uid) or Buddy(user_id=uid)) for uid in user_ids}


def refresh_buddy(user, data=None):
    data = data or study.collect(user)
    now = {'level': study.level_for(data['xp'])['level'], 'studied': max(data['by_day'], default=None)}
    mine = Buddy.objects.filter(user=user).first()
    if mine and all(getattr(mine, k) == v for k, v in now.items()):
        return mine
    return Buddy.objects.update_or_create(user=user, defaults=now)[0]


def progress(user, data):
    return {
        'level': study.level_for(data['xp'])['level'], 'streak': study.longest_streak(data['by_day']),
        'cards': data['reviews'], 'hours': data['total_minutes'] / 60,
        'bosses': fights(user).filter(state='won', hits__user=user).distinct().count(),
        'duels': Duel.objects.filter(winner=user).count(),
        'heists': HeistCrew.objects.filter(user=user, heist__state='won').count(),
        'places': Trip.objects.filter(user=user).order_by().values('place').distinct().count(),
    }


def wardrobe(user, data):
    have = progress(user, data)
    return [{'slot': slot, 'id': item, 'name': name, 'open': have[kind] >= n,
             'need': NEEDS[kind].format(n) + ('es' if kind == 'bosses' and n > 1 else 's' if kind in ('duels', 'heists') and n > 1 else ''),
             'percent': min(100, int(have[kind] / n * 100))} for slot, item, name, kind, n in WARDROBE]


def fights(user):
    return Boss.objects.filter(Q(creator=user) | Q(chat__participants=user)).distinct()


def members(boss):
    ids = set(messaging.member_ids(boss.chat_id)) if boss.chat_id else set()
    return ids | {boss.creator_id} if not boss.chat_id else ids


def boss_health(people, days, pace):
    return max(20, round(people * max(1, days) * pace * .7))


def settle(boss, today=None):
    today = today or timezone.localdate()
    if boss.state != 'alive' or boss.settled_on >= today:
        return False
    hit_days = set(boss.hits.filter(day__gte=boss.settled_on).values_list('day', flat=True))
    day = boss.settled_on
    while day < min(today, boss.exam_on + timedelta(days=1)):
        if day not in hit_days and day != timezone.localtime(boss.created).date():
            boss.hp = min(boss.hp_max, boss.hp + max(1, boss.hp_max * HEAL // 100))
        day += timedelta(days=1)
    boss.settled_on = today
    if today > boss.exam_on:
        boss.state, boss.ended = 'lost', timezone.now()
    boss.save(update_fields=['hp', 'settled_on', 'state', 'ended'])
    return True


def settled(user):
    out = []
    for boss in fights(user):
        if boss.state == 'alive' and boss.settled_on < timezone.localdate():
            with transaction.atomic():
                boss = Boss.objects.select_for_update().get(id=boss.id)
                settle(boss)
        out.append(boss)
    return out


def strike(user, amount, kind, subject=''):
    out, today = [], timezone.localdate()
    if amount < 1:
        return out
    for boss_id in list(fights(user).filter(state='alive').values_list('id', flat=True)):
        with transaction.atomic():
            boss = Boss.objects.select_for_update().get(id=boss_id)
            settle(boss, today)
            if boss.state != 'alive':
                continue
            if kind == 'card':
                used = boss.hits.filter(user=user, kind='card', day=today).aggregate(n=Sum('amount'))['n'] or 0
                if used >= CARD_LIMIT:
                    continue
            weak = bool(subject) and subject.strip().lower() == boss.subject.strip().lower()
            hurt = min(boss.hp, amount * (2 if weak else 1))
            boss.hp -= hurt
            if not boss.hp:
                boss.state, boss.ended = 'won', timezone.now()
            boss.save(update_fields=['hp', 'state', 'ended'])
            row = boss.hits.filter(user=user, kind='card', day=today).first() if kind == 'card' else None
            if row:
                row.amount += hurt
                row.weak = weak
                row.save()
            else:
                BossHit.objects.create(boss=boss, user=user, kind=kind, amount=hurt, weak=weak, day=today)
        people = members(boss)
        messaging.push(people, t='boss', id=boss.id, hp=boss.hp, max=boss.hp_max, user=user.id, who=user.username,
                       hurt=hurt, kind=kind, weak=weak, state=boss.state, name=boss.name)
        if boss.state == 'won':
            push.notify(people - {user.id}, 'play', f'{boss.name} is down 🏆', f'{user.username} landed the last hit. Come and see the trophy.',
                        f'/boss/{boss.id}/', topic=f'boss-{boss.id}')
        out.append({'id': boss.id, 'name': boss.name, 'hurt': hurt, 'weak': weak, 'state': boss.state,
                    'percent': -(-boss.hp * 100 // boss.hp_max)})
    return out


def earned(user, amount, kind, subject='', data=None):
    refresh_buddy(user, data)
    return strike(user, amount, kind, subject)


def fighters(boss):
    ids = members(boss)
    damage = dict(boss.hits.order_by().values_list('user').annotate(n=Sum('amount')))
    today = dict(boss.hits.filter(day=timezone.localdate()).order_by().values_list('user').annotate(n=Sum('amount')))
    ids |= set(damage)
    names, looks, focus = dict(User.objects.filter(id__in=ids).values_list('id', 'username')), buddies(ids), async_to_sync(presence.focusing)()
    rows = [{'id': i, 'name': names.get(i) or 'Student', 'damage': damage.get(i, 0), 'today': today.get(i, 0),
             'buddy': looks[i], 'ends': focus.get(i)} for i in ids]
    return sorted(rows, key=lambda r: (-r['damage'], r['name'].lower()))


def campus(user):
    async def look():
        return await presence.focusing(), await presence.people('site')
    focus, here = async_to_sync(look)()
    known = set(messaging.contacts(user.id)) | set(user.following.values_list('id', flat=True)) | {user.id}
    hidden = set(Buddy.objects.filter(hidden=True).values_list('user_id', flat=True)) - {user.id}
    studying = [u for u in sorted(focus, key=lambda u: (u != user.id, u not in known, u)) if u not in hidden][:90]
    strolling = [u for u in here if u in known and u not in hidden and u not in focus][:14]
    ids = set(studying) | set(strolling)
    names, looks = dict(User.objects.filter(id__in=ids).values_list('id', 'username')), buddies(ids)
    earlier = StudySession.objects.filter(start_time__gte=timezone.now() - timedelta(hours=24), duration__gt=0).exclude(
        user_id__in=set(focus) | hidden).values('user').distinct().count()

    def person(u):
        return {'id': u, 'name': names.get(u) if u in known else '', 'buddy': looks[u], 'me': u == user.id, 'ends': focus.get(u)}
    return {'studying': [person(u) for u in studying if u in names], 'strolling': [person(u) for u in strolling if u in names],
            'earlier': min(earlier, 120)}


async def campus_changed():
    await get_channel_layer().group_send('live', {'type': 'event', 'payload': {'t': 'campus'}})


def week_of(user, monday):
    start = timezone.make_aware(datetime.combine(monday, datetime.min.time()))
    rows = StudySession.objects.filter(user=user, duration__gt=0, start_time__gte=start, start_time__lt=start + timedelta(days=7)).order_by('start_time')
    return [{'at': round((s.start_time - start).total_seconds() / 60, 1), 'min': s.duration, 'subject': s.subject or 'General'} for s in rows]


def ghost(user):
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    weeks = {}
    for at, minutes in StudySession.objects.filter(user=user, duration__gt=0).values_list('start_time', 'duration'):
        day = timezone.localtime(at).date()
        first = day - timedelta(days=day.weekday())
        if first < monday:
            weeks[first] = weeks.get(first, 0) + minutes
    best = max(weeks, key=weeks.get) if weeks else None
    return {
        'start': int(timezone.make_aware(datetime.combine(monday, datetime.min.time())).timestamp() * 1000),
        'me': week_of(user, monday), 'last': week_of(user, monday - timedelta(days=7)),
        'best': week_of(user, best) if best else [], 'best_on': f'{best:%d %b}'.lstrip('0') if best else '',
    }


def _ask(cards):
    backs = list({c.back.strip()[:160]: 1 for c in cards})
    out, pool = [], list(cards)
    while len(out) < 16:
        random.shuffle(pool)
        for c in pool:
            right = c.back.strip()[:160]
            options = random.sample([b for b in backs if b != right], 3) + [right]
            random.shuffle(options)
            out.append({'q': c.front.strip()[:240], 'options': options, 'answer': options.index(right)})
    return out[:30]


def can_duel(deck):
    return len({b.strip()[:160] for b in deck.cards.values_list('back', flat=True) if b.strip()}) >= 4


def new_duel(a, b, deck):
    cards = [c for c in deck.cards.all() if c.back.strip() and c.front.strip()]
    duel = Duel.objects.create(a=a, b=b, deck=deck, title=deck.title, questions=_ask(cards))
    messaging.push([b.id], t='duel', id=duel.id, what='invite', who=a.username, title=duel.title)
    push.notify([b.id], 'play', f'{a.username} wants a duel ⚡', f'{duel.title}. 60 seconds. Do you dare?', f'/duel/{duel.id}/', topic=f'duel-{duel.id}')
    return duel


def now_ms():
    return int(timezone.now().timestamp() * 1000)


def _blank(start):
    return {'start': start, 'extra': 0, 'score': 0, 'combo': 0, 'best': 0, 'right': 0, 'wrong': 0,
            'used': [], 'double': False, 'log': [], 'at': 0, 'over': False}


def _expire(duel):
    now, changed = now_ms(), False
    for p in duel.play.values():
        if p.get('start') and not p['over'] and (p['at'] >= len(duel.questions) or now > p['start'] + DUEL_MS + p['extra'] + 1500):
            p['over'] = changed = True
    started = [duel.play.get(str(u), {}) for u in (duel.a_id, duel.b_id)]
    if not duel.done and all(p.get('over') for p in started):
        duel.done = changed = True
        if started[0]['score'] != started[1]['score']:
            duel.winner_id = duel.a_id if started[0]['score'] > started[1]['score'] else duel.b_id
        duel.just_ended = True
    if changed:
        duel.save(update_fields=['play', 'done', 'winner'])


def with_duel(duel_id, user, act=None):
    with transaction.atomic():
        duel = Duel.objects.select_for_update().get(Q(a=user) | Q(b=user), id=duel_id)
        out = act(duel) if act else None
        _expire(duel)
    if getattr(duel, 'just_ended', False):
        for player in (duel.a, duel.b):
            strike(player, duel.play[str(player.id)]['right'], 'duel', duel.deck.subject if duel.deck else '')
        messaging.push([duel.a_id, duel.b_id], t='duel', id=duel.id, what='end')
        other = duel.b if user.id == duel.a_id else duel.a
        won = 'It’s a draw' if not duel.winner_id else 'You won' if duel.winner_id == other.id else f'{user.username} beat you'
        push.notify([other.id], 'play', f'{won} ⚡', f'{duel.title}: the results are in. Rematch?', f'/duel/{duel.id}/', topic=f'duel-{duel.id}')
    return duel, out


def duel_state(duel, user):
    other = duel.b if user.id == duel.a_id else duel.a
    me, them = duel.play.get(str(user.id), {}), duel.play.get(str(other.id), {})
    looks = buddies([user.id, other.id])
    question = None
    if me.get('start') and not me['over'] and me['at'] < len(duel.questions):
        q = duel.questions[me['at']]
        question = {'i': me['at'], 'q': q['q'], 'options': q['options']}
    return {
        'id': duel.id, 'title': duel.title, 'now': now_ms(), 'length': DUEL_MS, 'done': duel.done, 'total': len(duel.questions),
        'won': None if not duel.done or not duel.winner_id else duel.winner_id == user.id,
        'me': {**{k: v for k, v in me.items() if k != 'ready'}, 'name': user.username, 'buddy': looks[user.id]},
        'them': {**{k: v for k, v in them.items() if k in ('start', 'extra', 'score', 'right', 'wrong', 'best', 'over', 'log')},
                 'name': other.username, 'id': other.id, 'buddy': looks[other.id], 'ready': now_ms() - them.get('ready', 0) < 30000},
        'question': question,
    }


def duel_go(duel, user, alone):
    other = str(duel.b_id if user.id == duel.a_id else duel.a_id)
    mine, theirs, now = duel.play.get(str(user.id), {}), duel.play.get(other, {}), now_ms()
    if mine.get('start') or duel.done:
        return 'started'
    if alone or theirs.get('start'):
        duel.play[str(user.id)] = _blank(now + 3500)
    elif now - theirs.get('ready', 0) < 30000:
        duel.play[str(user.id)], duel.play[other] = _blank(now + 4000), _blank(now + 4000)
    else:
        duel.play[str(user.id)] = {'ready': now}
    duel.save(update_fields=['play'])
    return 'started' if duel.play[str(user.id)].get('start') else 'waiting'


def duel_answer(duel, user, i, choice):
    me, now = duel.play.get(str(user.id), {}), now_ms()
    if not me.get('start') or me['over'] or i != me['at'] or now < me['start'] or now > me['start'] + DUEL_MS + me['extra'] + 1000:
        return None
    q, took = duel.questions[i], now - max(me['start'], me['log'][-1][0] + me['start'] if me['log'] else 0)
    right, points = choice == q['answer'], 0
    if right:
        me['combo'] += 1
        me['best'] = max(me['best'], me['combo'])
        me['right'] += 1
        points = (100 + max(0, 50 - took // 100)) * (2 if me['combo'] >= 5 else 1.5 if me['combo'] >= 3 else 1)
        points = int(points * (2 if me['double'] else 1))
        me['score'] += points
    else:
        me['combo'] = 0
        me['wrong'] += 1
    me['double'] = False
    me['at'] += 1
    me['log'].append([now - me['start'], me['score']])
    duel.save(update_fields=['play'])
    return {'right': right, 'answer': q['answer'], 'points': points}


def duel_power(duel, user, power):
    me = duel.play.get(str(user.id), {})
    if power not in POWERS or not me.get('start') or me['over'] or power in me['used'] or me['at'] >= len(duel.questions):
        return None
    me['used'].append(power)
    out = {}
    if power == 'double':
        me['double'] = True
    elif power == 'time':
        me['extra'] += EXTRA_MS
    else:
        wrong = [n for n in range(4) if n != duel.questions[me['at']]['answer']]
        out['hide'] = random.sample(wrong, 2)
    duel.save(update_fields=['play'])
    return out


TYPES = {
    'Late night': ('The Midnight Lamp', 'While everyone slept, your window stayed lit.'),
    'Morning': ('The Early Bell', 'You beat the sun to your desk.'),
    'Afternoon': ('The Steady Hand', 'No drama. Just work, straight through the slow hours.'),
    'Evening': ('The Golden Hour', 'The day winds down and you wind up.'),
    'Night': ('The Night Shift', 'Your best ideas clock in after dinner.'),
}
SPANS = {'week': ('This week', 7), 'month': ('Last 30 days', 30), 'term': ('This semester', 120)}


def wrapped(user, span):
    label, days = SPANS[span]
    today = timezone.localdate()
    first = today - timedelta(days=today.weekday()) if span == 'week' else today - timedelta(days=days - 1)
    data = study.collect(user)
    by_day = {d: m for d, m in data['by_day'].items() if first <= d <= today}
    length = (today - first).days + 1
    before = sum(m for d, m in data['by_day'].items() if first - timedelta(days=length) <= d < first)
    subjects = sorted(study.subjects_between(user, first, today + timedelta(days=1)).items(), key=lambda kv: -kv[1])
    parts, longest = {name: 0 for name, _, _ in study.PARTS}, 0
    for at, minutes in StudySession.objects.filter(user=user, duration__gt=0, start_time__date__gte=first).values_list('start_time', 'duration'):
        hour = timezone.localtime(at).hour
        parts[next(n for n, a, b in study.PARTS if a <= hour < b)] += minutes
        longest = max(longest, minutes)
    part = max(parts, key=parts.get)
    top_day = max(by_day, key=by_day.get, default=None)
    hits = BossHit.objects.filter(user=user, day__gte=first).aggregate(n=Sum('amount'))['n'] or 0
    return {
        'label': label, 'name': user.username, 'total': sum(by_day.values()), 'before': before, 'days': sum(1 for m in by_day.values() if m), 'length': length,
        'subjects': [{'name': n, 'min': m} for n, m in subjects[:4] if m], 'longest': longest,
        'type': TYPES[part] if parts[part] else None, 'part': part,
        'top_day': f'{top_day:%A}, {top_day.day} {top_day:%B}' if top_day and by_day[top_day] else '', 'top_minutes': by_day[top_day] if top_day else 0,
        'streak': study.longest_streak(by_day), 'cards': CardReview.objects.filter(user=user, created__date__gte=first).count(),
        'damage': hits, 'beaten': fights(user).filter(state='won', ended__date__gte=first, hits__user=user).distinct().count(),
        'duels': Duel.objects.filter(winner=user, created__date__gte=first).count(),
        'buddy': buddy_json(refresh_buddy(user, data)), 'bars': [by_day.get(first + timedelta(days=n), 0) for n in range(length)],
        'level': study.level_for(data['xp'])['level'],
    }
