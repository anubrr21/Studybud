import base64
from datetime import date, timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.views.decorators.http import require_POST

from . import messaging, play, presence, study, world
from .models import Boss, Buddy, Capsule, Chat, ExamPlan, ExamTopic, FlashDeck, Flashcard, Heist, RadioShow, Room, Take, Trip
from .world_views import people_for

SOUNDS = {'audio/webm': 'webm', 'audio/mp4': 'm4a', 'audio/ogg': 'ogg', 'audio/mpeg': 'mp3'}


def bad(why, status=400):
    return JsonResponse({'error': why}, status=status)


def number(value, low, high, other):
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return other


def recording(request, limit):
    f = request.FILES.get('audio')
    kind = (f.content_type or '').split(';')[0].strip().lower() if f else ''
    if not f or kind not in SOUNDS or not 0 < f.size <= limit:
        return None, None
    return f, kind


def play_audio(field, kind):
    if hasattr(field.storage, 'link'):
        response = redirect(field.storage.link(field.name, download=False))
        response['Cache-Control'] = 'private, max-age=1800'
        return response
    try:
        response = FileResponse(field.open('rb'), content_type=kind)
    except FileNotFoundError:
        raise Http404
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, max-age=3600'
    return response


def chat_choices(user):
    return [{'id': c.id, 'people': c.participants.count(), 'name': c.name if c.is_group else next((p.username for p in c.participants.all() if p != user), 'Chat')}
            for c in Chat.objects.filter(participants=user).prefetch_related('participants')]


@login_required
def heists(request):
    mine = Heist.objects.filter(Q(crew__user=request.user) | Q(chat__participants=request.user, state='waiting', created__gte=timezone.now() - timedelta(hours=6))).distinct()
    for h in mine.filter(state='running'):
        play.with_heist(h.id, request.user) if h.chat.participants.filter(id=request.user.id).exists() else None
    mine = Heist.objects.filter(id__in=mine.values('id')).annotate(size=Count('crew'))[:30]
    return render(request, 'base/heists.html', {
        'open': [h for h in mine if h.state in ('waiting', 'running')], 'past': [h for h in mine if h.state in ('won', 'lost')],
        'chats': [c for c in chat_choices(request.user) if c['people'] > 1], 'chosen': request.GET.get('chat', ''), 'roles': play.ROLES,
    })


@login_required
@require_POST
def heist_new(request):
    chat = Chat.objects.filter(participants=request.user, id=number(request.POST.get('chat'), 0, 10 ** 9, 0)).first()
    minutes = number(request.POST.get('minutes'), 0, 90, 0)
    if not chat or minutes not in (25, 50, 90):
        messages.error(request, 'Pick a chat with your crew in it and how long the job takes.')
        return redirect('heists')
    if Heist.objects.filter(host=request.user, created__gte=timezone.now() - timedelta(minutes=10)).count() >= 3:
        messages.error(request, 'That’s a lot of heists. Finish one first.')
        return redirect('heists')
    heist = Heist.objects.create(host=request.user, chat=chat, minutes=minutes, name=play.VAULTS[timezone.now().second % len(play.VAULTS)])
    messaging.send(request.user, chat.id, f'🏦 I’m robbing {heist.name} and I need a crew. {minutes} minutes, nobody leaves the app. Pick your role: '
                   + request.build_absolute_uri(f'/heist/{heist.id}/'))
    return redirect('heist', heist.id)


def _heist(request, pk, act=None):
    try:
        return play.with_heist(pk, request.user, act)
    except Heist.DoesNotExist:
        raise Http404


@login_required
def heist_page(request, pk):
    heist, crew, _ = _heist(request, pk)
    return render(request, 'base/heist.html', {'heist': heist, 'data': play.heist_json(heist, crew, request.user)})


@login_required
def heist_state(request, pk):
    heist, crew, _ = _heist(request, pk)
    return JsonResponse(play.heist_json(heist, crew, request.user))


