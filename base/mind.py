import math
import random
from datetime import datetime, time, timedelta

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from . import messaging, play
from .models import Buddy, CardReview, EchoNight, Flashcard, Sky, SkyStar, StudySession, VanishingNote
from .world import now_ms

DAY = 86400000
FIRST = {0: .4, 1: 1.0, 2: 2.5, 3: 6.0}
EFFORT = {1: .5, 2: 1, 3: 1.35}
SCALES = (.3, .45, .65, .85, 1, 1.2, 1.5, 2, 2.8, 4)
GROWTHS = (1.5, 1.9, 2.4, 3, 3.8)
ENOUGH = 40
PER_CARD = 25
SITTING = 36


def recall(days, strength):
    return 1 / (1 + max(0, days) / (9 * strength)) if strength else .05


def step(strength, gap, grade, k, g):
    if not strength:
        return FIRST[grade] * k
    if not grade:
        return max(.2, strength * .25)
    return min(730, strength * (1 + (g - 1) * min(1.6, (1 - recall(gap, strength)) / .1) * EFFORT[grade]))


def histories(user):
    out = {}
    rows = CardReview.objects.filter(user=user, card__isnull=False).order_by('-id').values_list('card_id', 'created', 'grade')[:2500]
    for card, created, grade in reversed(rows):
        out.setdefault(card, []).append((created.timestamp() / 86400, grade))
    return out


def learn(logs):
    checks = sorted(log[i][0] for log in logs.values() for i in range(1, len(log)) if log[i][0] - log[i - 1][0] > .02)
    split = checks[int(len(checks) * .7)] if checks else 0
    best = []
    for k in SCALES:
        for g in GROWTHS:
            early = late = expected = actual = seen = 0
            for log in logs.values():
                s = None
                for i, (at, grade) in enumerate(log):
                    gap = at - log[i - 1][0] if i else 0
                    if i and gap > .02:
                        p = min(.99, max(.01, recall(gap, s)))
                        loss = -math.log(p if grade else 1 - p)
                        if at >= split:
                            late += loss
                            expected += p
                            actual += bool(grade)
                            seen += 1
                        else:
                            early += loss
                    s = step(s, gap, grade, k, g)
            doubt = 2 * math.log(k) ** 2 + 2 * math.log(g / 2.4) ** 2
            best.append((early + doubt, early + late + doubt, k, g, expected, actual, seen))
    test, final = min(best), min(best, key=lambda b: b[1])
    return {'k': final[2], 'g': final[3], 'checks': len(checks), 'enough': len(checks) >= ENOUGH,
            'expected': round(test[4] / test[6] * 100) if test[6] else 0, 'actual': round(test[5] / test[6] * 100) if test[6] else 0, 'tested': test[6]}


def memory(user):
    last = CardReview.objects.filter(user=user).order_by('-id').values_list('id', flat=True).first() or 0
    key = f'mind-{user.id}-{last}'
    known = cache.get(key)
    if not known:
        logs = histories(user)
        known = (logs, learn(logs))
        cache.set(key, known, 600)
    return known


def strength_of(log, k, g, until=None):
    s, before = None, 0
    for at, grade in log:
        if until and at >= until:
            break
        s = step(s, at - before if s else 0, grade, k, g)
        before = at
    return s, before


def same(a, b):
    a, b = a.strip().lower(), b.strip().lower()
    return bool(a and b and (a == b or (min(len(a), len(b)) > 3 and (a in b or b in a))))


def items(user, subject='', until=None):
    logs, m = memory(user)
    today, out = until or now_ms() / DAY, []
    for c in Flashcard.objects.filter(deck__user=user).select_related('deck').order_by('-id')[:1500]:
        if subject and not (same(c.deck.subject, subject) or same(c.deck.title, subject)):
            continue
        s, at = strength_of(logs.get(c.id, ()), m['k'], m['g'], until)
        out.append({'id': c.id, 'q': c.front, 'a': c.back, 's': s, 'ago': max(0, today - at) if s else 0, 'w': 1})
        if len(out) == 400:
            break
    for note in VanishingNote.objects.filter(user=user):
        if subject and not (same(note.subject, subject) or same(note.title, subject)):
            continue
        words = [w for w in note.words if w.get('ask')]
        for w in words:
            s = w.get('s') if not until or w.get('at', 0) / DAY < until else None
            out.append({'id': 0, 'q': f'A word from “{note.title}”', 'a': w['t'], 's': s, 'ago': max(0, today - w.get('at', 0) / DAY) if s else 0, 'w': min(1, 5 / len(words))})
    return out, m


def average(cards, ahead):
    whole = sum(c['w'] for c in cards)
    return sum(c['w'] * recall(c['ago'] + ahead, c['s']) for c in cards) / whole if whole else 0


