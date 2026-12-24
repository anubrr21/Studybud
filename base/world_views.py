import time
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import messaging, play, study, world
from .models import Boss, Buddy, Chat, Duel, FlashDeck, User

PACES = (15, 30, 45, 60)


def people_for(user):
    ids = set(messaging.contacts(user.id)) | set(user.following.values_list('id', flat=True)) | set(user.followers.values_list('id', flat=True))
    return User.objects.filter(id__in=ids - {user.id}).order_by('username')


@login_required
def buddy_page(request):
    data = study.collect(request.user)
    mine = world.refresh_buddy(request.user, data)
    now = world.buddy_json(mine)
    level = study.level_for(data['xp'])
    following = [n for n, at in world.STAGES if at > mine.level]
    friends = list(people_for(request.user)[:24])
    looks = world.buddies([f.id for f in friends])
    return render(request, 'base/buddy.html', {
        'buddy': now, 'level': level, 'stage': world.STAGES[now['s'] - 1][0], 'next_stage': following[0] if following else '',
        'next_level': next((at for _, at in world.STAGES if at > mine.level), None),
        'stages': [{'name': n, 'level': at, 'look': {**now, 's': i, 'm': 'happy'}, 'open': mine.level >= at} for i, (n, at) in enumerate(world.STAGES, 1)],
        'colours': world.COLOURS, 'wardrobe': world.wardrobe(request.user, data), 'hidden': mine.hidden,
        'friends': [{'id': f.id, 'name': f.username, 'buddy': looks[f.id]} for f in friends],
        'streak': study.streak(data['by_day']),
    })


@login_required
@require_POST
def buddy_save(request):
    mine, _ = Buddy.objects.get_or_create(user=request.user)
    if 'name' in request.POST:
        mine.name = request.POST['name'].strip()[:20]
    if request.POST.get('colour') in world.COLOURS:
        mine.colour = request.POST['colour']
    if 'hidden' in request.POST:
        mine.hidden = request.POST['hidden'] == '1'
    for slot in ('hat', 'face'):
        if slot in request.POST:
            want = request.POST[slot]
            if want and not any(w['slot'] == slot and w['id'] == want and w['open'] for w in world.wardrobe(request.user, study.collect(request.user))):
                return JsonResponse({'error': 'That one is still locked.'}, status=400)
            setattr(mine, slot, want)
    mine.save()
    return JsonResponse({'success': True, 'buddy': world.buddy_json(mine)})


@login_required
def buddy_looks(request):
    ids = [int(i) for i in request.GET.get('ids', '').split(',') if i.isdigit() and len(i) < 10][:60]
    return JsonResponse({'buddies': world.buddies(ids)})


@login_required
def bosses(request):
    everyone = world.settled(request.user)
    chats = [{'id': c.id, 'name': c.name if c.is_group else next((p.username for p in c.participants.all() if p != request.user), 'Chat'),
              'people': c.participants.count()} for c in Chat.objects.filter(participants=request.user).prefetch_related('participants')]
    used = request.user.studysession_set.exclude(subject='').values_list('subject', flat=True).order_by('subject').distinct()[:12]
    return render(request, 'base/bosses.html', {
        'alive': [b for b in everyone if b.state == 'alive'], 'over': sorted((b for b in everyone if b.state != 'alive'), key=lambda b: b.ended, reverse=True)[:12],
        'chats': chats, 'chosen_chat': request.GET.get('chat', ''), 'subjects': used, 'paces': PACES, 'looks': range(world.MONSTERS),
        'soon': timezone.localdate() + timedelta(days=14), 'today': timezone.localdate(), 'latest': timezone.localdate() + timedelta(days=180),
    })


