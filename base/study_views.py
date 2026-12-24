from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import nudges, play, study, world
from .models import (CardReview, FlashDeck, Flashcard, Nudge, Room, StudyPlan,
                     StudySession, Topic, User)

MAX_CARDS = 500


@login_required
def focus(request):
    today = timezone.localdate()
    plans = StudyPlan.objects.filter(
        user=request.user, start_date__date=today).exclude(status='completed')
    chosen = None
    if request.GET.get('plan', '').isdigit():
        chosen = StudyPlan.objects.filter(id=request.GET['plan'], user=request.user).first()
    sessions = StudySession.objects.filter(
        user=request.user, start_time__date=today, duration__gt=0).order_by('-start_time')
    recent = (StudySession.objects.filter(user=request.user).exclude(subject='')
              .values_list('subject', flat=True).order_by('subject').distinct()[:12])
    return render(request, 'base/focus.html', {
        'plans': plans, 'chosen': chosen, 'sessions': sessions,
        'today_minutes': sum(s.duration for s in sessions), 'recent_subjects': recent,
        'ghost': {**world.ghost(request.user), 'buddy': world.buddies([request.user.id])[request.user.id]},
        'sounds': [('rain', 'Rain'), ('waves', 'Waves'), ('fire', 'Fireplace'), ('brown', 'Low hum')],
    })


