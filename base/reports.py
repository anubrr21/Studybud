import calendar
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from django.db.models import Q
from django.utils import timezone

from . import study
from .models import Boss, CardReview, Duel, ExamPlan, HeistCrew, StudyPlan, StudySession

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
PERIODS = [('day', 'Today'), ('week', 'Last 7 days'), ('month', 'Last 30 days'), *((f'm{n}', f'Last {n} months') for n in range(2, 12)), ('m12', 'Last 12 months'), ('all', 'All time')]
LABELS = dict(PERIODS)
MAX_ROWS = 120


class BadPeriod(ValueError):
    pass


def months_back(day, n):
    y, m = divmod(day.year * 12 + day.month - 1 - n, 12)
    return date(y, m + 1, min(day.day, calendar.monthrange(y, m + 1)[1]))


def nice(day, year=True):
    return f'{day.day} {day:%B} {day.year}' if year else f'{day.day} {day:%b}'


def spell(m):
    h, r = divmod(int(m), 60)
    return f'{h}h {r}m' if h and r else f'{h}h' if h else f'{r}m'


def entries(user):
    out, timed = [], set()
    for s in StudySession.objects.filter(user=user, duration__gt=0).select_related('plan').order_by('start_time'):
        at = timezone.localtime(s.start_time)
        out.append({'day': at.date(), 'at': at, 'subject': s.subject or 'General', 'minutes': s.duration, 'title': s.plan.title if s.plan else '', 'kind': 'timer'})
        if s.plan_id:
            timed.add(s.plan_id)
    for p in StudyPlan.objects.filter(user=user, status='completed'):
        at = timezone.localtime(p.end_date)
        out.append({'day': at.date(), 'at': timezone.localtime(p.start_date), 'subject': p.subject, 'minutes': 0 if p.id in timed else study.plan_minutes(p), 'title': p.title, 'kind': 'plan'})
    return out


def span(key, first=None, last=None, today=None, rows=(), marks=()):
    today = today or timezone.localdate()
    if key == 'custom':
        try:
            a, b = date.fromisoformat(first or ''), date.fromisoformat(last or '')
        except ValueError:
            raise BadPeriod('Pick a first and a last day.')
        a, b = min(a, b), max(a, b)
        if a > today:
            raise BadPeriod('Those days have not happened yet.')
        return max(a, date(2015, 1, 1)), min(b, today)
    if key not in LABELS:
        raise BadPeriod('Pick one of the periods.')
    if key == 'day':
        return today, today
    if key == 'all':
        seen = [r['day'] for r in rows if r['day'] <= today] + [d for d in marks if d <= today]
        return min(seen, default=today), today
    back = {'week': today - timedelta(days=6), 'month': today - timedelta(days=29)}.get(key)
    return back or months_back(today, int(key[1:])) + timedelta(days=1), today


