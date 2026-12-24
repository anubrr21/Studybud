import hmac
import os
import uuid

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import nudges, push
from .models import Device


def forget_device(request):
    device = request.session.pop('device', None)
    if device:
        Device.objects.filter(push_id=device, user_id=request.user.id).delete()


def _switch_on(user):
    if not user.push_on:
        user.push_on = True
        user.save(update_fields=['push_on'])
        nudges.refresh(user.id)


@login_required
def settings_page(request):
    return render(request, 'base/notification_settings.html', {
        'choices': [(k, label, hint, push.chosen(request.user, k)) for k, label, hint in push.CHOICES],
    })


@login_required
@require_POST
def subscribed(request):
    try:
        device_id = uuid.UUID(request.POST.get('device', ''))
    except ValueError:
        return JsonResponse({'error': 'Unknown device.'}, status=400)
    old = Device.objects.filter(push_id=device_id).first()
    renew = bool(old and old.stale)
    device, _ = Device.objects.update_or_create(push_id=device_id, defaults={'user': request.user, 'stale': False})
    if renew:
        device.delete()
    else:
        request.session['device'] = str(device_id)
    _switch_on(request.user)
    return JsonResponse({'success': True, 'renew': renew})


@login_required
@require_POST
def unsubscribed(request):
    forget_device(request)
    return JsonResponse({'success': True})


@login_required
@require_POST
def choose(request):
    kind = request.POST.get('kind')
    if kind not in {k for k, _, _ in push.CHOICES}:
        return JsonResponse({'error': 'Unknown choice.'}, status=400)
    request.user.push_prefs = {**request.user.push_prefs, kind: request.POST.get('on') == '1'}
    request.user.save(update_fields=['push_prefs'])
    nudges.refresh(request.user.id)
    return JsonResponse({'success': True})


@login_required
@require_POST
def try_one(request):
    if not push.key():
        return JsonResponse({'error': 'Notifications are not switched on for StudyBuddy yet.'}, status=503)
    now = timezone.now().timestamp()
    if now - request.session.get('push_tried', 0) < 20:
        return JsonResponse({'error': 'One is already on its way. Try again in a few seconds.'}, status=429)
    sent = push.direct(request.user.id, 'Knock knock 🚪', 'It works. This is how StudyBuddy will reach you.', '/notifications/settings/', topic='test')
    if not sent:
        return JsonResponse({'error': 'It could not be sent. Allow notifications on this device, wait a few seconds and try again.'}, status=502)
    request.session['push_tried'] = now
    _switch_on(request.user)
    return JsonResponse({'success': True})


def daily(request):
    secret = os.environ.get('CRON_SECRET')
    if secret and not hmac.compare_digest(request.headers.get('Authorization', '').encode(), f'Bearer {secret}'.encode()):
        return HttpResponse(status=401)
    return JsonResponse({'success': True, 'people': nudges.everyone() if push.key() else 0})
