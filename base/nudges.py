import logging
import uuid
from datetime import datetime, timedelta

from asgiref.sync import async_to_sync
from django.db.models import Q
from django.utils import timezone

from . import mind, presence, push, study, world
from .models import CardReview, Flashcard, Nudge, StudyPlan, User

log = logging.getLogger(__name__)
PER_DAY = 2

PLAN = [
    ('{title} in {when}', 'Water, charger, notes. Then we begin.'),
    ('{when} until {title}', 'Your {subject} plan is ready. Future you says thanks.'),
    ('Your desk is waiting 🪟', '{title} starts in {when}. Phone face down once you sit.'),
    ('Almost time for {subject}', '{title} starts in {when}. The first five minutes are the hardest.'),
]
STREAK = [
    ('{n} days. Don’t blink now 🔥', 'Ten quiet minutes tonight keeps your streak alive.'),
    ('Your window is still dark tonight', 'A {n}-day streak is riding on one short session. Light it up?'),
    ('Day {next} is right there', 'You have shown up {n} days running. One small session makes it {next}.'),
    ('Psst, {name}. Your streak is getting nervous', '{n} days so far. Even a few flashcards will calm it down.'),
]
CARDS = [
    ('{n} cards are about to slip away 🃏', 'Catch them now while your brain still half remembers.'),
    ('Quick, before you forget', '{n} flashcards are due. That’s about {minutes} of work.'),
    ('Your memory left you a note', '{n} cards want a rematch. You usually study around now anyway.'),
]
GOAL = [
    ('{left} from the finish line 🏁', 'You are at {percent}% of your weekly goal, with the weekend still to go.'),
    ('So close it’s rude to stop', '{left} more and this week’s goal is yours.'),
]
WEEK_UP = [
    ('You studied {total} this week 🌟', 'That’s {more} more than last week. {top} got most of your attention.'),
    ('This week: {total}. Last week: {before}', 'Whatever you changed, keep it. See your full week.'),
]
WEEK = [
    ('Your week in one line: {total}', '{top} took the lead over {days}. See the whole picture.'),
    ('{total} of study, all yours', 'You showed up on {days}. Set the pace for the next one.'),
]
BACK = {
    3: ('Your seat is still warm', 'Three days off is a rest. Ten minutes today is a comeback.'),
    7: ('Your window has been dark for a week', 'No guilt, no catching up. Just one small session of {subject}?'),
    14: ('We kept your spot, {name}', 'Your notes, cards and rooms are right where you left them.'),
}
CAPSULE = [('A time capsule opens today 💌', 'It’s been waiting for today. Come and see what’s inside.')]
TWIN = [
    ('Your twin sat {subject} last night 🔮', 'It got about {score}%. {minutes} minutes on the right cards takes that to {after}%.'),
    ('{subject}: {score}% and counting', 'That’s how your exam would go today. See what your twin got wrong.'),
]
BOSS = [
    ('{boss} is healing 😈', 'Nobody touched it yesterday. A few focus minutes will wipe that smile off.'),
    ('{boss} thinks you gave up', 'It got {heal}% stronger overnight. {days} left to put it down.'),
    ('It’s quiet. {boss} likes quiet', 'One focus block today and it stops healing.'),
]
FIRST = {
    1: ('One window is waiting for you 💡', 'Start a 25-minute focus block and light it up for the first time.'),
    4: ('Studying alone is so last week', 'Step into a room and see who else is on your chapter.'),
}
DONE = [
    ('Time. Put the pen down ✏️', 'Focus block finished. You earned this break.'),
    ('That’s a wrap on this block', 'Stretch, sip some water, then decide on the next one.'),
    ('Ding. Brain break 🧠', 'Your focus block is done. Come back and log it.'),
]