@login_required
@require_POST
def boss_new(request):
    p, today = request.POST, timezone.localdate()
    chat = Chat.objects.filter(participants=request.user, id=p['chat']).first() if p.get('chat', '').isdigit() else None
    try:
        exam, pace, look = date.fromisoformat(p.get('exam', '')), int(p.get('pace', 30)), int(p.get('look', 0))
    except ValueError:
        exam, pace, look = None, 0, 0
    subject = p.get('subject', '').strip()[:100]
    problem = ('Name the subject you are fighting for.' if not subject else
               'Pick an exam date between tomorrow and six months from now.' if not exam or not today < exam <= today + timedelta(days=180) else
               'Pick one of the daily goals.' if pace not in PACES else
               'You already have five fights going. Finish one first.' if Boss.objects.filter(creator=request.user, state='alive').count() >= 5 else '')
    if problem:
        messages.error(request, problem)
        return redirect('bosses')
    hp = world.boss_health(chat.participants.count() if chat else 1, (exam - today).days, pace)
    boss = Boss.objects.create(creator=request.user, chat=chat, subject=subject, name=p.get('name', '').strip()[:60] or f'The {subject} Beast'[:60],
                               look=look % world.MONSTERS, exam_on=exam, hp=hp, hp_max=hp, settled_on=today)
    if chat:
        messaging.send(request.user, chat.id, f'⚔️ {boss.name} has appeared! {hp} health, and the exam is on {exam.day} {exam:%B}. Every focus minute hits it: '
                       + request.build_absolute_uri(f'/boss/{boss.id}/'))
    return redirect('boss', boss.id)


def _boss(request, pk):
    if not world.fights(request.user).filter(id=pk).exists():
        raise Http404
    world.settled(request.user)
    return Boss.objects.select_related('chat').get(id=pk)


def _boss_json(boss):
    return {
        'id': boss.id, 'name': boss.name, 'subject': boss.subject, 'look': boss.look, 'hp': boss.hp, 'max': boss.hp_max, 'state': boss.state,
        'fighters': world.fighters(boss),
        'hits': [{'who': h.user.username, 'amount': h.amount, 'kind': h.kind, 'weak': h.weak, 'at': int(h.updated.timestamp() * 1000)}
                 for h in boss.hits.select_related('user')[:10]],
    }