@login_required
@require_POST
def heist_do(request, pk, action):
    if action not in ('join', 'leave', 'here', 'away', 'start', 'power'):
        raise Http404
    try:
        heist, crew, out = _heist(request, pk, play.heist_act(action, request.user, request.POST.get('role', '')))
    except IntegrityError:
        return bad('Someone just took that role.')
    if out == 'news':
        messaging.push(set(messaging.member_ids(heist.chat_id)) - {request.user.id}, t='heist', id=heist.id, what=action, who=request.user.username)
    elif out:
        return bad(out)
    return JsonResponse(play.heist_json(heist, crew, request.user))


@login_required
def houses(request):
    return render(request, 'base/houses.html', {'data': play.war_json(request.user)})


@login_required
def houses_state(request):
    return JsonResponse(play.war_json(request.user))


@login_required
@require_POST
def house_join(request):
    play.join_house(request.user)
    return JsonResponse(play.war_json(request.user))


@login_required
@require_POST
def house_target(request):
    play.join_house(request.user)
    mine = Buddy.objects.get(user=request.user)
    mine.target = number(request.POST.get('building'), 0, len(play.BUILDINGS) - 1, mine.target)
    mine.save(update_fields=['target'])
    return JsonResponse(play.war_json(request.user))


@login_required
def adventures(request):
    trips = list(Trip.objects.filter(user=request.user)[:400])
    found = {}
    for t in trips:
        found[t.place] = found.get(t.place, 0) + 1
    return render(request, 'base/adventures.html', {'data': {
        'buddy': world.buddy_json(world.refresh_buddy(request.user)), 'places': [{**play.place_json(k), 'times': found.get(k, 0)} for k in play.PLACES],
        'cards': [{'id': t.place, 'min': t.minutes, 'at': int(t.created.timestamp() * 1000)} for t in trips[:24] if t.place in play.PLACES]}})


@login_required
def palace(request):
    now, rooms = timezone.now(), []
    for deck in FlashDeck.objects.filter(user=request.user).prefetch_related('cards'):
        states = [play.palace_card(c, now)['state'] for c in deck.cards.all()]
        if states:
            rooms.append({'id': deck.id, 'title': deck.title, 'count': len(states), **{s: states.count(s) for s in ('new', 'cobweb', 'dusty', 'clean', 'glow')}})
    return render(request, 'base/palace.html', {'rooms': rooms, 'data': {'rooms': rooms, 'buddy': world.buddies([request.user.id])[request.user.id]}})


@login_required
def palace_room(request, pk):
    deck, now = get_object_or_404(FlashDeck, id=pk, user=request.user), timezone.now()
    order = {'cobweb': 0, 'dusty': 1, 'new': 2, 'clean': 3, 'glow': 4}
    cards = sorted((play.palace_card(c, now) for c in deck.cards.all()), key=lambda c: order[c['state']])[:60]
    return render(request, 'base/palace_room.html', {'deck': deck, 'data': {
        'cards': sorted(cards, key=lambda c: c['id']), 'buddy': world.buddies([request.user.id])[request.user.id]}})


def take_json(t, user):
    return {'id': t.id, 'q': t.card.front, 'who': t.user.username, 'mine': t.user_id == user.id, 'got': t.got, 'parts': t.parts, 'seconds': t.seconds,
            'shared': t.shared, 'at': int(t.created.timestamp() * 1000)}


@login_required
def teach(request):
    cards = Flashcard.objects.filter(deck__user=request.user).exclude(back='').select_related('deck')
    if request.GET.get('deck', '').isdigit():
        cards = cards.filter(deck_id=request.GET['deck'])
    pool = list(cards.order_by('due')[:20])
    friends = Take.objects.filter(user__in=people_for(request.user), shared=True).select_related('card', 'user')[:12]
    return render(request, 'base/teach.html', {'data': {
        'cards': [{'id': c.id, 'q': c.front, 'a': c.back, 'deck': c.deck.title} for c in pool], 'buddy': world.buddies([request.user.id])[request.user.id],
        'mine': [take_json(t, request.user) for t in Take.objects.filter(user=request.user).select_related('card', 'user')[:12]],
        'friends': [take_json(t, request.user) for t in friends]}})


