import asyncio
import json
import time
import uuid
from collections import deque

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.utils import timezone

from . import messaging, nudges, presence, push
from .models import User


class LiveConsumer(AsyncWebsocketConsumer):
    user = None

    async def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            return await self.close()
        self.user, self.recent, self.link = user, deque(maxlen=25), uuid.uuid4().hex[:12]
        await self.channel_layer.group_add(f'user_{user.id}', self.channel_name)
        await self.channel_layer.group_add('live', self.channel_name)
        await self.accept()
        was_here = await presence.people('site')
        await presence.join('site', user.id, self.link)
        self.staying = asyncio.ensure_future(presence.stay('site', user.id, self.link))
        here, focus = was_here | {user.id}, await presence.focusing()
        contacts = await database_sync_to_async(messaging.contacts)(user.id)
        await self.tell(t='online', users=[c for c in contacts if c in here],
                        focus={c: focus[c] for c in contacts if c in focus}, here=len(here))
        if user.id not in was_here:
            await self.presence(contacts, True)
            await self.count(len(here))
        await database_sync_to_async(messaging.receipt_all)(user)
        await database_sync_to_async(nudges.refresh)(user.id, force=False)

    async def disconnect(self, code):
        if not self.user:
            return
        if hasattr(self, 'staying'):
            self.staying.cancel()
        await presence.leave('site', self.user.id, self.link)
        await presence.leave('looking', self.user.id, self.link)
        here = await presence.people('site')
        if self.user.id not in here:
            await database_sync_to_async(
                User.objects.filter(id=self.user.id).update)(last_seen=timezone.now())
            await self.presence(await database_sync_to_async(messaging.contacts)(self.user.id), False)
            await self.count(len(here))
        await self.channel_layer.group_discard(f'user_{self.user.id}', self.channel_name)
        await self.channel_layer.group_discard('live', self.channel_name)

    async def count(self, n):
        await self.channel_layer.group_send('live', {'type': 'event', 'payload': {'t': 'here', 'n': n}})

    async def presence(self, contacts, on):
        uid = self.user.id
        focus = (await presence.focusing()).get(uid)
        for c in contacts:
            await self.channel_layer.group_send(f'user_{c}', {'type': 'event', 'payload': {
                't': 'presence', 'user': uid, 'on': on, 'focus': focus,
                'seen': int(time.time() * 1000)}})

    async def tell(self, **payload):
        await self.send(text_data=json.dumps(payload))

    async def event(self, event):
        await self.tell(**event['payload'])

    async def receive(self, text_data=None, bytes_data=None):
        try:
            d = json.loads(text_data)
            kind = d['t']
            await self.handle(kind, d)
        except messaging.Refused as e:
            await self.tell(t='refused', why=str(e), key=d.get('key'))
        except (KeyError, TypeError, ValueError):
            await self.tell(t='refused', why='That did not work. Reload the page and try again.')

    async def handle(self, kind, d):
        call, me = database_sync_to_async, self.user
        if kind == 'send':
            now = time.monotonic()
            if len(self.recent) == self.recent.maxlen and now - self.recent[0] < 10:
                raise messaging.Refused('That was a lot of messages. Wait a few seconds.')
            self.recent.append(now)
            await call(messaging.send)(me, int(d['chat']), d['body'], parent=d.get('parent'), key=d.get('key'), wait=False)
        elif kind == 'typing':
            chat = int(d['chat'])
            await call(messaging.membership)(me, chat)
            await call(messaging.push)([u for u in await call(messaging.member_ids)(chat) if u != me.id],
                                       t='typing', chat=chat, user=me.id, on=bool(d.get('on')), voice=bool(d.get('voice')))
        elif kind == 'study':
            await call(messaging.study_together)(me, int(d['chat']), d['minutes'])
        elif kind in ('got', 'read'):
            await call(messaging.receipt)(me, int(d['chat']), read=kind == 'read')
        elif kind == 'react':
            await call(messaging.react)(me, int(d['id']), d['emoji'])
        elif kind == 'vote':
            await call(messaging.vote)(me, int(d['id']), d['choice'])
        elif kind == 'edit':
            await call(messaging.edit)(me, int(d['id']), d['body'])
        elif kind == 'delete':
            await call(messaging.delete)(me, int(d['id']), everyone=bool(d.get('everyone')))
        elif kind == 'pin':
            await call(messaging.pin)(me, int(d['id']))
        elif kind == 'star':
            await call(messaging.star)(me, int(d['id']))
        elif kind == 'focus':
            ends = d.get('ends')
            now = time.time() * 1000
            ends = int(ends) if ends and now < float(ends) < now + 4 * 3600e3 else None
            if await presence.focus(me.id, ends):
                await self.presence(await call(messaging.contacts)(me.id), True)
                await call(nudges.refresh)(me.id)
                if ends and ends - now > 10 * 60000:
                    await call(push.friend_active)(me, f'{me.username} just sat down to study 👀', 'Pull up a chair. Focus is easier with company.', '/focus/', wait=False)
        elif kind == 'look':
            if d.get('on'):
                await presence.join('looking', me.id, self.link)
            else:
                await presence.leave('looking', me.id, self.link)