@login_required
def boss_page(request, pk):
    boss = _boss(request, pk)
    left = (boss.exam_on - timezone.localdate()).days
    return render(request, 'base/boss.html', {
        'boss': boss, 'data': _boss_json(boss), 'left': left, 'per_day': -(-boss.hp // max(1, left)), 'heal': world.HEAL,
        'can_end': boss.creator_id == request.user.id,
    })


@login_required
def boss_state(request, pk):
    return JsonResponse(_boss_json(_boss(request, pk)))


@login_required
@require_POST
def boss_end(request, pk):
    get_object_or_404(Boss, id=pk, creator=request.user).delete()
    messages.success(request, 'That fight is over.')
    return redirect('bosses')


@login_required
def duels(request):
    mine = Duel.objects.filter(Q(a=request.user) | Q(b=request.user)).select_related('a', 'b', 'winner')
    rows = []
    for d in mine[:30]:
        me = d.play.get(str(request.user.id), {})
        other = d.b if d.a_id == request.user.id else d.a
        them = d.play.get(str(other.id), {})
        rows.append({'id': d.id, 'title': d.title, 'other': other.username, 'other_id': other.id, 'done': d.done, 'score': me.get('score'), 'theirs': them.get('score') if d.done else None,
                     'won': d.done and d.winner_id == request.user.id, 'draw': d.done and not d.winner_id,
                     'yours': not d.done and not me.get('start'), 'created': d.created})
    decks = [d for d in FlashDeck.objects.filter(Q(user=request.user) | Q(is_public=True)).prefetch_related('cards').order_by('-updated')[:60] if world.can_duel(d)]
    decks.sort(key=lambda d: d.user_id != request.user.id)
    looks = world.buddies([r['other_id'] for r in rows])
    waiting, past = [r for r in rows if not r['done']], [r for r in rows if r['done']][:15]
    return render(request, 'base/duels.html', {
        'open': waiting, 'past': past, 'open_looks': [looks[r['other_id']] for r in waiting], 'past_looks': [looks[r['other_id']] for r in past],
        'people': people_for(request.user), 'decks': decks, 'chosen': request.GET.get('with', ''),
        'wins': mine.filter(winner=request.user).count(), 'played': mine.filter(done=True).count(),
    })


@login_required
@require_POST
def duel_new(request):
    p = request.POST
    other = people_for(request.user).filter(id=p['with']).first() if p.get('with', '').isdigit() else None
    deck = FlashDeck.objects.filter(Q(user=request.user) | Q(is_public=True) | Q(duel__a=request.user) | Q(duel__b=request.user), id=p['deck']).first() if p.get('deck', '').isdigit() else None
    if not other or not deck or not world.can_duel(deck):
        messages.error(request, 'Pick a friend and a deck with at least four different answers.')
        return redirect('duels')
    if Duel.objects.filter(a=request.user, b=other, done=False, created__gte=timezone.now() - timedelta(hours=24)).count() >= 3:
        messages.error(request, f'{other.username} already has three duels waiting from you.')
        return redirect('duels')
    return redirect('duel', world.new_duel(request.user, other, deck).id)


def _duel(request, pk, act=None):
    try:
        return world.with_duel(pk, request.user, act)
    except Duel.DoesNotExist:
        raise Http404


@login_required
def duel_page(request, pk):
    duel, _ = _duel(request, pk)
    return render(request, 'base/duel.html', {'duel': duel, 'data': world.duel_state(duel, request.user), 'other': duel.b if duel.a_id == request.user.id else duel.a})


@login_required
def duel_state(request, pk):
    duel, _ = _duel(request, pk)
    return JsonResponse(world.duel_state(duel, request.user))


@login_required
@require_POST
def duel_go(request, pk):
    duel, out = _duel(request, pk, lambda d: world.duel_go(d, request.user, request.POST.get('alone') == '1'))
    other = duel.b_id if duel.a_id == request.user.id else duel.a_id
    messaging.push([other], t='duel', id=duel.id, what=out)
    return JsonResponse(world.duel_state(duel, request.user))


@login_required
@require_POST
def duel_answer(request, pk):
    try:
        i, choice = int(request.POST.get('i', '')), int(request.POST.get('pick', ''))
    except ValueError:
        return JsonResponse({'error': 'Unknown answer.'}, status=400)
    duel, out = _duel(request, pk, lambda d: world.duel_answer(d, request.user, i, choice))
    state = world.duel_state(duel, request.user)
    if out:
        me = state['me']
        messaging.push([state['them']['id']], t='duel', id=duel.id, what='score', score=me['score'], combo=me['combo'], right=out['right'], over=me['over'])
    return JsonResponse({'result': out, **state})


@login_required
@require_POST
def duel_power(request, pk):
    duel, out = _duel(request, pk, lambda d: world.duel_power(d, request.user, request.POST.get('power')))
    if out is None:
        return JsonResponse({'error': 'You already used that.'}, status=400)
    return JsonResponse({**out, 'state': world.duel_state(duel, request.user)})


@login_required
def campus_page(request):
    mine = world.refresh_buddy(request.user)
    return render(request, 'base/campus_live.html', {'data': {**world.campus(request.user), 'war': play.flags()}, 'hidden': mine.hidden})


@login_required
def campus_state(request):
    return JsonResponse({**world.campus(request.user), 'war': play.flags()})


@login_required
@require_POST
def wave(request, pk):
    waved = {k: t for k, t in request.session.get('waved', {}).items() if time.time() - t < 60}
    if str(pk) in waved or len(waved) >= 10 or pk == request.user.id:
        return JsonResponse({'error': 'You just waved. Give them a minute.'}, status=429)
    if not User.objects.filter(id=pk).exclude(buddy__hidden=True).exists():
        raise Http404
    request.session['waved'] = {**waved, str(pk): time.time()}
    messaging.push([pk], t='wave', who=request.user.username, id=request.user.id, buddy=world.buddies([request.user.id])[request.user.id])
    return JsonResponse({'success': True})


@login_required
def ghost_page(request):
    return render(request, 'base/ghost.html', {'data': {**world.ghost(request.user), 'buddy': world.buddy_json(world.refresh_buddy(request.user))}})


@login_required
def wrapped_page(request):
    span = request.GET.get('span') if request.GET.get('span') in world.SPANS else 'week'
    return render(request, 'base/wrapped.html', {'data': world.wrapped(request.user, span), 'span': span, 'spans': [(k, v[0]) for k, v in world.SPANS.items()]})