def spell(minutes):
    minutes = max(1, round(minutes))
    if minutes < 60:
        return f'{minutes} minute' + 's' * (minutes != 1)
    if minutes >= 1440 and minutes % 1440 == 0:
        return f'{minutes // 1440} day' + 's' * (minutes >= 2880)
    hours, rest = divmod(minutes, 60)
    return f'{hours} hour' + 's' * (hours != 1) + (f' {rest} min' if rest else '')


def pick(options, seed, **words):
    title, body = options[seed % len(options)] if isinstance(options, list) else options
    title, body = title.format(**words), body.format(**words)
    return title[:1].upper() + title[1:], body[:1].upper() + body[1:]


def habits(user, now):
    today, data = now.date(), study.collect(user)
    by_day, seed = data['by_day'], user.id + now.date().toordinal()
    did, name = today in by_day, user.username or 'friend'
    out = []

    def add(kind, wish, hour, minute, words, url):
        out.append({'key': f'{kind}:{today}', 'wish': wish, 'url': url, 'title': words[0], 'body': words[1],
                    'at': now.replace(hour=hour, minute=minute, second=0, microsecond=0)})

    run = study.streak(by_day, today)
    if run >= 2 and not did:
        add('streak', 'habits', 20, 30, pick(STREAK, seed, n=run, next=run + 1, name=name), '/focus/')

    if today.weekday() == 6:
        monday = today - timedelta(days=6)
        total = sum(m for d, m in by_day.items() if d >= monday)
        before = sum(m for d, m in by_day.items() if monday - timedelta(days=7) <= d < monday)
        days = sum(1 for d, m in by_day.items() if d >= monday and m)
        if total:
            subjects = study.subjects_between(user, monday, today + timedelta(days=1))
            words = {'total': spell(total), 'before': spell(before), 'more': spell(total - before),
                     'days': f'{days} day' + 's' * (days != 1), 'top': max(subjects, key=subjects.get) if subjects else 'Study'}
            add('week', 'weekly', 19, 0, pick(WEEK_UP if total > before > 0 else WEEK, seed // 7, **words), '/insights/')
    elif today.weekday() == 4:
        goal = study.weekly_goal(user, data)
        if 50 <= goal['percent'] < 100 and goal['left']:
            add('goal', 'weekly', 18, 0, pick(GOAL, seed // 7, left=spell(goal['left']), percent=goal['percent']), '/focus/')

    if by_day:
        gap = (today - max(by_day)).days
        if gap in BACK:
            subject = max(data['by_subject'], key=data['by_subject'].get) if data['by_subject'] else 'anything'
            add('back', 'habits', 18, 0, pick(BACK[gap], 0, name=name, subject=subject), '/focus/')
    else:
        age = (today - timezone.localtime(user.date_joined).date()).days
        if age in FIRST:
            add('first', 'habits', 18, 0, pick(FIRST[age], 0), '/focus/' if age == 1 else '/all-rooms/')

    if user.capsules.filter(lock='date', open_on=today, opened=None).exists():
        add('capsule', 'play', 17, 0, pick(CAPSULE, 0), '/capsules/')

    exam = user.exam_plans.filter(exam_on__gt=today, exam_on__lte=today + timedelta(days=14)).first()
    if exam:
        t = mind.twin(user, exam)
        if not t['empty'] and t['model']['enough'] and t['best']:
            add('twin', 'habits', 8, 15, pick(TWIN, seed, subject=exam.subject, score=t['score'], after=t['after'], minutes=t['minutes']), f'/future/?exam={exam.id}')

    for boss in world.settled(user):
        if boss.state == 'alive' and not did and boss.hp < boss.hp_max and not boss.hits.filter(day__gte=today - timedelta(days=1)).exists():
            left = (boss.exam_on - today).days
            add('boss', 'play', 17, 30, pick(BOSS, seed, boss=boss.name, heal=world.HEAL, days=f'{left} day' + 's' * (left != 1)), f'/boss/{boss.id}/')
            break

    rhythm = study.rhythm(user, data)
    hours = [h['minutes'] for h in rhythm['hours']]
    usual = min(19, max(9, hours.index(max(hours)))) if rhythm['timed'] >= 60 else 17
    due = Flashcard.objects.filter(deck__user=user, due__lte=now.replace(hour=usual, minute=0)).count()
    if due >= 3 and not CardReview.objects.filter(user=user, created__date=today).exists():
        options = CARDS if rhythm['timed'] >= 60 else CARDS[:2]
        add('cards', 'habits', usual, 0, pick(options, seed, n=due, minutes=spell(-(-due // 4))), '/flashcards/')

    return [w for w in out if push.wants(user, w['wish'])][:PER_DAY]


def wanted(user, now, focus_ends=None):
    ends = datetime.fromtimestamp(focus_ends / 1000, timezone.get_current_timezone()) if focus_ends else None
    out = [w for w in habits(user, now) if not ends or w['at'] > ends]
    if ends and push.wants(user, 'timer'):
        title, body = pick(DONE, ends.minute)
        out.append({'key': f'focus:{focus_ends}', 'at': ends.replace(microsecond=0), 'title': title, 'body': body, 'url': '/focus/'})
    if push.wants(user, 'plans'):
        for plan in StudyPlan.objects.filter(user=user, status='pending', reminder__gt=0, start_date__gt=now,
                                             start_date__lt=now + timedelta(days=9)):
            at = timezone.localtime(plan.start_date) - timedelta(minutes=plan.reminder)
            if now < at < now + timedelta(hours=50):
                title, body = pick(PLAN, plan.id, title=plan.title[:60], subject=plan.subject, when=spell(plan.reminder))
                out.append({'key': f'plan:{plan.id}:{int(at.timestamp())}', 'at': at, 'title': title, 'body': body,
                            'url': f'/focus/?plan={plan.id}'})
    return out


def _refresh(user, now):
    focus = async_to_sync(presence.focusing)().get(user.id)
    want = {w['key']: w for w in wanted(user, now, focus)}
    for row in Nudge.objects.filter(user=user, send_at__gt=now + timedelta(seconds=10)):
        w = want.get(row.key)
        if w and (w['at'], w['title'], w['body']) == (row.send_at, row.title, row.body):
            continue
        if not row.push_id or push.cancel(row.push_id):
            row.delete()
    for w in want.values():
        if w['at'] <= now + timedelta(seconds=30):
            continue
        row, new = Nudge.objects.get_or_create(user=user, key=w['key'], defaults={
            'title': w['title'], 'body': w['body'], 'send_at': w['at']})
        if not new:
            continue
        row.push_id = push.direct(user.id, w['title'], w['body'], w['url'], topic=w['key'].split(':')[0],
                                at=w['at'], once=str(uuid.uuid5(uuid.NAMESPACE_URL, f'studybuddy-nudge-{row.id}')))
        if row.push_id:
            row.save(update_fields=['push_id'])
        else:
            row.delete()
    User.objects.filter(id=user.id).update(nudged_on=now.date())


def refresh(user_id, force=True):
    if not push.key():
        return
    try:
        user = User.objects.get(id=user_id)
        now = timezone.localtime()
        if user.push_on and (force or user.nudged_on != now.date()):
            _refresh(user, now)
    except Exception:
        log.exception('Nudges failed')


def everyone(seconds=240):
    stop = timezone.now() + timedelta(seconds=seconds)
    Nudge.objects.filter(send_at__lt=timezone.now() - timedelta(days=30), key__regex='^(plan|focus|friend|streak|boss|capsule|twin|week|goal|back|first|cards):').delete()
    done = 0
    for uid in list(User.objects.filter(push_on=True).filter(
            Q(nudged_on=None) | Q(nudged_on__lt=timezone.localdate())).order_by('nudged_on').values_list('id', flat=True)):
        if timezone.now() > stop:
            break
        refresh(uid, force=False)
        done += 1
    return done