@login_required
@require_POST
def take_save(request):
    card = get_object_or_404(Flashcard, id=number(request.POST.get('card'), 0, 10 ** 12, 0), deck__user=request.user)
    f, kind = recording(request, 3 * 1024 * 1024)
    if not f:
        return bad('That recording could not be used. Try again.')
    parts = number(request.POST.get('parts'), 1, 20, 1)
    f.name = f'{get_random_string(20)}.{SOUNDS[kind]}'
    take = Take.objects.create(user=request.user, card=card, audio=f, kind=kind, parts=parts, got=number(request.POST.get('got'), 0, parts, 0),
                               seconds=number(request.POST.get('seconds'), 0, 180, 0), shared=request.POST.get('shared') == '1')
    for old in Take.objects.filter(user=request.user)[60:]:
        old.audio.delete(save=False)
        old.delete()
    return JsonResponse({'success': True, 'take': take_json(take, request.user)})


@login_required
def take_audio(request, pk):
    take = get_object_or_404(Take, id=pk)
    if take.user_id != request.user.id and not (take.shared and people_for(request.user).filter(id=take.user_id).exists()):
        raise Http404
    return play_audio(take.audio, take.kind)


@login_required
@require_POST
def take_do(request, pk, action):
    take = get_object_or_404(Take, id=pk, user=request.user)
    if action == 'share':
        take.shared = not take.shared
        take.save(update_fields=['shared'])
    elif action == 'remove':
        take.audio.delete(save=False)
        take.delete()
    else:
        raise Http404
    return JsonResponse({'success': True, 'shared': take.shared})


@login_required
def capsules(request):
    play.ripen(request.user)
    mine = Capsule.objects.filter(owner=request.user).select_related('author', 'boss')
    return render(request, 'base/capsules.html', {
        'ready': [c for c in mine if c.ready and not c.opened], 'opened': [c for c in mine if c.opened],
        'sealed': [{'c': c, 'line': play.capsule_line(c)} for c in mine if not c.ready],
        'sent': [{'c': c, 'line': play.capsule_line(c)} for c in Capsule.objects.filter(author=request.user).exclude(owner=request.user).select_related('owner', 'boss')[:20]],
        'people': people_for(request.user), 'bosses': world.fights(request.user).filter(state='alive'),
        'tomorrow': timezone.localdate() + timedelta(days=1), 'latest': timezone.localdate() + timedelta(days=1096),
    })


