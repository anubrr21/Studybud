from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Sum
from django.utils import timezone

from .models import CardReview, Message, StudyPlan, StudySession, User

MAX_PLAN_MINUTES = 12 * 60
XP_PER_REVIEW = 2


def plan_minutes(plan):
    minutes = (plan.end_date - plan.start_date).total_seconds() / 60
    return int(max(0, min(MAX_PLAN_MINUTES, minutes)))


def plan_xp(plan):
    return 50 + min(200, plan_minutes(plan) // 10 * 5)


def collect(user):
    by_day, by_subject = defaultdict(int), defaultdict(int)
    timed_plans = set()
    session_minutes = 0
    for s in StudySession.objects.filter(user=user, duration__gt=0):
        by_day[timezone.localtime(s.start_time).date()] += s.duration
        by_subject[s.subject or 'General'] += s.duration
        session_minutes += s.duration
        if s.plan_id:
            timed_plans.add(s.plan_id)

    xp, done = session_minutes, 0
    for plan in StudyPlan.objects.filter(user=user, status='completed'):
        done += 1
        xp += plan_xp(plan)
        day = timezone.localtime(plan.end_date).date()
        if plan.id in timed_plans:
            by_day[day] += 0
            continue
        minutes = plan_minutes(plan)
        by_day[day] += minutes
        by_subject[plan.subject] += minutes

    reviews = (CardReview.objects.filter(user=user)
               .values_list('created', flat=True))
    review_count = 0
    for created in reviews:
        review_count += 1
        by_day[timezone.localtime(created).date()] += 0
    xp += review_count * XP_PER_REVIEW
    return {
        'by_day': by_day, 'by_subject': by_subject, 'xp': xp,
        'plans_done': done, 'reviews': review_count,
        'total_minutes': sum(by_subject.values()),
    }


def subjects_between(user, first, last):
    out = defaultdict(int)
    timed_plans = set()
    for s in StudySession.objects.filter(user=user, duration__gt=0):
        if s.plan_id:
            timed_plans.add(s.plan_id)
        if first <= timezone.localtime(s.start_time).date() < last:
            out[s.subject or 'General'] += s.duration
    for plan in StudyPlan.objects.filter(user=user, status='completed').exclude(id__in=timed_plans):
        if first <= timezone.localtime(plan.end_date).date() < last:
            out[plan.subject] += plan_minutes(plan)
    return dict(out)


def streak(by_day, today=None):
    today = today or timezone.localdate()
    day = today if today in by_day else today - timedelta(days=1)
    n = 0
    while day in by_day:
        n += 1
        day -= timedelta(days=1)
    return n


def longest_streak(by_day):
    best = run = 0
    prev = None
    for day in sorted(by_day):
        run = run + 1 if prev and day - prev == timedelta(days=1) else 1
        best, prev = max(best, run), day
    return best


LEVEL_NAMES = ['Newcomer', 'Note Taker', 'Page Turner', 'Regular', 'Deep Reader',
               'Problem Solver', 'Night Owl', 'Scholar', 'Mentor', 'Polymath']


def level_for(xp):
    level = int((xp / 100) ** 0.5) + 1
    floor, ceil = 100 * (level - 1) ** 2, 100 * level ** 2
    return {
        'level': level, 'xp': xp,
        'name': LEVEL_NAMES[min(level - 1, len(LEVEL_NAMES) - 1)],
        'to_next': ceil - xp,
        'percent': round((xp - floor) / (ceil - floor) * 100),
    }


def badges(user, data, best_streak):
    hours = data['total_minutes'] / 60
    rooms = user.room_set.count()
    msgs = Message.objects.filter(user=user).count()
    spec = [
        ('flag', 'First session', 'Finish any study session', data['total_minutes'], 1),
        ('flame', 'Three in a row', 'Study 3 days running', best_streak, 3),
        ('flame', 'Full week', 'Study 7 days running', best_streak, 7),
        ('clock', 'Ten hours in', 'Study for 10 hours', hours, 10),
        ('clock', 'Fifty hours in', 'Study for 50 hours', hours, 50),
        ('check', 'Plan keeper', 'Complete 10 plans', data['plans_done'], 10),
        ('cards', 'Card sharp', 'Review 100 flashcards', data['reviews'], 100),
        ('door', 'Host', 'Open a study room', rooms, 1),
        ('chat', 'Good company', 'Send 50 room messages', msgs, 50),
    ]
    return [{
        'icon': icon, 'name': name, 'hint': hint, 'earned': value >= goal,
        'percent': min(100, int(value / goal * 100)),
    } for icon, name, hint, value, goal in spec]


PARTS = [('Late night', 0, 5), ('Morning', 5, 12), ('Afternoon', 12, 17), ('Evening', 17, 21), ('Night', 21, 24)]


def rhythm(user, data, days=60):
    today = timezone.localdate()
    since = timezone.now() - timedelta(days=days)
    hours, weekday, lengths = [0] * 24, [0] * 7, []
    for s in StudySession.objects.filter(user=user, duration__gt=0, start_time__gte=since):
        at, left = timezone.localtime(s.start_time), min(s.duration, MAX_PLAN_MINUTES)
        lengths.append(s.duration)
        while left > 0:
            step = min(left, 60 - at.minute)
            hours[at.hour] += step
            at += timedelta(minutes=step)
            left -= step
    for day, minutes in data['by_day'].items():
        if (today - day).days < days:
            weekday[day.weekday()] += minutes
    peak = max(hours) or 1
    names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    parts = sorted(((sum(hours[a:b]), name) for name, a, b in PARTS), reverse=True)

    plans = StudyPlan.objects.filter(user=user, end_date__gte=since, end_date__lt=timezone.now())
    planned = plans.count()
    kept = plans.filter(status='completed').count()
    grades = list(CardReview.objects.filter(user=user, created__gte=since).values_list('grade', flat=True))
    timed = sum(hours)
    return {
        'hours': [{'hour': h, 'minutes': m, 'percent': round(m / peak * 100)} for h, m in enumerate(hours)],
        'timed': timed, 'sessions': len(lengths),
        'typical': sorted(lengths)[len(lengths) // 2] if lengths else 0,
        'longest': max(lengths, default=0),
        'best_part': parts[0][1] if timed else '', 'best_part_share': round(parts[0][0] / timed * 100) if timed else 0,
        'weekday': [{'name': n, 'minutes': m, 'percent': round(m / (max(weekday) or 1) * 100)}
                    for n, m in zip(names, weekday)],
        'best_weekday': names[weekday.index(max(weekday))] if any(weekday) else '',
        'planned': planned, 'kept': kept, 'kept_percent': round(kept / planned * 100) if planned else None,
        'recall': round(sum(g >= 2 for g in grades) / len(grades) * 100) if grades else None,
        'graded': len(grades),
    }


def weekly_goal(user, data):
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    done = sum(m for d, m in data['by_day'].items() if d >= monday)
    goal, days_left = max(1, user.weekly_goal), 7 - today.weekday()
    left = max(0, goal - done)
    return {'goal': goal, 'done': done, 'left': left, 'percent': min(100, round(done / goal * 100)),
            'days_left': days_left, 'per_day': -(-left // days_left)}


def findings(data, rhythm, subjects_now, subjects_before):
    out = []
    dropped = [(m - subjects_now.get(s, 0), s) for s, m in subjects_before.items() if m >= 30 and subjects_now.get(s, 0) < m / 2]
    if dropped:
        _, s = max(dropped)
        out.append(('flag', f'{s} got {subjects_before[s]} minutes last week and {subjects_now.get(s, 0)} so far this week.', '/focus/', 'Focus on it'))
    if rhythm['timed'] >= 60:
        out.append(('clock', f"{rhythm['best_part_share']}% of your timed study happens in one part of the day: {rhythm['best_part'].lower()}. Put the hard subjects there.", '/create-study-plan/', 'Plan a session'))
    if rhythm['recall'] is not None and rhythm['graded'] >= 5:
        if rhythm['recall'] < 75:
            out.append(('cards', f"You remembered {rhythm['recall']}% of the flashcards you reviewed. Shorter, more frequent reviews help.", '/flashcards/', 'Review cards'))
        else:
            out.append(('cards', f"You remembered {rhythm['recall']}% of the flashcards you reviewed. You have room for new ones.", '/flashcards/', 'Add cards'))
    if rhythm['planned'] >= 3:
        if rhythm['kept_percent'] < 60:
            out.append(('calendar', f"You finished {rhythm['kept']} of your last {rhythm['planned']} plans. Try planning fewer, shorter sessions.", '/study-planner/', 'Open planner'))
        else:
            out.append(('calendar', f"You finished {rhythm['kept']} of your last {rhythm['planned']} plans.", '/study-planner/', 'Open planner'))
    return [{'icon': i, 'text': t, 'url': u, 'action': a} for i, t, u, a in out[:4]]


def heatmap(by_day, weeks=26):
    today = timezone.localdate()
    start = today - timedelta(days=today.weekday() + 7 * (weeks - 1))
    columns = []
    for w in range(weeks):
        col = []
        for d in range(7):
            day = start + timedelta(days=w * 7 + d)
            minutes = by_day.get(day, 0)
            step = 0 if day not in by_day else 1 + sum(minutes >= m for m in (30, 75, 150))
            col.append({'date': day, 'minutes': minutes, 'step': step,
                        'future': day > today})
        columns.append(col)
    return columns


def weekly_leaderboard(user, limit=8):
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    ids = list(user.following.values_list('id', flat=True)) + [user.id]
    totals = dict(
        StudySession.objects.filter(user_id__in=ids, start_time__date__gte=monday)
        .values_list('user').annotate(total=Sum('duration')))
    rows = [{'user': u, 'minutes': totals.get(u.id, 0)}
            for u in User.objects.filter(id__in=ids)]
    rows.sort(key=lambda r: -r['minutes'])
    top = rows[0]['minutes'] if rows else 0
    for i, row in enumerate(rows, 1):
        row['rank'] = i
        row['percent'] = round(row['minutes'] / top * 100) if top else 0
    return rows[:limit]


def schedule_card(card, grade):
    now = timezone.now()
    if grade == 0:
        card.lapses += 1
        card.reps = 0
        card.interval = 0
        card.ease = max(1.3, card.ease - 0.2)
        card.due = now + timedelta(minutes=5)
        return card
    if card.reps == 0:
        card.interval = {1: 1, 2: 1, 3: 4}[grade]
    elif card.reps == 1 and grade == 2:
        card.interval = 3
    else:
        factor = {1: 1.2, 2: card.ease, 3: card.ease * 1.3}[grade]
        card.interval = max(card.interval + 1, round(card.interval * factor))
    card.interval = min(card.interval, 365)
    card.ease = max(1.3, card.ease + {1: -0.15, 2: 0, 3: 0.15}[grade])
    card.reps += 1
    card.due = now + timedelta(days=card.interval)
    return card
