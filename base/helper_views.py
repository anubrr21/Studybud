from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import guide, helper, nudges
from .models import FlashDeck, Flashcard, HelperNote, StudyPlan
from .study_views import MAX_CARDS

PER_MINUTE = 20
TIMERS = {'on': 'The focus timer is running.', 'held': 'The focus timer is paused.'}
KEEP = 200


def bad(text, status=400):
    return JsonResponse({'error': text}, status=status)


def note_json(n):
    return {**{k: v for k, v in n.extra.items() if k not in ('do', 'sure')}, 'id': n.id, 'mine': n.mine, 'text': n.text, 'vote': n.vote, 'at': int(n.created.timestamp() * 1000)}


@login_required
@require_GET
def opened(request):
    page = request.GET.get('page', '/')[:200]
    rows = list(HelperNote.objects.filter(user=request.user).exclude(text='').order_by('-id')[:40])[::-1]
    return JsonResponse({
        'notes': [note_json(n) for n in rows], 'welcome': helper.welcome(request.user, page), 'more': request.user.helper_more, 'can_more': bool(helper.services()),
        'asks': [a for x in guide.EXTRA for a in x[1][:2]] + [f'How do I use {x["name"]}?' for x in guide.FEATURES if x['id'] not in helper.CONTROLS] + [f'What is {x["name"]}?' for x in guide.FEATURES if x['chapter'] in ('play', 'lab')]
        + ['What should I do now?', 'How am I doing this week?', 'Quiz me', 'Start a 25 minute timer', 'Which cards do I keep forgetting?', 'When do I study best?', 'What is my streak?', 'How close is my next badge?', 'What are my plans for tomorrow?', 'How many cards are due?'],
    })


@login_required
@require_POST
def ask(request):
    raw = (request.POST.get('text') or '').strip()[:500]
    page = (request.POST.get('page') or '/')[:200]
    if not raw:
        return bad('Type a question first.')
    mine = HelperNote.objects.filter(user=request.user)
    if mine.filter(mine=True, created__gte=timezone.now() - timedelta(minutes=1)).count() >= PER_MINUTE:
        return bad('That’s a lot of questions at once. Give me a few seconds.', 429)
    earlier = list(mine.exclude(text='').order_by('-id')[:6])[::-1]
    last = next((n.extra for n in reversed(earlier) if not n.mine), None)
    place, now = helper.PLACES.get(request.POST.get('place')), []
    if place:
        now.append(f'Theme on screen: {place}. {"Stays the same at every login." if request.POST.get("locked") == "1" else "Changes at every login."}')
    if request.POST.get('timer') in TIMERS:
        now.append(TIMERS[request.POST['timer']])
    got = helper.answer(request.user, raw, page, last, [{'mine': n.mine, 'text': n.text} for n in earlier], now)
    text, outside = got.pop('text'), got.pop('outside', False)
    HelperNote.objects.create(user=request.user, mine=True, text=raw)
    row = HelperNote.objects.create(user=request.user, text=text, extra=got, outside=outside)
    old = mine.order_by('-id').values_list('id', flat=True)[KEEP:KEEP + 1]
    if old:
        mine.filter(id__lte=old[0]).delete()
    return JsonResponse({**note_json(row), 'do': got.get('do')})


@login_required
@require_POST
def clear(request):
    HelperNote.objects.filter(user=request.user, outside=False).delete()
    HelperNote.objects.filter(user=request.user, created__lt=timezone.now() - timedelta(hours=24)).delete()
    HelperNote.objects.filter(user=request.user).update(text='', extra={}, vote=0)
    return JsonResponse({'success': True})


@login_required
@require_POST
def vote(request, pk):
    n = {'1': 1, '-1': -1}.get(request.POST.get('vote'), 0)
    if not HelperNote.objects.filter(id=pk, user=request.user, mine=False).update(vote=n):
        return bad('That answer is gone.', 404)
    return JsonResponse({'success': True, 'vote': n})


@login_required
@require_POST
def choose(request):
    request.user.helper_more = request.POST.get('more') == '1' and bool(helper.services())
    request.user.save(update_fields=['helper_more'])
    return JsonResponse({'success': True, 'more': request.user.helper_more})


@login_required
@require_POST
def add_plan(request):
    title, subject = (request.POST.get('title') or '').strip()[:200], (request.POST.get('subject') or '').strip()[:100]
    try:
        start = timezone.make_aware(datetime.strptime(f'{request.POST.get("day")} {request.POST.get("from")}', '%Y-%m-%d %H:%M'))
        minutes = int(request.POST.get('minutes', ''))
    except ValueError:
        return bad('Pick a day, a time and a length.')
    if not title or not 5 <= minutes <= 720:
        return bad('Give it a name, and a length from 5 minutes to 12 hours.')
    if start + timedelta(minutes=minutes) < timezone.now():
        return bad('That time has already passed. Pick a later one.')
    plan = StudyPlan.objects.create(user=request.user, title=title, subject=subject or 'General', start_date=start, end_date=start + timedelta(minutes=minutes), estimated_hours=round(minutes / 60, 2))
    nudges.refresh(request.user.id)
    return JsonResponse({'success': True, 'id': plan.id, 'url': f'/study-planner/?date={start:%Y-%m-%d}'})


@login_required
@require_POST
def add_card(request):
    deck = FlashDeck.objects.filter(user=request.user, id=request.POST['deck']).first() if request.POST.get('deck', '').isdigit() else None
    front, back = (request.POST.get('front') or '').strip()[:1000], (request.POST.get('back') or '').strip()[:2000]
    if not deck:
        return bad('Pick one of your decks.')
    if not front or not back:
        return bad('Fill in both sides of the card.')
    if deck.cards.count() >= MAX_CARDS:
        return bad(f'A deck holds up to {MAX_CARDS} cards.')
    Flashcard.objects.create(deck=deck, front=front, back=back)
    deck.save()
    return JsonResponse({'success': True, 'url': f'/flashcards/{deck.id}/', 'title': deck.title})


@login_required
def tour(request):
    if request.method == 'POST':
        state = request.POST.get('state')
        if state not in ('going', 'later', 'done'):
            return bad('Unknown state.')
        known = set(guide.BY_ID)
        seen = [s for s in request.POST.get('seen', '').split(',') if s in known]
        old = request.user.tour or {}
        request.user.tour = {'state': 'done' if old.get('state') == 'done' and state == 'later' else state, 'seen': sorted(set(old.get('seen', [])) | set(seen))}
        request.user.save(update_fields=['tour'])
        return JsonResponse({'success': True, **request.user.tour})
    data = guide.tour()
    for s in data['steps']:
        if s['id'] == 'profile':
            s['url'] = f'/profile/{request.user.id}/'
    return JsonResponse({**data, 'seen': (request.user.tour or {}).get('seen', []), 'state': (request.user.tour or {}).get('state', '')})