@login_required
@require_POST
def capsule_new(request):
    p, today = request.POST, timezone.localdate()
    owner = request.user if not p.get('to') else people_for(request.user).filter(id=number(p['to'], 0, 10 ** 9, 0)).first()
    if not owner:
        return bad('Pick someone you follow or chat with.')
    text, lock = p.get('text', '').strip()[:3000], p.get('lock')
    f, kind = recording(request, 3 * 1024 * 1024)
    if not text and not f:
        return bad('Write or record something to put inside.')
    if Capsule.objects.filter(author=request.user, opened=None).count() >= 40:
        return bad('You have 40 sealed capsules already. Open some first.')
    capsule = Capsule(author=request.user, owner=owner, text=text, lock=lock)
    amount = number(p.get('amount'), 1, 1000, 0)
    if lock == 'date':
        try:
            capsule.open_on = date.fromisoformat(p.get('date', ''))
        except ValueError:
            return bad('Pick a day for it to open.')
        if not today < capsule.open_on <= today + timedelta(days=1096):
            return bad('Pick a day between tomorrow and three years from now.')
    elif lock == 'boss':
        capsule.boss = Boss.objects.filter(id__in=world.fights(request.user).values('id'), state='alive', id=number(p.get('boss'), 0, 10 ** 9, 0)).first()
        if not capsule.boss or not world.fights(owner).filter(id=capsule.boss_id).exists():
            return bad('Pick a boss that you’re both fighting.')
    elif lock in ('hours', 'streak', 'level') and amount:
        data = study.collect(owner)
        if lock == 'hours':
            capsule.target = data['total_minutes'] + amount * 60
        else:
            now = study.streak(data['by_day']) if lock == 'streak' else study.level_for(data['xp'])['level']
            capsule.target = amount if owner != request.user or amount > now else 0
            if not capsule.target:
                return bad('You’re already there. Aim higher.')
    else:
        return bad('Choose what opens it.')
    if f:
        f.name = f'{get_random_string(20)}.{SOUNDS[kind]}'
        capsule.audio, capsule.kind = f, kind
    capsule.save()
    if owner != request.user:
        messaging.push([owner.id], t='capsule', who=request.user.username)
    return JsonResponse({'success': True})


@login_required
@require_POST
def capsule_open(request, pk):
    play.ripen(request.user)
    c = get_object_or_404(Capsule, id=pk, owner=request.user)
    if not c.ready:
        return bad('Not yet. It’s still sealed.', 403)
    if not c.opened:
        c.opened = timezone.now()
        c.save(update_fields=['opened'])
    return JsonResponse({'text': c.text, 'audio': bool(c.audio), 'from': '' if c.author_id == c.owner_id else c.author.username, 'at': int(c.created.timestamp() * 1000)})


@login_required
def capsule_audio(request, pk):
    c = get_object_or_404(Capsule, id=pk, owner=request.user)
    if not c.opened or not c.audio:
        raise Http404
    return play_audio(c.audio, c.kind)


@login_required
@require_POST
def capsule_remove(request, pk):
    c = get_object_or_404(Capsule, id=pk, owner=request.user)
    if c.audio:
        c.audio.delete(save=False)
    c.delete()
    return redirect('capsules')


@login_required
def exams(request):
    plans = [{'p': p, 'f': play.forecast(p)} for p in ExamPlan.objects.filter(user=request.user).prefetch_related('topics')]
    return render(request, 'base/exams.html', {'plans': plans, 'tomorrow': timezone.localdate() + timedelta(days=1), 'latest': timezone.localdate() + timedelta(days=365),
                                               'soon': timezone.localdate() + timedelta(days=21)})


@login_required
@require_POST
def exam_new(request):
    p, today = request.POST, timezone.localdate()
    try:
        exam = date.fromisoformat(p.get('exam', ''))
    except ValueError:
        exam = None
    topics, subject = play.read_syllabus(p.get('syllabus', '')), p.get('subject', '').strip()[:100]
    problem = ('Name the subject.' if not subject else 'Pick an exam date within the next year.' if not exam or not today < exam <= today + timedelta(days=365)
               else 'Add at least one topic, one per line.' if not topics else 'You already have ten plans. Remove one first.' if request.user.exam_plans.count() >= 10 else '')
    if problem:
        messages.error(request, problem)
        return redirect('exams')
    plan = ExamPlan.objects.create(user=request.user, subject=subject, exam_on=exam)
    ExamTopic.objects.bulk_create(ExamTopic(plan=plan, title=t, minutes=m) for t, m in topics)
    return redirect('exam', plan.id)


@login_required
def exam_page(request, pk):
    plan = get_object_or_404(ExamPlan, id=pk, user=request.user)
    f = play.forecast(plan)
    look = world.buddies([request.user.id])[request.user.id]
    return render(request, 'base/exam.html', {'plan': plan, 'f': f, 'topics': plan.topics.all(), 'data': {'futures': f['futures'], 'days': f['days'], 'done': f['percent'], 'buddy': look}})


