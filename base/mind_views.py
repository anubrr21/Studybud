import json
import random
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.views.decorators.http import require_POST

from . import messaging, mind, world
from .models import Buddy, EchoNight, ExamPlan, FlashDeck, Flashcard, Sky, SkyStar, VanishingNote
from .play_views import bad, number, play_audio
from .world_views import people_for

PHOTOS = {'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp'}


def look(user):
    return world.buddies([user.id])[user.id]


@login_required
def future(request):
    plans = list(ExamPlan.objects.filter(user=request.user, exam_on__gte=timezone.localdate()))
    chosen = next((p for p in plans if str(p.id) == request.GET.get('exam')), plans[0] if plans and request.GET.get('exam') != 'all' else None)
    return render(request, 'base/future.html', {'plans': plans, 'chosen': chosen, 'data': {**mind.twin(request.user, chosen), 'buddy': look(request.user)}})


@login_required
def galaxy(request):
    mine = Buddy.objects.filter(user=request.user).first()
    return render(request, 'base/galaxy.html', {'shared': bool(mine and mine.galaxy), 'data': {
        'groups': mind.sky_of(request.user), 'friends': mind.neighbours(request.user, people_for(request.user)), 'buddy': look(request.user)}})


@login_required
@require_POST
def galaxy_share(request):
    mine, _ = Buddy.objects.get_or_create(user=request.user)
    mine.galaxy = request.POST.get('on') == '1'
    mine.save(update_fields=['galaxy'])
    return JsonResponse({'shared': mine.galaxy})


@login_required
@require_POST
def galaxy_ask(request):
    friend = people_for(request.user).filter(id=number(request.POST.get('user'), 0, 10 ** 9, 0), buddy__galaxy=True).first()
    subject = next((s for n in mind.neighbours(request.user, [friend]) for s in n['learn'] if s == request.POST.get('subject')), None) if friend else None
    if not subject:
        return bad('That bridge has faded. Reload the galaxy.')
    chat = messaging.direct_chat(request.user, friend)
    try:
        messaging.send(request.user, chat.id, f'🌌 Your galaxy is glowing in {subject} and mine isn’t. Could you teach me for 10 minutes?')
    except messaging.Refused as e:
        return bad(str(e) or 'That message could not be sent.')
    return JsonResponse({'chat': chat.id})


@login_required
def notes(request):
    today, rows = timezone.localdate(), []
    for n in VanishingNote.objects.filter(user=request.user):
        t = mind.note_today(n)
        rows.append({'n': n, 'left': t['left'], 'share': t['share'], 'days': t['days'], 'known': t['known'], 'total': t['total']})
    return render(request, 'base/notes.html', {'notes': rows, 'tomorrow': today + timedelta(days=1), 'latest': today + timedelta(days=365), 'soon': today + timedelta(days=14)})


@login_required
@require_POST
def note_new(request):
    p, today, photo = request.POST, timezone.localdate(), request.FILES.get('photo')
    kind = (photo.content_type or '').lower() if photo else ''
    if kind not in PHOTOS or photo.size > 4 * 1024 * 1024:
        return bad('That photo could not be used. Try another one.')
    try:
        exam, words = date.fromisoformat(p.get('exam', '')), mind.read_words(json.loads(p.get('words', '[]')))
    except (ValueError, TypeError):
        return bad('Pick the day it should all be gone.')
    if not today < exam <= today + timedelta(days=365):
        return bad('Pick a day between tomorrow and a year from now.')
    if sum(1 for w in words if w['ask']) < 3:
        return bad('Mark at least three words to hide.')
    if VanishingNote.objects.filter(user=request.user).count() >= 40:
        return bad('You have 40 pages already. Delete one first.')
    photo.name = f'{get_random_string(20)}.{PHOTOS[kind]}'
    note = VanishingNote.objects.create(user=request.user, title=p.get('title', '').strip()[:80] or 'My page', subject=p.get('subject', '').strip()[:100], exam_on=exam, photo=photo, kind=kind, words=words)
    return JsonResponse({'url': f'/vanishing/{note.id}/'})


@login_required
def note_page(request, pk):
    note = get_object_or_404(VanishingNote, id=pk, user=request.user)
    return render(request, 'base/note.html', {'note': note, 'data': {**mind.note_today(note), 'id': note.id, 'buddy': look(request.user)}})


@login_required
def note_photo(request, pk):
    note = get_object_or_404(VanishingNote, id=pk, user=request.user)
    return play_audio(note.photo, note.kind)


@login_required
@require_POST
def note_answer(request, pk):
    try:
        note = mind.note_answer(pk, request.user, number(request.POST.get('i'), 0, 10 ** 6, -1), request.POST.get('ok') == '1')
    except VanishingNote.DoesNotExist:
        raise Http404
    return JsonResponse({'success': True}) if note else bad('That word is not on this page.')


@login_required
@require_POST
def note_remove(request, pk):
    note = get_object_or_404(VanishingNote, id=pk, user=request.user)
    note.photo.delete(save=False)
    note.delete()
    return redirect('notes')


