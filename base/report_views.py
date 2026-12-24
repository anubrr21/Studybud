from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils.text import slugify
from django.views.decorators.http import require_GET, require_POST

from . import messaging, report_pdf, reports
from .models import User


def api(view):
    @login_required
    @wraps(view)
    def inner(request, *args, **kwargs):
        try:
            return JsonResponse(view(request, *args, **kwargs))
        except (messaging.Refused, reports.BadPeriod) as e:
            return JsonResponse({'error': str(e)}, status=400)
    return inner


def built(user, asked):
    return reports.build(user, asked.get('period') or 'week', asked.get('from'), asked.get('to'))


def picked(d, asked):
    return reports.card(d, asked.get('subjects') != '0', asked.get('hours') != '0')


@login_required
@require_GET
def progress(request):
    key = request.GET.get('period')
    return render(request, 'base/progress.html', {'periods': reports.PERIODS, 'key': key if key in reports.LABELS or key == 'custom' else 'week'})


@require_GET
@api
def numbers(request):
    d = built(request.user, request.GET)
    return picked(d, request.GET) if request.GET.get('card') else d


@login_required
@require_GET
def pdf(request):
    try:
        d = built(request.user, request.GET)
    except reports.BadPeriod as e:
        return HttpResponse(str(e), status=400, content_type='text/plain')
    name = f'StudyBuddy-{slugify(d["name"]) or "progress"}-{d["first"]}-to-{d["last"]}.pdf'
    return HttpResponse(report_pdf.draw(d, request.GET.get('place')), content_type='application/pdf', headers={
        'Content-Disposition': f'attachment; filename="{name}"', 'Cache-Control': 'private, no-store'})


@require_GET
@api
def people(request):
    box = messaging.chat_rows(request.user)
    rows, known = [], {request.user.id}
    for c in box['chats']:
        if c['group']:
            rows.append({'to': f'c{c["id"]}', 'name': c['name'], 'note': f'{len(c["members"])} people', 'face': ''})
        elif c['other']:
            known.add(c['other'])
            p = box['people'][c['other']]
            rows.append({'to': f'c{c["id"]}', 'name': p['name'], 'note': '', 'face': p['face']})
    near = User.objects.filter(id__in=[*request.user.following.values_list('id', flat=True), *request.user.followers.values_list('id', flat=True)]).exclude(id__in=known)[:60]
    rows += [{'to': f'u{u.id}', 'name': u.username or 'Someone', 'note': 'Starts a new chat', 'face': u.avatar_url} for u in near]
    return {'rows': rows}


@require_POST
@api
def share(request):
    wanted = list(dict.fromkeys(t for t in request.POST.get('to', '').split(',') if t[:1] in 'cu' and t[1:].isdigit()))
    if not wanted:
        raise messaging.Refused('Pick who to send it to.')
    if len(wanted) > 5:
        raise messaging.Refused('You can share with up to 5 chats at once.')
    card = picked(reports.build(request.user, request.POST.get('period') or 'week', request.POST.get('from'), request.POST.get('to_day')), request.POST)
    near = {*request.user.following.values_list('id', flat=True), *request.user.followers.values_list('id', flat=True)}
    chats = []
    for t in wanted:
        n = int(t[1:])
        if t[0] == 'c':
            chats.append(messaging.membership(request.user, n).chat_id)
        elif n in near and n != request.user.id:
            chats.append(messaging.direct_chat(request.user, User.objects.get(id=n)).id)
        else:
            raise messaging.Refused('You can share with your chats and the people you follow.')
    for chat_id in dict.fromkeys(chats):
        messaging.send_progress(request.user, chat_id, card, request.POST.get('words'))
    return {'success': True, 'chats': list(dict.fromkeys(chats))}
