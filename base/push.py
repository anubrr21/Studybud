import asyncio
import logging
import os

import requests
from asgiref.sync import async_to_sync, sync_to_async
from django.conf import settings
from django.templatetags.static import static
from django.utils import timezone
from django.utils.crypto import salted_hmac

from . import presence
from .models import Device, Nudge, User

APP_ID = '9a9d316f-aaeb-4eca-95ee-c70a32e1b3d1'
API = 'https://api.onesignal.com/notifications'
CHOICES = [
    ('chats', 'Chat messages', 'New messages, except in chats you muted'),
    ('preview', 'Show message text', 'Turn off to hide what a message says on your lock screen'),
    ('rooms', 'Rooms and followers', 'Comments, likes and new followers'),
    ('friends', 'Friends studying', 'When someone you follow starts focusing or opens a room, once a day at most'),
    ('play', 'Bosses and duels', 'Duel invites, results, and when a boss falls or heals'),
    ('timer', 'Focus timer', 'When your focus block is finished'),
    ('plans', 'Study plans', 'Before a planned session starts'),
    ('habits', 'Streaks and flashcards', 'When a streak is about to end or cards are due'),
    ('weekly', 'Weekly goal and recap', 'Friday and Sunday evenings'),
    ('quiet', 'Stay quiet while I focus', 'Hold back messages and alerts while your focus timer is running'),
]
OFF_AT_FIRST = {'quiet'}
PER_PERSON = 5
log = logging.getLogger(__name__)
running = set()


def key():
    return os.environ.get('ONESIGNAL_REST_API_KEY', '').strip()


def push_id(user_id):
    return salted_hmac('studybuddy.push', str(user_id)).hexdigest()[:40]


def chosen(user, kind):
    return user.push_prefs.get(kind, kind not in OFF_AT_FIRST)


def wants(user, kind):
    return bool(user.push_on and chosen(user, kind))


def targets(user_ids):
    found = {}
    for user_id, device in Device.objects.filter(user_id__in=user_ids).values_list('user_id', 'push_id'):
        found.setdefault(user_id, []).append(str(device))
    known = [d for devices in found.values() for d in devices[:PER_PERSON]]
    unknown = [push_id(u) for u in user_ids if u not in found]
    return ([{'include_subscription_ids': known}] if known else []) + (
        [{'include_aliases': {'external_id': unknown}}] if unknown else [])


def mark_stale(devices):
    Device.objects.filter(push_id__in=devices).update(stale=True)


def direct(user_id, *args, **kwargs):
    sent = ''
    for to in targets([user_id]):
        sent, dead = post(to, *args, **kwargs)
        if dead:
            mark_stale(dead)
    return sent


def post(to, title, body, url, topic='', at=None, once=None):
    icon = settings.SITE_URL + static('images/app/icon-192.png')
    data = {
        'app_id': APP_ID, 'target_channel': 'push',
        **to, 'headings': {'en': title}, 'contents': {'en': body}, 'url': settings.SITE_URL + url,
        'chrome_web_icon': icon, 'firefox_icon': icon,
        'chrome_web_badge': settings.SITE_URL + static('images/app/badge-96.png'),
        'ttl': 4 * 3600 if at else 24 * 3600, 'priority': 10,
    }
    if topic:
        data['web_push_topic'] = topic
    if at:
        data['send_after'] = at.isoformat(timespec='seconds')
    if once:
        data['idempotency_key'] = once
    try:
        reply = requests.post(API, timeout=6, headers={'Authorization': f'Key {key()}'}, json=data)
        answer = reply.json()
        sent, errors = (answer.get('id') or '') if reply.ok else '', answer.get('errors')
        if not sent or errors:
            log.warning('Push not sent to everyone: %s %s', reply.status_code, reply.text[:300])
        dead = []
        if reply.ok and not sent:
            dead = to.get('include_subscription_ids', [])
        elif isinstance(errors, dict):
            dead = [d for d in to.get('include_subscription_ids', []) if d in (errors.get('invalid_player_ids') or [])]
        return sent, dead
    except (requests.RequestException, ValueError) as e:
        log.warning('Push failed: %s', type(e).__name__)
        return '', []


def cancel(message_id):
    try:
        reply = requests.delete(f'{API}/{message_id}', params={'app_id': APP_ID}, timeout=6,
                                headers={'Authorization': f'Key {key()}'})
        return reply.ok or reply.status_code == 404
    except requests.RequestException as e:
        log.warning('Push cancel failed: %s', type(e).__name__)
        return False


async def _start(work, wait):
    task = asyncio.ensure_future(work)
    running.add(task)
    task.add_done_callback(running.discard)
    if wait:
        await task


async def _send(batches):
    for batch in batches:
        _, dead = await sync_to_async(post, thread_sensitive=False)(*batch)
        if dead:
            await sync_to_async(mark_stale)(dead)


def notify(user_ids, kind, title, body, url, topic='', hidden='', once='', wait=True):
    asked = set(user_ids)
    if not asked or not key():
        return 0
    try:
        focusing = set(async_to_sync(presence.focusing)())
        ready = list(User.objects.filter(id__in=asked, push_on=True))
        busy = {u.id for u in ready if u.id in focusing and wants(u, 'quiet')}
        people = [u for u in ready if u.id not in busy and wants(u, kind)]
        if once:
            people = [u for u in people if Nudge.objects.get_or_create(
                user=u, key=once, defaults={'send_at': timezone.now(), 'title': title[:200]})[1]]
        log.info('Push %s: asked %s, ready %s, quiet %s, sending %s', kind, len(asked), len(ready), len(busy), len(people))
        shown = [u.id for u in people if not hidden or wants(u, 'preview')]
        secret = [u.id for u in people if u.id not in shown]
        batches = [(to, title, text[:180], url, topic) for ids, text in ((shown, body), (secret, hidden)) if ids for to in targets(ids)]
        if batches:
            async_to_sync(_start)(_send(batches), wait)
        return len(people)
    except Exception:
        log.exception('Notification failed')
        return 0


def friends(user):
    return list(user.followers.filter(push_on=True).values_list('id', flat=True))


def friend_active(user, title, body, url, wait=True):
    now = timezone.localtime()
    if 8 <= now.hour < 22:
        notify(friends(user), 'friends', title, body, url, topic='friends', once=f'friend:{now:%Y-%m-%d}', wait=wait)