@login_required
@require_POST
def exam_remove(request, pk):
    get_object_or_404(ExamPlan, id=pk, user=request.user).delete()
    return redirect('exams')


@login_required
@require_POST
def exam_topics(request, pk):
    plan = get_object_or_404(ExamPlan, id=pk, user=request.user)
    room = 120 - plan.topics.count()
    ExamTopic.objects.bulk_create(ExamTopic(plan=plan, title=t, minutes=m) for t, m in play.read_syllabus(request.POST.get('syllabus', ''))[:max(0, room)])
    return redirect('exam', plan.id)


@login_required
@require_POST
def exam_topic(request, pk):
    topic = get_object_or_404(ExamTopic, id=pk, plan__user=request.user)
    if request.POST.get('do') == 'remove':
        topic.delete()
    else:
        topic.spent = 0 if topic.spent >= topic.minutes else topic.minutes
        topic.save(update_fields=['spent'])
    return redirect('exam', topic.plan_id)


STATIONS = ('lofi', 'space', 'piano', 'arcade')
MIX = ('rain', 'waves', 'fire', 'brown')


def listeners(room_id):
    async def look():
        return await presence.people(f'room{room_id}')
    return async_to_sync(look)()


def tell_room(room_id, **payload):
    async_to_sync(get_channel_layer().group_send)(f'room_{room_id}', {'type': 'relay', 'payload': payload})


@login_required
def radio(request):
    shows = []
    for show in RadioShow.objects.select_related('room', 'dj').order_by('-updated')[:40]:
        here = listeners(show.room_id)
        if show.dj_id in here:
            shows.append({'show': show, 'count': len(here), 'buddy': world.buddies([show.dj_id])[show.dj_id]})
    rooms = Room.objects.filter(Q(host=request.user) | Q(participants=request.user)).distinct()[:12]
    return render(request, 'base/radio.html', {'shows': shows, 'looks': [s['buddy'] for s in shows], 'rooms': rooms})


@login_required
@require_POST
def radio_set(request, pk):
    room = get_object_or_404(Room, id=pk)
    show, here = RadioShow.objects.filter(room=room).select_related('dj').first(), listeners(pk)
    if request.user.id not in here:
        return bad('Open the room first.', 403)
    if show and show.dj_id != request.user.id and show.dj_id in here:
        return bad(f'{show.dj.username} is the DJ right now.', 403)
    if request.POST.get('off') == '1':
        if show:
            show.delete()
        tell_room(pk, type='radio', show=None)
        return JsonResponse({'show': None})
    station = request.POST.get('station')
    if station not in STATIONS:
        return bad('Unknown station.')
    mix = {k: number(request.POST.get(k), 0, 100, 0) for k in MIX}
    show, _ = RadioShow.objects.update_or_create(room=room, defaults={'dj': request.user, 'station': station, 'mix': mix})
    tell_room(pk, type='radio', show=play.show_json(show))
    return JsonResponse({'show': play.show_json(show)})


@login_required
@require_POST
def shout(request, pk):
    room = get_object_or_404(Room, id=pk)
    if request.user.id not in listeners(pk):
        return bad('Open the room first.', 403)
    if room.focus_ends and room.focus_ends > timezone.now():
        return bad('Shout-outs are for breaks. Wait for the timer to finish.')
    if world.now_ms() - request.session.get('shouted', 0) < 8000:
        return bad('One at a time. Give it a few seconds.', 429)
    f, kind = recording(request, 90 * 1024)
    if not f:
        return bad('That shout-out was too long. Keep it under 8 seconds.')
    request.session['shouted'] = world.now_ms()
    tell_room(pk, type='shout', who=request.user.username, uid=request.user.id, buddy=world.buddies([request.user.id])[request.user.id],
              audio=f'data:{kind};base64,{base64.b64encode(f.read()).decode()}')
    return JsonResponse({'success': True})