def gain(c, ahead, m):
    return c['w'] * (recall(ahead, step(c['s'], c['ago'], 2, m['k'], m['g'])) - recall(c['ago'] + ahead, c['s']))


def keep_up(cards, ahead, m):
    cards, line = [dict(c) for c in cards], []
    for day in range(ahead + 1):
        line.append(round(average(cards, 0) * 100, 1))
        for c in sorted((c for c in cards if c['id']), key=lambda c: -gain(c, ahead - day, m))[:SITTING]:
            if gain(c, ahead - day, m) > .001:
                c['s'], c['ago'] = step(c['s'], c['ago'], 2, m['k'], m['g']), 0
        for c in cards:
            c['ago'] += 1
    return line


def twin(user, plan=None):
    subject, today = plan.subject if plan else '', timezone.localdate()
    ahead = min(90, max(0, (plan.exam_on - today).days)) if plan else 14
    cards, m = items(user, subject)
    if not any(c['s'] for c in cards):
        return {'empty': True, 'cards': len(cards), 'subject': subject, 'days': ahead}
    midnight = timezone.make_aware(datetime.combine(today, time())).timestamp() / 86400
    slept, _ = items(user, subject, midnight)
    day_before, _ = items(user, subject, midnight - 1)
    ahead_then = ahead + bool(plan)
    covered = 1
    if plan:
        sizes = [(t.minutes, min(t.spent, t.minutes)) for t in plan.topics.all()]
        covered = sum(s for _, s in sizes) / max(1, sum(m_ for m_, _ in sizes)) or 1
    now = average(cards, ahead)
    whole = sum(c['w'] for c in cards)
    spread = math.sqrt(sum((c['w'] ** 2) * recall(c['ago'] + ahead, c['s']) * (1 - recall(c['ago'] + ahead, c['s'])) for c in cards)) / whole
    doubt = 1.3 * spread + .14 * math.exp(-m['checks'] / 80) + .03
    best = [c for c in sorted((c for c in cards if c['id']), key=lambda c: -gain(c, ahead, m)) if gain(c, ahead, m) > .002][:SITTING]
    lift = sum(gain(c, ahead, m) for c in best) / whole
    rng = random.Random(f'{user.id}-{today}-{plan.id if plan else 0}')
    asked = rng.sample([c for c in slept if c['id']], min(20, sum(1 for c in slept if c['id'])))
    paper = [{'q': c['q'][:200], 'a': c['a'][:300], 'p': round(recall(c['ago'] + ahead, c['s']) * 100), 'ok': rng.random() < recall(c['ago'] + ahead, c['s'])} for c in asked]
    percent = lambda v: round(max(0, min(1, v)) * covered * 100)
    return {
        'empty': False, 'subject': subject, 'days': ahead, 'exam': bool(plan), 'cards': len(cards), 'model': m, 'need': ENOUGH,
        'score': percent(now), 'low': percent(now - doubt), 'high': percent(now + doubt), 'recall': round(now * 100), 'covered': round(covered * 100),
        'change': percent(average(slept, ahead)) - percent(average(day_before, ahead_then)),
        'after': percent(now + lift), 'minutes': max(1, round(len(best) * PER_CARD / 60)),
        'best': [{'id': c['id'], 'q': c['q'], 'a': c['a']} for c in best], 'paper': sorted(paper, key=lambda p: (p['ok'], p['p'])),
        'stop': [round(average(cards, d) * 100, 1) for d in range(ahead + 1)], 'keep': keep_up(cards, ahead, m),
        'half': round(9 * sorted(c['s'] for c in cards if c['s'])[sum(1 for c in cards if c['s']) // 2]),
    }


def sky_of(user, full=True):
    logs, m = memory(user)
    today, groups = now_ms() / DAY, {}

    def group(name):
        name = (name or 'Everything else').strip() or 'Everything else'
        return groups.setdefault(name.lower(), {'name': name[:60], 'minutes': 0, 'stars': []})
    for c in Flashcard.objects.filter(deck__user=user).select_related('deck').order_by('-id')[:700]:
        s, at = strength_of(logs.get(c.id, ()), m['k'], m['g'])
        star = {'s': round(s, 2) if s else 0, 'ago': round(today - at, 2) if s else 0}
        if full:
            star.update(id=c.id, q=c.front[:160], a=c.back[:300])
        group(c.deck.subject or c.deck.title)['stars'].append(star)
    for note in VanishingNote.objects.filter(user=user):
        for w in [w for w in note.words if w.get('s')][:80]:
            star = {'s': round(w['s'], 2), 'ago': round(today - w['at'] / DAY, 2), 'small': 1}
            if full:
                star.update(id=0, q=f'A word from “{note.title}”', a=w['t'], note=note.id)
            group(note.subject or note.title)['stars'].append(star)
    for subject, minutes in StudySession.objects.filter(user=user, duration__gt=0).values_list('subject', 'duration'):
        if subject and subject != 'General':
            group(subject)['minutes'] += minutes
    return sorted(groups.values(), key=lambda g: (-len(g['stars']), -g['minutes']))[:24]


def bright(group):
    return sum(recall(s['ago'], s['s']) for s in group['stars']) / len(group['stars']) if group['stars'] else 0


def neighbours(user, people):
    mine = sky_of(user, False)
    out = []
    for b in Buddy.objects.filter(user__in=people, galaxy=True).select_related('user').order_by('-studied')[:8]:
        theirs = [{'name': g['name'], 'bright': round(bright(g), 2), 'count': len(g['stars'])} for g in sky_of(b.user, False) if g['stars']][:10]
        teach, learn_ = [], []
        for t in theirs:
            match = next((g for g in mine if same(g['name'], t['name'])), None)
            level = bright(match) if match else 0
            if t['bright'] >= .6 and level < t['bright'] - .2:
                learn_.append(t['name'])
        for g in mine:
            match = next((t for t in theirs if same(g['name'], t['name'])), None)
            if g['stars'] and bright(g) >= .6 and (match['bright'] if match else 0) < bright(g) - .2:
                teach.append(g['name'])
        out.append({'id': b.user_id, 'name': b.user.username, 'groups': theirs, 'learn': learn_, 'teach': teach[:4]})
    return out


COMMON = set('a an the and or but if of to in on at by for from with as is are was were be been it its this that these those not no so do does did has have had he she they we you i his her their our my your which who when then than there here into over also can will may more most such each very'.split())


def read_words(raw):
    out = []
    for w in raw[:600]:
        if not isinstance(w, dict) or not isinstance(w.get('b'), list) or len(w['b']) != 4:
            continue
        try:
            box = [float(v) for v in w['b']]
        except (TypeError, ValueError):
            continue
        text, colour = str(w.get('t', '')).strip()[:60], str(w.get('c', ''))
        plain = ''.join(ch for ch in text.lower() if ch.isalnum())
        if not plain or not all(math.isfinite(v) for v in box) or box[2] <= 0 or box[3] <= 0:
            continue
        box = [round(max(0, min(1, v)), 4) for v in box]
        valid = len(colour) == 7 and colour[0] == '#' and all(ch in '0123456789abcdef' for ch in colour[1:].lower())
        out.append({'t': text, 'b': box, 'c': colour if valid else '#ffffff', 'ask': plain not in COMMON and (len(plain) > 1 or plain.isdigit())})
    order = list(range(len(out)))
    random.shuffle(order)
    for w, n in zip(out, order):
        w['n'] = n
    return out


def note_today(note, today=None):
    today = today or timezone.localdate()
    start = timezone.localtime(note.created).date()
    span = max(1, (note.exam_on - start).days)
    share = min(1, ((today - start).days + 1) / span)
    limit, now, words, ask = math.ceil(len(note.words) * share), now_ms(), [], []
    for i, w in enumerate(note.words):
        at = timezone.localtime(datetime.fromtimestamp(w['at'] / 1000, timezone.get_current_timezone())).date() if w.get('at') else None
        missed_today = w.get('r') == 0 and at == today
        gone = w['n'] < limit and not missed_today
        if gone and w['ask'] and at != today and (not w.get('s') or not w.get('r') or recall((now - w['at']) / DAY, w['s']) < .9):
            ask.append((w.get('r') != 0, w.get('at') or 0, w['n'], i))
        words.append({'t': w['t'], 'b': w['b'], 'c': w['c'], 'gone': gone, 'new': gone and w['n'] >= math.ceil(len(note.words) * min(1, max(0, (today - start).days) / span)), 'known': w.get('r') == 1})
    testable = [w for w in note.words if w['ask']]
    return {'words': words, 'ask': [i for *_, i in sorted(ask)[:20]], 'left': len(ask), 'share': round(share * 100), 'days': max(0, (note.exam_on - today).days),
            'known': sum(1 for w in testable if w.get('r') == 1), 'total': len(testable), 'gone': sum(1 for w in words if w['gone'])}


def note_answer(note_id, user, index, right):
    _, m = memory(user)
    with transaction.atomic():
        note = VanishingNote.objects.select_for_update().get(id=note_id, user=user)
        if not 0 <= index < len(note.words) or not note.words[index]['ask']:
            return None
        w, now = note.words[index], now_ms()
        w['s'] = round(step(w.get('s'), (now - w['at']) / DAY if w.get('at') else 0, 2 if right else 0, m['k'], m['g']), 3)
        w['at'], w['r'] = now, int(right)
        note.save(update_fields=['words'])
    return note


def echo_new(user, deck):
    logs, m = memory(user)
    today, cards = now_ms() / DAY, []
    for c in deck.cards.all()[:500]:
        s, at = strength_of(logs.get(c.id, ()), m['k'], m['g'])
        cards.append((recall(today - at + .4, s) if s else .3, c.id))
    cards = sorted(sorted(cards, key=lambda c: abs(c[0] - .6))[:16])
    cards = cards[:len(cards) // 2 * 2]
    chosen = []
    for a, b in zip(cards[::2], cards[1::2]):
        pair = [a[1], b[1]]
        random.shuffle(pair)
        chosen += [{'id': pair[0], 'on': True}, {'id': pair[1], 'on': False}]
    random.shuffle(chosen)
    EchoNight.objects.filter(user=user).exclude(state='done').delete()
    return EchoNight.objects.create(user=user, deck=deck, cards=chosen)


def echo_stats(user):
    on = off = on_right = off_right = nights = 0
    for night in EchoNight.objects.filter(user=user, state='done', plays__gt=0):
        nights += 1
        for c in night.cards:
            right = night.results.get(str(c['id']))
            if right is None:
                continue
            if c['on']:
                on, on_right = on + 1, on_right + right
            else:
                off, off_right = off + 1, off_right + right
    out = {'nights': nights, 'on': on, 'off': off, 'on_rate': round(on_right / on * 100) if on else 0, 'off_rate': round(off_right / off * 100) if off else 0, 'verdict': 'wait'}
    if on >= 40 and off >= 40:
        p = (on_right + off_right) / (on + off)
        z = (on_right / on - off_right / off) / (math.sqrt(p * (1 - p) * (1 / on + 1 / off)) or 1)
        out['verdict'] = 'helps' if z > 1.96 else 'hurts' if z < -1.96 else 'none'
    return out


SKY_A = ['Sleepy', 'Midnight', 'Crooked', 'Golden', 'Patient', 'Curious', 'Quiet', 'Wandering', 'Lucky', 'Stubborn']
SKY_B = ['Teapot', 'Otter', 'Lantern', 'Bicycle', 'Owl', 'Kite', 'Umbrella', 'Whale', 'Samosa', 'Compass']
SKY_LOST = 75000


def star_lit(star, sky, until):
    if not star.down:
        return star.lit
    until = min(until, sky.ends, star.seen + SKY_LOST)
    return star.lit + max(0, until - max(star.since, sky.starts))


def with_sky(code, user, act=None):
    with transaction.atomic():
        sky = Sky.objects.select_for_update().get(code=code)
        stars, news, now = list(sky.stars.all()), False, now_ms()
        if sky.state == 'running' and now >= sky.ends:
            for s in stars:
                s.lit, s.down = star_lit(s, sky, sky.ends), False
                s.save(update_fields=['lit', 'down'])
            sky.state = 'done'
            sky.save(update_fields=['state'])
            news = True
        elif act:
            news = act(sky, stars, now)
        stars = list(sky.stars.select_related('user'))
    if news:
        messaging.push([s.user_id for s in stars], t='sky', code=sky.code, who=user.id)
    return sky, stars


def sky_act(action, user):
    def act(sky, stars, now):
        me = next((s for s in stars if s.user_id == user.id), None)
        if action == 'join':
            if me or sky.state == 'done' or len(stars) >= 12:
                return False
            SkyStar.objects.create(sky=sky, user=user, seen=now)
            return True
        if not me:
            return False
        if action in ('down', 'beat'):
            lost = me.down and now - me.seen > SKY_LOST
            fresh = not me.down or lost
            if lost and sky.state == 'running':
                me.lit = star_lit(me, sky, now)
                me.lifts += 1
            if fresh:
                me.down, me.since = True, now
            me.seen = now
            me.save()
            return fresh
        if action == 'up' and me.down:
            if sky.state == 'running':
                me.lit = star_lit(me, sky, now)
                me.lifts += now > sky.starts
            me.down, me.seen = False, now
            me.save()
            return True
        if action == 'start' and sky.state == 'waiting' and sky.host_id == user.id:
            sky.state, sky.starts, sky.ends = 'running', now + 10000, now + 10000 + sky.minutes * 60000
            sky.save(update_fields=['state', 'starts', 'ends'])
            return True
        return False
    return act


def sky_json(sky, stars, user):
    now, whole = now_ms(), sky.minutes * 60000
    return {'code': sky.code, 'name': sky.name, 'minutes': sky.minutes, 'state': sky.state, 'now': now, 'starts': sky.starts, 'ends': sky.ends, 'host': sky.host_id, 'seed': sky.id,
            'stars': [{'id': s.user_id, 'name': s.user.username, 'me': s.user_id == user.id, 'down': s.down and now - s.seen < SKY_LOST, 'lifts': s.lifts,
                       'part': round(min(1, star_lit(s, sky, now) / whole), 3)} for s in stars]}