def buckets(first, last, by_day, hours):
    days = (last - first).days + 1
    if days == 1:
        return 'hour', [{'label': f'{(h - 1) % 12 + 1}{"am" if h < 12 else "pm"}', 'minutes': m} for h, m in enumerate(hours)]
    if days <= 31:
        return 'day', [{'label': nice(d, False), 'minutes': by_day.get(d, 0), 'short': f'{d:%a}'[:2] if days <= 7 else str(d.day)} for d in (first + timedelta(days=n) for n in range(days))]
    if days <= 190:
        rows, a = [], last - timedelta(days=(days - 1) // 7 * 7 + 6)
        while a <= last:
            rows.append({'label': f'{nice(max(a, first), False)} to {nice(a + timedelta(days=6), False)}', 'short': nice(max(a, first), False), 'minutes': sum(by_day.get(a + timedelta(days=n), 0) for n in range(7))})
            a += timedelta(days=7)
        return 'week', rows
    if (last.year - first.year) * 12 + last.month - first.month > 48:
        years = defaultdict(int)
        for d, m in by_day.items():
            years[d.year] += m
        return 'year', [{'label': str(y), 'short': str(y), 'minutes': years[y]} for y in range(first.year, last.year + 1)]
    sums = defaultdict(int)
    for d, m in by_day.items():
        sums[d.year, d.month] += m
    rows, a = [], first.replace(day=1)
    while a <= last:
        rows.append({'label': f'{a:%B} {a.year}', 'short': f'{a:%b}', 'minutes': sums[a.year, a.month]})
        a = (a + timedelta(days=32)).replace(day=1)
    return 'month', rows


def build(user, key='week', first=None, last=None):
    now, today = timezone.now(), timezone.localdate()
    rows = entries(user)
    reviews = [(timezone.localtime(c), g, title or 'Deleted cards') for c, g, title in CardReview.objects.filter(user=user).order_by('created').values_list('created', 'grade', 'card__deck__title')]
    first, last = span(key, first, last, today, rows, [r[0].date() for r in reviews])
    days = (last - first).days + 1
    inside = lambda d: first <= d <= last
    mine = [r for r in rows if inside(r['day'])]
    cards = [r for r in reviews if inside(r[0].date())]
    before_to = first - timedelta(days=1)
    before_from = first - timedelta(days=days)

    by_day, subjects, subject_days, hours, weekday, lengths = defaultdict(int), Counter(), defaultdict(set), [0] * 24, [0] * 7, []
    for r in mine:
        by_day[r['day']] += r['minutes']
        if r['minutes']:
            subjects[r['subject']] += r['minutes']
            subject_days[r['subject']].add(r['day'])
            weekday[r['day'].weekday()] += r['minutes']
        if r['kind'] == 'timer':
            lengths.append(r['minutes'])
            at, left = r['at'], min(r['minutes'], study.MAX_PLAN_MINUTES)
            while left > 0:
                step = min(left, 60 - at.minute)
                hours[at.hour] += step
                at, left = at + timedelta(minutes=step), left - step
    clock = [0] * 24
    for r in mine if days == 1 else ():
        at, left = r['at'], r['minutes']
        while left > 0:
            step = min(left, 60 - at.minute)
            clock[at.hour] += step
            at, left = at + timedelta(minutes=step), left - step
    active = dict(by_day)
    for at, _, _ in cards:
        active.setdefault(at.date(), 0)
    total = sum(by_day.values())
    before = None if key == 'all' else sum(r['minutes'] for r in rows if before_from <= r['day'] <= before_to)
    unit, trend = buckets(first, last, by_day, clock)
    top = max(by_day.items(), key=lambda kv: kv[1], default=(None, 0))

    since = timezone.make_aware(datetime.combine(first, datetime.min.time()))
    until = timezone.make_aware(datetime.combine(last + timedelta(days=1), datetime.min.time()))
    plans = StudyPlan.objects.filter(user=user, end_date__gte=since, end_date__lt=until)
    due = plans.filter(Q(end_date__lt=now) | Q(status='completed'))
    planned, kept = due.count(), due.filter(status='completed').count()
    decks = defaultdict(list)
    for _, grade, title in cards:
        decks[title].append(grade)
    grades = Counter(g for _, g, _ in cards)
    good = sum(n for g, n in grades.items() if g >= 2)

    data = study.collect(user)
    level, best = study.level_for(data['xp']), study.longest_streak(data['by_day'])
    goal = max(1, user.weekly_goal)
    target = round(goal * days / 7) if days >= 7 else 0
    parts = sorted(((sum(hours[a:b]), name) for name, a, b in study.PARTS), reverse=True)
    named = [{'name': s, 'minutes': m, 'percent': round(m / total * 100), 'days': len(subject_days[s])} for s, m in subjects.most_common()]
    out = {
        'key': key, 'label': LABELS.get(key, 'Chosen days'), 'first': first.isoformat(), 'last': last.isoformat(), 'days': days, 'made': timezone.localtime().isoformat(),
        'dates': nice(first) if days == 1 else f'{nice(first)} to {nice(last)}', 'name': user.username or 'Student',
        'minutes': total, 'before': before, 'active': len(active), 'average': round(total / max(1, sum(m > 0 for m in by_day.values()))),
        'streak': study.streak(data['by_day']), 'best_streak': best, 'run': study.longest_streak(active),
        'level': {k: level[k] for k in ('level', 'name', 'xp', 'to_next', 'percent')},
        'sessions': len(lengths), 'typical': sorted(lengths)[len(lengths) // 2] if lengths else 0, 'longest': max(lengths, default=0),
        'top_day': {'day': nice(top[0]), 'minutes': top[1]} if top[1] else None,
        'subjects': named, 'unit': unit, 'trend': trend, 'hours': hours, 'weekday': [{'name': n, 'minutes': m} for n, m in zip(DAYS, weekday)],
        'best_part': parts[0][1] if parts[0][0] else '', 'best_share': round(parts[0][0] / sum(hours) * 100) if sum(hours) else 0,
        'cards': len(cards), 'recall': round(good / len(cards) * 100) if cards else None, 'grades': [grades[g] for g in range(4)],
        'decks': sorted(({'name': t, 'cards': len(g), 'recall': round(sum(x >= 2 for x in g) / len(g) * 100)} for t, g in decks.items()), key=lambda d: -d['cards'])[:8],
        'planned': planned, 'kept': kept, 'kept_percent': round(kept / planned * 100) if planned else None,
        'goal': goal, 'target': target, 'goal_percent': round(total / target * 100) if target else None,
        'bosses': Boss.objects.filter(state='won', ended__gte=since, ended__lt=until).filter(Q(creator=user) | Q(hits__user=user)).distinct().count(),
        'duels': Duel.objects.filter(winner=user, done=True, created__gte=since, created__lt=until).count(),
        'heists': HeistCrew.objects.filter(user=user, heist__state='won', heist__created__gte=since, heist__created__lt=until).count(),
        'badges': [{'name': b['name'], 'hint': b['hint'], 'earned': b['earned'], 'percent': b['percent']} for b in study.badges(user, data, best)],
        'exams': [{'subject': e.subject, 'day': nice(e.exam_on), 'left': (e.exam_on - today).days} for e in ExamPlan.objects.filter(user=user, exam_on__gte=today)[:4]],
        'windows': windows(first, last, active),
        'log': [{'day': nice(r['day'], False), 'time': f'{r["at"]:%I:%M %p}'.lstrip('0'), 'subject': r['subject'], 'title': r['title'], 'minutes': r['minutes'], 'kind': r['kind']} for r in sorted(mine, key=lambda r: r['at'], reverse=True) if r['minutes']],
    }
    out['more'], out['log'] = max(0, len(out['log']) - MAX_ROWS), out['log'][:MAX_ROWS]
    out['notes'] = notes(out)
    return out


def windows(first, last, active):
    days = (last - first).days + 1
    size = 1 if days <= 98 else 7
    rows = []
    for n in range(-(-days // size)):
        got = [active.get(last - timedelta(days=n * size + k)) for k in range(size)]
        seen = [m for m in got if m is not None and m >= 0]
        rows.append(None if not seen else sum(seen) / size)
    rows.reverse()
    if len(rows) > 120:
        step = -(-len(rows) // 120)
        rows = [max((x for x in rows[i:i + step] if x is not None), default=None) for i in range(0, len(rows), step)]
        size *= step
    return {'size': size, 'rows': [0 if m is None else 1 + sum(m >= x for x in (30, 75, 150)) for m in rows]}


def notes(d):
    out = []
    if not d['minutes'] and not d['cards']:
        return ['Nothing was logged in this period. One focus block or one flashcard starts the next page.']
    if d['before'] is not None and d['before'] and d['minutes']:
        gap = d['minutes'] - d['before']
        change = abs(round(gap / d['before'] * 100))
        if change >= 5:
            out.append(f'You studied {spell(abs(gap))} {"more" if gap > 0 else "less"} than in the {"day" if d["days"] == 1 else str(d["days"]) + " days"} before.')
        else:
            out.append('You kept the same pace as the time before.')
    if d['subjects']:
        s = d['subjects'][0]
        out.append(f'{s["name"]} got the most time: {spell(s["minutes"])}, which is {s["percent"]}% of the total.')
    if d['best_part'] and d['days'] > 1:
        out.append(f'{d["best_share"]}% of your timed study was in one part of the day: {d["best_part"].lower()}.')
    if d['top_day'] and d['days'] > 1:
        out.append(f'Your biggest day was {d["top_day"]["day"]}, with {spell(d["top_day"]["minutes"])}.')
    if d['recall'] is not None and d['cards'] >= 5:
        out.append(f'You remembered {d["recall"]}% of {d["cards"]} flashcard answers.')
    if d['planned'] >= 2:
        out.append(f'You finished {d["kept"]} of {d["planned"]} plans.')
    if d['run'] >= 3:
        out.append(f'Your longest run was {d["run"]} days in a row.')
    return out[:6]


def card(d, subjects=True, hours=True):
    out = {k: d[k] for k in ('key', 'label', 'dates', 'days', 'minutes', 'before', 'active', 'streak', 'sessions', 'average', 'cards', 'recall', 'planned', 'kept', 'goal_percent', 'unit', 'bosses', 'duels', 'heists')}
    out['level'] = {k: d['level'][k] for k in ('level', 'name')}
    out['trend'] = [{'l': b.get('short', b['label']), 'm': b['minutes']} for b in d['trend']]
    if subjects:
        out['subjects'] = [{'name': s['name'][:60], 'minutes': s['minutes'], 'percent': s['percent']} for s in d['subjects'][:5]]
    if hours and d['best_part']:
        out['part'], out['share'] = d['best_part'], d['best_share']
    return out