@login_required
@require_POST
def log_focus(request):
    try:
        minutes = int(request.POST.get('minutes', 0))
    except ValueError:
        minutes = 0
    minutes = max(0, min(180, minutes))
    now = timezone.now()
    start = now - timedelta(minutes=minutes)
    last = StudySession.objects.filter(
        user=request.user, end_time__isnull=False).order_by('-end_time').first()
    if last and last.end_time > start:
        start = last.end_time
        minutes = int((now - start).total_seconds() // 60)
    if minutes < 1:
        return JsonResponse({'success': False, 'error': 'Less than a minute of new focus time.'})

    plan = None
    if request.POST.get('plan', '').isdigit():
        plan = StudyPlan.objects.filter(id=request.POST['plan'], user=request.user).first()
    subject = (request.POST.get('subject') or '').strip()[:100]
    subject = subject or (plan.subject if plan else 'General')

    before = study.level_for(study.collect(request.user)['xp'])['level']
    StudySession.objects.create(
        user=request.user, plan=plan, subject=subject, start_time=start,
        end_time=now, duration=minutes, notes=(request.POST.get('notes') or '')[:2000])
    if plan:
        plan.actual_hours += minutes / 60
        plan.save()
    nudges.refresh(request.user.id)
    data = study.collect(request.user)
    level = study.level_for(data['xp'])
    hits = world.earned(request.user, minutes, 'focus', subject, data)
    extra = play.after_focus(request.user, minutes, subject, data)
    return JsonResponse({
        'success': True, **extra, 'hits': hits, 'minutes': minutes, 'subject': subject, 'xp': minutes,
        'today_minutes': data['by_day'].get(timezone.localdate(), 0),
        'streak': study.streak(data['by_day']),
        'level': level, 'leveled_up': level['level'] > before,
    })


@login_required
def insights(request):
    data = study.collect(request.user)
    today = timezone.localdate()
    days = [today - timedelta(days=n) for n in range(13, -1, -1)]
    values = [data['by_day'].get(d, 0) for d in days]
    top = max(values + [60])
    best = study.longest_streak(data['by_day'])
    subjects = sorted(data['by_subject'].items(), key=lambda kv: -kv[1])[:6]
    biggest = subjects[0][1] if subjects else 1
    monday = today - timedelta(days=today.weekday())
    this_week = sum(m for d, m in data['by_day'].items() if d >= monday)
    last_week = sum(m for d, m in data['by_day'].items()
                    if monday - timedelta(days=7) <= d < monday)
    rhythm = study.rhythm(request.user, data)
    per_week = [study.subjects_between(request.user, monday - timedelta(days=7 * n), monday - timedelta(days=7 * (n - 1)))
                for n in (0, 1)]
    return render(request, 'base/insights.html', {
        'rhythm': rhythm, 'goal': study.weekly_goal(request.user, data),
        'findings': study.findings(data, rhythm, *per_week),
        'level': study.level_for(data['xp']),
        'streak': study.streak(data['by_day']), 'best_streak': best,
        'total_hours': round(data['total_minutes'] / 60, 1),
        'this_week': this_week, 'last_week': last_week,
        'week_change': this_week - last_week,
        'plans_done': data['plans_done'], 'reviews': data['reviews'],
        'bars': [{'date': d, 'minutes': v, 'percent': round(v / top * 100),
                  'today': d == today} for d, v in zip(days, values)],
        'bars_top': top,
        'subjects': [{'name': n, 'minutes': m, 'percent': round(m / biggest * 100)}
                     for n, m in subjects if m],
        'heatmap': study.heatmap(data['by_day']),
        'badges': study.badges(request.user, data, best),
        'leaderboard': study.weekly_leaderboard(request.user),
    })


@login_required
@require_POST
def set_goal(request):
    try:
        hours = float(request.POST.get('hours', ''))
    except ValueError:
        hours = 0
    if not 0.5 <= hours <= 100:
        return JsonResponse({'error': 'Pick a goal between half an hour and 100 hours.'}, status=400)
    request.user.weekly_goal = round(hours * 60)
    request.user.save(update_fields=['weekly_goal'])
    nudges.refresh(request.user.id)
    return JsonResponse({'success': True})


def _parse_cards(text):
    pairs = []
    for line in (text or '').splitlines():
        for sep in ('::', '\t'):
            front, found, back = line.partition(sep)
            if found and front.strip() and back.strip():
                pairs.append((front.strip()[:1000], back.strip()[:2000]))
                break
    return pairs


def _visible_deck(request, pk):
    return get_object_or_404(
        FlashDeck.objects.filter(Q(user=request.user) | Q(is_public=True)), id=pk)


@login_required
def decks(request):
    if request.method == 'POST':
        title = (request.POST.get('title') or '').strip()[:120]
        if not title:
            messages.error(request, 'Give the deck a title.')
            return redirect('decks')
        deck = FlashDeck.objects.create(
            user=request.user, title=title,
            subject=(request.POST.get('subject') or '').strip()[:100],
            is_public=request.POST.get('is_public') == 'on')
        Flashcard.objects.bulk_create(
            Flashcard(deck=deck, front=f, back=b)
            for f, b in _parse_cards(request.POST.get('cards'))[:MAX_CARDS])
        return redirect('deck', pk=deck.id)

    now = timezone.now()
    mine = request.user.decks.annotate(
        total=Count('cards'), due=Count('cards', filter=Q(cards__due__lte=now)))
    shared = (FlashDeck.objects.filter(is_public=True).exclude(user=request.user)
              .select_related('user').annotate(total=Count('cards')).filter(total__gt=0)[:12])
    return render(request, 'base/decks.html', {
        'mine': mine, 'shared': shared, 'due_total': sum(d.due for d in mine)})


@login_required
def deck_detail(request, pk):
    deck = _visible_deck(request, pk)
    owner = deck.user_id == request.user.id
    if request.method == 'POST' and owner:
        room_left = MAX_CARDS - deck.cards.count()
        pairs = _parse_cards(request.POST.get('cards'))
        front = (request.POST.get('front') or '').strip()
        back = (request.POST.get('back') or '').strip()
        if front and back:
            pairs.append((front[:1000], back[:2000]))
        if pairs and room_left > 0:
            Flashcard.objects.bulk_create(
                Flashcard(deck=deck, front=f, back=b) for f, b in pairs[:room_left])
            deck.save()
        else:
            messages.error(request, 'Fill in both sides of the card.' if room_left > 0
                           else f'A deck holds up to {MAX_CARDS} cards.')
        return redirect('deck', pk=deck.id)
    cards = deck.cards.all()
    now = timezone.now()
    return render(request, 'base/deck.html', {
        'deck': deck, 'owner': owner, 'cards': cards,
        'due': sum(c.due <= now for c in cards) if owner else 0})


@login_required
def deck_review(request, pk):
    deck = _visible_deck(request, pk)
    owner = deck.user_id == request.user.id
    cards = deck.cards.all()
    if owner and not request.GET.get('all'):
        cards = cards.filter(due__lte=timezone.now()).order_by('due')
    return render(request, 'base/deck_review.html', {
        'deck': deck, 'owner': owner,
        'cards': [{'id': c.id, 'front': c.front, 'back': c.back} for c in cards[:60]]})


@login_required
@require_POST
def grade_card(request, pk):
    card = get_object_or_404(Flashcard, id=pk, deck__user=request.user)
    try:
        grade = int(request.POST.get('grade', ''))
    except ValueError:
        grade = -1
    if grade not in (0, 1, 2, 3):
        return JsonResponse({'error': 'Unknown grade'}, status=400)
    study.schedule_card(card, grade).save()
    CardReview.objects.create(user=request.user, card=card, grade=grade)
    if Nudge.objects.filter(user=request.user, send_at__gt=timezone.now(), key__regex='^(cards|streak|boss):').exists():
        nudges.refresh(request.user.id)
    hits = world.strike(request.user, 1, 'card', card.deck.subject) if grade >= 2 else []
    return JsonResponse({'success': True, 'interval': card.interval, 'hits': hits})


@login_required
@require_POST
def deck_action(request, pk, action):
    deck = _visible_deck(request, pk)
    if action == 'copy':
        copy = FlashDeck.objects.create(
            user=request.user, title=deck.title, subject=deck.subject)
        Flashcard.objects.bulk_create(
            Flashcard(deck=copy, front=c.front, back=c.back) for c in deck.cards.all())
        messages.success(request, f'"{deck.title}" copied to your decks.')
        return redirect('deck', pk=copy.id)
    deck = get_object_or_404(FlashDeck, id=pk, user=request.user)
    if action == 'share':
        deck.is_public = not deck.is_public
        deck.save()
        return redirect('deck', pk=pk)
    if action == 'delete':
        deck.delete()
        messages.success(request, 'Deck deleted.')
    return redirect('decks')


@login_required
@require_POST
def delete_card(request, pk):
    card = get_object_or_404(Flashcard, id=pk, deck__user=request.user)
    deck_id = card.deck_id
    card.delete()
    return redirect('deck', pk=deck_id)


def quick_search(request):
    q = (request.GET.get('q') or '').strip()
    if len(q) < 2:
        return JsonResponse({'results': []})
    results = [{'kind': 'Room', 'icon': 'door', 'title': r.name, 'url': f'/room/{r.id}/',
                'note': r.topic.name if r.topic else ''}
               for r in Room.objects.select_related('topic').filter(
                   Q(name__icontains=q) | Q(topic__name__icontains=q)
                   | Q(description__icontains=q))[:5]]
    results += [{'kind': 'Person', 'icon': 'user', 'title': u.username,
                 'url': f'/profile/{u.id}/', 'note': ''}
                for u in User.objects.filter(username__icontains=q)[:4]]
    results += [{'kind': 'Topic', 'icon': 'tag', 'title': t.name,
                 'url': '/all-rooms/?' + urlencode({'q': t.name}), 'note': ''}
                for t in Topic.objects.filter(name__icontains=q)[:3]]
    if request.user.is_authenticated:
        results += [{'kind': 'Deck', 'icon': 'cards', 'title': d.title,
                     'url': f'/flashcards/{d.id}/', 'note': d.subject}
                    for d in request.user.decks.filter(
                        Q(title__icontains=q) | Q(subject__icontains=q))[:3]]
        results += [{'kind': 'Plan', 'icon': 'calendar', 'title': p.title,
                     'url': f'/study-planner/?date={timezone.localtime(p.start_date):%Y-%m-%d}',
                     'note': p.subject}
                    for p in StudyPlan.objects.filter(user=request.user, title__icontains=q)
                    .order_by('-start_date')[:3]]
    return JsonResponse({'results': results})
