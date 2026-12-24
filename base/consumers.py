import asyncio
import json
import uuid
from datetime import timedelta
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.apps import apps
from django.utils import timezone
from django.contrib.auth import get_user_model

from . import presence
from . import push as pushes

ROOM_REACTIONS = ['👍', '❤️', '😂', '🔥', '🎯', '🤔']

class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        self.user = self.scope['user']
        if not self.user.is_authenticated:
            await self.close()
            return
        self.room_id = self.scope['url_route']['kwargs']['room_id']
        self.room_group_name = f'room_{self.room_id}'

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()
        
        await self.send_pinned_messages()
        await self.send_participants_update()
        self.space, self.link = f'room{self.room_id}', uuid.uuid4().hex[:12]
        await presence.join(self.space, self.user.id, self.link)
        self.staying = asyncio.ensure_future(presence.stay(self.space, self.user.id, self.link))
        await self.send_presence()

    async def disconnect(self, close_code):
        if not hasattr(self, 'room_group_name'):
            return
        if hasattr(self, 'staying'):
            self.staying.cancel()
            await presence.leave(self.space, self.user.id, self.link)
            await self.send_presence()
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        user = self.scope["user"]
        
        message_type = data.get('type', 'message')
        
        if message_type == 'message':
            message_text = str(data.get('message', '')).strip()[:4000]
            if not message_text:
                return
            parent_id = data.get('parent_id')
            message = await self.save_message(user, message_text, parent_id)

            parent_info = None
            if message.parent_message:
                parent_info = {
                    'id': message.parent_message.id,
                    'username': message.parent_message.user.username,
                    'body': message.parent_message.body[:50] + ('...' if len(message.parent_message.body) > 50 else '')
                }
            
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message': message.body,
                    'username': message.user.username,
                    'user_id': message.user.id,
                    'message_id': message.id,
                    'avatar': message.user.avatar_url,
                    'parent_id': message.parent_message.id if message.parent_message else None,
                    'parent_info': parent_info,
                    'reply_count': message.reply_count,
                    'is_pinned': message.is_pinned,
                }
            )
            
            await self.send_participants_update()
            await self.channel_layer.group_send('live', {'type': 'event', 'payload': {
                't': 'room', 'id': int(self.room_id), 'by': user.username}})
            
        elif message_type == 'pin_message':
            message_id = data['message_id']
            success = await self.pin_message(user, message_id)
            if success:
                await self.send_pinned_messages()
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'pin_status_update',
                        'message_id': message_id,
                        'is_pinned': True
                    }
                )
                
        elif message_type == 'unpin_message':
            message_id = data['message_id']
            success = await self.unpin_message(user, message_id)
            if success:
                await self.send_pinned_messages()
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'pin_status_update',
                        'message_id': message_id,
                        'is_pinned': False
                    }
                )
    
        elif message_type == 'typing':
            await self.to_room('typing', user_id=user.id, username=user.username,
                               is_typing=bool(data.get('is_typing')))

        elif message_type == 'react':
            reactions = await self.toggle_reaction(user, data.get('message_id'), data.get('reaction'))
            if reactions is not None:
                await self.to_room('reactions', message_id=data['message_id'], reactions=reactions)

        elif message_type == 'edit':
            body = await self.edit_message(user, data.get('message_id'), data.get('body'))
            if body:
                await self.to_room('edited', message_id=data['message_id'], body=body)

        elif message_type == 'delete':
            if await self.delete_message(user, data.get('message_id')):
                await self.to_room('deleted', message_id=data['message_id'])
                await self.send_pinned_messages()

        elif message_type in ('focus_start', 'focus_stop'):
            minutes = data.get('minutes') if message_type == 'focus_start' else 0
            state = await self.set_focus(user, minutes)
            if state is not False:
                await self.to_room('focus', focus=state)

    async def to_room(self, kind, **payload):
        await self.channel_layer.group_send(
            self.room_group_name, {'type': 'relay', 'payload': {'type': kind, **payload}})

    async def relay(self, event):
        await self.send(text_data=json.dumps(event['payload']))

    async def send_presence(self):
        await self.to_room('presence', online=list(await presence.people(self.space)))

    @database_sync_to_async
    def toggle_reaction(self, user, message_id, reaction):
        Message = apps.get_model('base', 'Message')
        message = Message.objects.filter(id=message_id, room_id=self.room_id).first()
        if not message or reaction not in ROOM_REACTIONS:
            return None
        reactions = message.reactions or {}
        people = reactions.get(reaction, [])
        if user.id in people:
            people.remove(user.id)
        else:
            people.append(user.id)
        if people:
            reactions[reaction] = people
        else:
            reactions.pop(reaction, None)
        Message.objects.filter(id=message.id).update(reactions=reactions)
        return reactions

    @database_sync_to_async
    def edit_message(self, user, message_id, body):
        Message = apps.get_model('base', 'Message')
        body = str(body or '').strip()[:4000]
        changed = body and Message.objects.filter(
            id=message_id, room_id=self.room_id, user=user).update(body=body)
        return body if changed else None

    @database_sync_to_async
    def delete_message(self, user, message_id):
        Message = apps.get_model('base', 'Message')
        deleted, _ = Message.objects.filter(
            id=message_id, room_id=self.room_id, user=user).delete()
        return bool(deleted)

    @database_sync_to_async
    def set_focus(self, user, minutes):
        Room = apps.get_model('base', 'Room')
        room = Room.objects.get(id=self.room_id)
        running = room.focus_ends and room.focus_ends > timezone.now()
        if minutes:
            try:
                minutes = int(minutes)
            except (TypeError, ValueError):
                return False
            if running or not 5 <= minutes <= 120:
                return False
            ends = timezone.now() + timedelta(minutes=minutes)
            Room.objects.filter(id=room.id).update(
                focus_ends=ends, focus_minutes=minutes, focus_by=user)
            return {'ends': ends.isoformat(), 'minutes': minutes,
                    'by': user.username, 'by_id': user.id}
        if user.id not in (room.focus_by_id, room.host_id):
            return False
        Room.objects.filter(id=room.id).update(focus_ends=None)
        return None

    async def pin_status_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'pin_status_update',
            'message_id': event['message_id'],
            'is_pinned': event['is_pinned']
        }))
    
    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'type': 'new_message',
            'message': event['message'],
            'username': event['username'],
            'user_id': event['user_id'],
            'message_id': event['message_id'],
            'avatar': event['avatar'],
            'parent_id': event['parent_id'],
            'parent_info': event['parent_info'],
            'reply_count': event['reply_count'],
            'is_pinned': event['is_pinned'],
            'current_user_id': self.scope["user"].id,
        }))

    async def send_participants_update(self):
        participants_data = await self.get_room_participants()
        
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'participants_update',
                'participants': participants_data['participants'],
                'count': participants_data['count']
            }
        )

    async def participants_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'participants_update',
            'participants': event['participants'],
            'count': event['count']
        }))

    async def send_pinned_messages(self):
        pinned_data = await self.get_pinned_messages()
        
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'pinned_messages_update',
                'pinned_messages': pinned_data['pinned_messages'],
                'count': pinned_data['count']
            }
        )

    async def pinned_messages_update(self, event):
        await self.send(text_data=json.dumps({
            'type': 'pinned_messages_update',
            'pinned_messages': event['pinned_messages'],
            'count': event['count']
        }))

    @database_sync_to_async
    def get_room_participants(self):
        Room = apps.get_model('base', 'Room')
        Message = apps.get_model('base', 'Message')
        User = get_user_model()
        
        room = Room.objects.get(id=self.room_id)
        
        message_users = Message.objects.filter(room=room).values_list('user', flat=True).distinct()
        
        user_ids = set(message_users)
        user_ids.add(room.host.id)
        
        users = User.objects.filter(id__in=user_ids)
        
        participants_list = []
        for user in users:
            participants_list.append({
                'id': user.id,
                'username': user.username,
                'avatar': user.avatar_url if hasattr(user, 'avatar_url') else '/static/images/avatar.svg',
            })
        
        return {
            'participants': participants_list,
            'count': len(participants_list)
        }

    @database_sync_to_async
    def get_pinned_messages(self):
        Room = apps.get_model('base', 'Room')
        Message = apps.get_model('base', 'Message')
        
        room = Room.objects.get(id=self.room_id)
        pinned_messages = Message.objects.filter(room=room, is_pinned=True).order_by('-pinned_at')[:3]
        
        messages_list = []
        for msg in pinned_messages:
            messages_list.append({
                'id': msg.id,
                'body': msg.body[:100] + '...' if len(msg.body) > 100 else msg.body,
                'username': msg.user.username,
                'user_id': msg.user.id,
                'created': msg.created.isoformat(),
                'pinned_by': msg.pinned_by.username if msg.pinned_by else None,
            })
        
        return {
            'pinned_messages': messages_list,
            'count': len(messages_list)
        }

    @database_sync_to_async
    def pin_message(self, user, message_id):
        Message = apps.get_model('base', 'Message')
        Room = apps.get_model('base', 'Room')
        
        try:
            message = Message.objects.get(id=message_id, room_id=self.room_id)
            room = Room.objects.get(id=self.room_id)
            
            if message.is_pinned:
                return False
            
            pinned_count = Message.objects.filter(room=room, is_pinned=True).count()
            if pinned_count >= 3:
                return False
            
            message.is_pinned = True
            message.pinned_at = timezone.now()
            message.pinned_by = user
            message.save()
            
            if hasattr(room, 'pinned_messages'):
                room.pinned_messages.add(message)
            
            return True
        except Exception as e:
            print(f"Error pinning message: {e}")
            return False

    @database_sync_to_async
    def unpin_message(self, user, message_id):
        Message = apps.get_model('base', 'Message')
        Room = apps.get_model('base', 'Room')
        
        try:
            message = Message.objects.get(id=message_id, room_id=self.room_id)
            room = Room.objects.get(id=self.room_id)
            
            message.is_pinned = False
            message.pinned_at = None
            message.pinned_by = None
            message.save()
            
            if hasattr(room, 'pinned_messages'):
                room.pinned_messages.remove(message)
            
            return True
        except Exception as e:
            print(f"Error unpinning message: {e}")
            return False

    @database_sync_to_async
    def save_message(self, user, message_text, parent_id=None):
        Room = apps.get_model('base', 'Room')
        Message = apps.get_model('base', 'Message')
        Notification = apps.get_model('base', 'Notification')

        room = Room.objects.get(id=self.room_id)
        
        parent_message = None
        if parent_id:
            try:
                parent_message = Message.objects.get(id=parent_id, room_id=self.room_id)
            except Message.DoesNotExist:
                parent_message = None

        message = Message.objects.create(
            user=user,
            room=room,
            body=message_text,
            parent_message=parent_message
        )

        if parent_message:
            parent_message.reply_count = parent_message.replies.count()
            parent_message.save()

        if hasattr(room, 'participants'):
            room.participants.add(user)

        if room.host != user:
            Notification.objects.create(
                user=room.host,
                sender=user,
                room=room,
                message=message,
                type='comment'
            )
        reached = {user.id}
        if parent_message and parent_message.user_id != user.id:
            reached.add(parent_message.user_id)
            pushes.notify([parent_message.user_id], 'rooms', f'{user.username} replied to you', message_text, f'/room/{room.id}/',
                          topic=f'room-{room.id}', hidden=f'New reply in {room.name}', wait=False)
        if room.host_id not in reached:
            pushes.notify([room.host_id], 'rooms', f'{user.username} in {room.name}', message_text, f'/room/{room.id}/',
                          topic=f'room-{room.id}', hidden='New comment', wait=False)

        return message