@login_required
def echo(request):
    night = EchoNight.objects.filter(user=request.user).exclude(state='done').select_related('deck').first()
    cards = []
    if night:
        known = {c.id: c for c in Flashcard.objects.filter(id__in=[c['id'] for c in night.cards])}
        cards = [{'id': c['id'], 'on': c['on'], 'q': known[c['id']].front, 'a': known[c['id']].back} for c in night.cards if c['id'] in known]
        if len(cards) < 4:
            night.delete()
            night, cards = None, []
    decks = FlashDeck.objects.filter(user=request.user).annotate(n=Count('cards')).filter(n__gte=6)
    return render(request, 'base/echo.html', {'night': night, 'decks': decks, 'stats': mind.echo_stats(request.user), 'data': {
        'id': night.id if night else 0, 'state': night.state if night else '', 'cards': cards, 'plays': night.plays if night else 0, 'buddy': look(request.user)}})


@login_required
@require_POST
def echo_new(request):
    deck = FlashDeck.objects.filter(user=request.user, id=number(request.POST.get('deck'), 0, 10 ** 9, 0)).first()
    if not deck or deck.cards.count() < 6:
        messages.error(request, 'Pick a deck with at least six cards.')
        return redirect('echo')
    mind.echo_new(request.user, deck)
    return redirect('echo')


@login_required
@require_POST
def echo_do(request, pk, action):
    night = get_object_or_404(EchoNight, id=pk, user=request.user)
    if action == 'stop':
        night.delete()
        return JsonResponse({'success': True})
    if action == 'slept' and night.state != 'done':
        night.state, night.plays, night.minutes = 'slept', max(night.plays, number(request.POST.get('plays'), 0, 5000, 0)), max(night.minutes, number(request.POST.get('minutes'), 0, 900, 0))
        night.save(update_fields=['state', 'plays', 'minutes'])
        return JsonResponse({'success': True})
    if action == 'morning' and night.state == 'slept':
        ids, results = {str(c['id']) for c in night.cards}, {}
        for pair in request.POST.get('results', '').split(','):
            card, _, right = pair.partition(':')
            if card in ids and right in ('0', '1'):
                results[card] = int(right)
        if len(results) < 4:
            return bad('Answer the cards first.')
        night.results, night.state = results, 'done'
        night.save(update_fields=['results', 'state'])
        part = lambda on: [results[str(c['id'])] for c in night.cards if c['on'] is on and str(c['id']) in results]
        return JsonResponse({'on': [sum(part(True)), len(part(True))], 'off': [sum(part(False)), len(part(False))], 'plays': night.plays, 'stats': mind.echo_stats(request.user)})
    raise Http404


@login_required
def skies(request):
    mine = Sky.objects.filter(stars__user=request.user).prefetch_related('stars__user')
    past = [s for s in mine if s.state == 'done'][:24]
    live = [s for s in mine if s.state != 'done' and s.created > timezone.now() - timedelta(hours=8)]
    return render(request, 'base/skies.html', {'live': live, 'past': past, 'data': [mind.sky_json(s, s.stars.all(), request.user) for s in past]})


@login_required
@require_POST
def sky_new(request):
    minutes = number(request.POST.get('minutes'), 0, 90, 0)
    if minutes not in (15, 25, 50, 90):
        messages.error(request, 'Pick how long the phones stay down.')
        return redirect('skies')
    for _ in range(6):
        try:
            with transaction.atomic():
                sky = Sky.objects.create(host=request.user, minutes=minutes, code=get_random_string(5, 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'),
                                         name=f'The {random.choice(mind.SKY_A)} {random.choice(mind.SKY_B)}')
            break
        except IntegrityError:
            continue
    SkyStar.objects.create(sky=sky, user=request.user, seen=mind.now_ms())
    return redirect('sky', sky.code)


def _sky(request, code, act=None):
    try:
        return mind.with_sky(code.upper(), request.user, act)
    except Sky.DoesNotExist:
        raise Http404


@login_required
def sky_find(request):
    code = ''.join(c for c in request.GET.get('code', '').upper() if c.isalnum())[:5]
    if Sky.objects.filter(code=code).exists():
        return redirect('sky', code)
    messages.error(request, 'No constellation has that code. Check it with your friend.')
    return redirect('skies')


@login_required
def sky_page(request, code):
    sky, stars = _sky(request, code)
    return render(request, 'base/sky.html', {'sky': sky, 'data': mind.sky_json(sky, stars, request.user)})


@login_required
def sky_state(request, code):
    return JsonResponse(mind.sky_json(*_sky(request, code), request.user))


@login_required
@require_POST
def sky_do(request, code, action):
    if action not in ('join', 'down', 'up', 'beat', 'start'):
        raise Http404
    return JsonResponse(mind.sky_json(*_sky(request, code, mind.sky_act(action, request.user)), request.user))


@login_required
def mirror(request):
    return render(request, 'base/mirror.html', {'data': {'buddy': look(request.user)}})
