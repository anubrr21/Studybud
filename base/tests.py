import json
import os
import random
from datetime import datetime, timedelta
import uuid
from unittest import mock

import requests
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
import tempfile

from base import guide, helper, messaging, mind, nudges, play, push, study, world
from base.models import (Boss, Buddy, Capsule, CardReview, Chat, ChatMessage, ChatParticipant, Device, Duel, EchoNight, ExamPlan, FlashDeck, Flashcard, HelperNote,
                         Heist, HeistCrew, Message, Nudge, RadioShow, Room, Sky, SkyStar, StudyPlan, StudySession, Take, Topic, Trip, User,
                         VanishingNote, WarPoint)


def make_user(name):
    return User.objects.create_user(
        username=name, email=f'{name}@example.com', password='test-pass-123', email_verified=True)


class Base(TestCase):
    def setUp(self):
        self.me, self.friend = make_user('asha'), make_user('ravi')
        self.room = Room.objects.create(
            host=self.me, topic=Topic.objects.create(name='Physics'), name='Optics')
        self.client.force_login(self.me)


class PageTests(Base):
    def test_every_page_opens(self):
        deck = FlashDeck.objects.create(user=self.me, title='Lenses')
        card = Flashcard.objects.create(deck=deck, front='n', back='index')
        chat = Chat.objects.create()
        chat.participants.add(self.me, self.friend)
        now = timezone.now()
        plan = StudyPlan.objects.create(user=self.me, title='Read', subject='Physics', start_date=now,
                                        end_date=now + timedelta(hours=1), estimated_hours=1)
        Message.objects.create(room=self.room, user=self.friend, body='<script>alert(1)</script>')
        pages = [reverse(n) for n in (
            'home', 'all-rooms', 'topics', 'activity', 'create-room', 'update-user', 'focus', 'insights',
            'decks', 'study-planner', 'create-study-plan', 'notifications', 'chats')]
        pages += [reverse('room', args=[self.room.id]), reverse('user-profile', args=[self.friend.id]),
                  reverse('update-room', args=[self.room.id]), reverse('delete-room', args=[self.room.id]),
                  reverse('chat-detail', args=[chat.id]), reverse('deck', args=[deck.id]),
                  reverse('deck-review', args=[deck.id]), f"{reverse('focus')}?plan={plan.id}",
                  f"{reverse('create-study-plan')}?edit={plan.id}"]
        for url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, '<script>alert(1)')
        self.assertTrue(card.pk)

    def test_public_pages_open_signed_out(self):
        self.client.logout()
        for name in ('home', 'login', 'register', 'password_reset', 'password_reset_done', 'all-rooms'):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class StudyTests(Base):
    def test_focus_session_earns_a_point_a_minute(self):
        data = self.client.post(reverse('log-focus'), {'minutes': 25, 'subject': 'Physics'}).json()
        self.assertEqual(data['xp'], 25)
        self.assertEqual(StudySession.objects.get(user=self.me).duration, 25)
        self.assertEqual(study.streak(study.collect(self.me)['by_day']), 1)

    def test_plan_is_created_edited_and_repeated(self):
        day = timezone.localdate() + timedelta(days=1)
        form = {'title': 'Waves', 'subject': 'Physics', 'start_date': day, 'start_time': '18:00',
                'end_date': day, 'end_time': '19:30', 'recurrence': 'weekly', 'reminder': 0}
        self.client.post(reverse('create-study-plan'), form)
        self.assertEqual(StudyPlan.objects.count(), 4)
        plan = StudyPlan.objects.order_by('start_date').first()
        self.assertEqual((plan.duration_minutes, plan.reminder), (90, 0))
        self.client.post(reverse('create-study-plan'), {**form, 'plan_id': plan.id, 'title': 'Sound'})
        plan.refresh_from_db()
        self.assertEqual((plan.title, StudyPlan.objects.count()), ('Sound', 4))
        self.assertContains(self.client.get(f"{reverse('study-planner')}?date={day}"), 'Sound')

    def test_other_people_cannot_touch_my_plan(self):
        now = timezone.now()
        plan = StudyPlan.objects.create(user=self.friend, title='Private', subject='X', start_date=now,
                                        end_date=now + timedelta(hours=1), estimated_hours=1)
        self.assertEqual(self.client.post(reverse('delete-study-plan', args=[plan.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse('mark-plan-complete', args=[plan.id])).status_code, 404)

    def test_grading_moves_a_card_into_the_future(self):
        deck = FlashDeck.objects.create(user=self.me, title='Lenses')
        card = Flashcard.objects.create(deck=deck, front='a', back='b')
        self.assertEqual(self.client.post(reverse('grade-card', args=[card.id]), {'grade': 2}).status_code, 200)
        card.refresh_from_db()
        self.assertGreater(card.due, timezone.localdate() if not hasattr(card.due, 'hour') else timezone.now())

    def test_private_decks_stay_private(self):
        deck = FlashDeck.objects.create(user=self.friend, title='Mine')
        self.assertEqual(self.client.get(reverse('deck', args=[deck.id])).status_code, 404)


class ChatFileTests(Base):
    def test_files_open_only_for_the_two_people_in_the_chat(self):
        chat = messaging.direct_chat(self.me, self.friend)
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            message = ChatMessage.objects.create(
                chat=chat, sender=self.friend, content='x', message_type='file',
                file=SimpleUploadedFile('a.svg', b'<svg/>'), file_name='a.svg', file_type='image/svg+xml')
            url = reverse('chat-file', args=[message.id])
            response = self.client.get(url)
            self.assertIn('attachment', response['Content-Disposition'])
            response.close()
            self.client.force_login(make_user('mallory'))
            self.assertEqual(self.client.get(url).status_code, 404)


@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
class RoomSocketTests(TransactionTestCase):
    def test_message_reaction_and_shared_timer(self):
        host, guest = make_user('asha'), make_user('ravi')
        room = Room.objects.create(host=host, topic=Topic.objects.create(name='Physics'), name='Optics')

        async def talk():
            from base.consumers import ChatConsumer
            people = []
            for user in (host, guest):
                ws = WebsocketCommunicator(ChatConsumer.as_asgi(), f'/ws/room/{room.id}/')
                ws.scope.update(user=user, url_route={'kwargs': {'room_id': str(room.id)}})
                self.assertTrue((await ws.connect())[0])
                people.append(ws)
            one, two = people

            async def wait_for(ws, kind):
                while True:
                    data = json.loads(await ws.receive_from(timeout=5))
                    if data['type'] == kind:
                        return data

            await one.send_json_to({'type': 'message', 'message': 'hello'})
            sent = await wait_for(two, 'new_message')
            self.assertEqual(sent['message'], 'hello')
            await two.send_json_to({'type': 'react', 'message_id': sent['message_id'], 'reaction': '🔥'})
            self.assertEqual((await wait_for(one, 'reactions'))['reactions'], {'🔥': [guest.id]})
            await two.send_json_to({'type': 'edit', 'message_id': sent['message_id'], 'body': 'changed'})
            await two.send_json_to({'type': 'focus_start', 'minutes': 25})
            self.assertEqual((await wait_for(one, 'focus'))['focus']['minutes'], 25)
            for ws in people:
                await ws.disconnect()

        async_to_sync(talk)()
        self.assertEqual(Message.objects.get().body, 'hello')


class MessagingTests(Base):
    def setUp(self):
        super().setUp()
        self.third = make_user('kabir')
        self.chat = messaging.direct_chat(self.me, self.friend)

    def group(self):
        return messaging.create_group(self.me, 'Midsem crew', [self.friend.id])

    def test_starting_a_chat_twice_opens_the_same_one(self):
        self.assertEqual(messaging.direct_chat(self.friend, self.me).id, self.chat.id)
        self.group()
        self.assertEqual(messaging.direct_chat(self.friend, self.me).id, self.chat.id)

    def test_unread_ticks_and_mark_unread(self):
        for text in ('one', 'two'):
            messaging.send(self.friend, self.chat.id, text)
        self.assertEqual(messaging.unread_counts(self.me), {self.chat.id: 2})
        self.assertEqual(self.client.get(reverse('unread-chats-count')).json()['unread_chats_count'], 1)
        messaging.receipt(self.me, self.chat.id, read=True)
        self.assertEqual(messaging.unread_counts(self.me), {})
        messaging.settings(self.me, self.chat.id, {'unread': '1'})
        self.assertEqual(messaging.unread_counts(self.me), {self.chat.id: 1})

    def test_outsiders_are_refused(self):
        m = messaging.send(self.me, self.chat.id, 'private')
        for act in (lambda: messaging.send(self.third, self.chat.id, 'hi'),
                    lambda: messaging.history(self.third, self.chat.id),
                    lambda: messaging.react(self.third, m.id, '🔥'),
                    lambda: messaging.forward(self.third, m.id, []),
                    lambda: messaging.edit(self.friend, m.id, 'changed'),
                    lambda: messaging.delete(self.friend, m.id, everyone=True)):
            self.assertRaises(messaging.Refused, act)
        self.assertEqual(messaging.search(self.third, 'private'), [])

    def test_delete_for_me_and_for_everyone(self):
        m = messaging.send(self.friend, self.chat.id, 'oops')
        messaging.delete(self.me, m.id)
        self.assertEqual(messaging.history(self.me, self.chat.id)['messages'], [])
        self.assertEqual(len(messaging.history(self.friend, self.chat.id)['messages']), 1)
        messaging.delete(self.friend, m.id, everyone=True)
        left = messaging.history(self.friend, self.chat.id)['messages'][0]
        self.assertTrue(left['gone'])
        self.assertEqual(ChatMessage.objects.get(id=m.id).content, '')

    def test_new_members_see_only_later_messages(self):
        group = self.group()
        old = messaging.send(self.me, group.id, 'before')
        messaging.group_action(self.me, group.id, 'add', people=[self.third.id])
        messaging.send(self.me, group.id, 'after')
        texts = [m['body'] for m in messaging.history(self.third, group.id)['messages']]
        self.assertIn('after', texts)
        self.assertNotIn('before', texts)
        self.assertRaises(messaging.Refused, messaging.react, self.third, old.id, '🔥')

    def test_group_rules(self):
        group = self.group()
        for action in ('edit', 'add', 'link', 'remove', 'admin'):
            self.assertRaises(messaging.Refused, messaging.group_action, self.friend, group.id, action,
                              person=self.me.id, name='x')
        token = group.invite
        messaging.join(self.third, token)
        self.assertEqual(group.participants.count(), 3)
        messaging.group_action(self.me, group.id, 'link')
        self.assertRaises(messaging.Refused, messaging.join, make_user('late'), token)
        messaging.group_action(self.me, group.id, 'leave')
        self.assertEqual(group.admins.count(), 1)
        self.assertRaises(messaging.Refused, messaging.send, self.me, group.id, 'still here?')

    def test_poll_votes(self):
        poll = messaging.send_poll(self.me, self.chat.id, 'When?', ['8 pm', '9 pm'])
        messaging.vote(self.friend, poll.id, 0)
        messaging.vote(self.friend, poll.id, 1)
        poll.refresh_from_db()
        self.assertEqual(poll.data['votes'], {str(self.friend.id): [1]})
        self.assertRaises(messaging.Refused, messaging.vote, self.friend, poll.id, 9)
        self.assertRaises(messaging.Refused, messaging.send_poll, self.me, self.chat.id, 'When?', ['same', 'same'])

    def test_voice_upload(self):
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            r = self.client.post(reverse('upload-chat-file', args=[self.chat.id]), {
                'file': SimpleUploadedFile('v.webm', b'x', content_type='audio/webm;codecs=opus'),
                'voice': '1', 'seconds': '4', 'peaks': '10,90,40'})
            m = ChatMessage.objects.get(id=r.json()['id'])
            self.assertEqual((m.message_type, m.data), ('voice', {'seconds': 4, 'peaks': [10, 90, 40]}))
            response = self.client.get(reverse('chat-file', args=[m.id]))
            self.assertEqual(response['Content-Type'], 'audio/webm')
            response.close()

    def test_large_files_go_straight_to_storage_once(self):
        from unittest.mock import patch
        from base.storage import BlobStorage
        store = BlobStorage()
        start, done = (reverse(n, args=[self.chat.id]) for n in ('start-chat-upload', 'upload-chat-file'))
        with patch('base.chat_views.default_storage', store), \
                patch.object(BlobStorage, 'upload_link', return_value={'url': 'u', 'headers': {}}) as link, \
                patch.object(BlobStorage, 'size', return_value=30_000_000):
            r = self.client.post(start, {'name': 'My clip \u2728.MOV', 'size': 30_000_000, 'type': 'video/quicktime'}).json()
            self.assertRegex(link.call_args.args[0], r'^chat_files/[0-9a-f]{32}-my-clip\.mov$')
            ids = {self.client.post(done, {'ticket': r['ticket'], 'caption': 'hi'}).json()['id'] for _ in range(2)}
            self.assertEqual(len(ids), 1)
            m = ChatMessage.objects.get(id=ids.pop())
            self.assertEqual((m.file_name, m.file_size, m.file_type), ('My clip \u2728.MOV', 30_000_000, 'video/quicktime'))
            self.assertEqual(self.client.post(start, {'name': 'a', 'size': 10 ** 9}).status_code, 400)
            self.client.force_login(make_user('mallory'))
            self.assertEqual(self.client.post(done, {'ticket': r['ticket']}).status_code, 400)
            self.assertEqual(self.client.post(start, {'name': 'a', 'size': 5}).status_code, 400)

    def test_pages_and_json(self):
        group = self.group()
        messaging.send(self.friend, group.id, '</script><script>alert(1)</script>')
        page = self.client.get(reverse('chat-detail', args=[group.id]))
        self.assertNotContains(page, '<script>alert(1)')
        for name in ('chat-row', 'chat-history', 'chat-extras'):
            self.assertEqual(self.client.get(reverse(name, args=[group.id])).status_code, 200, name)
        self.client.force_login(self.third)
        self.assertRedirects(self.client.get(reverse('chat-detail', args=[group.id])), reverse('chats'))
        self.assertEqual(self.client.get(reverse('chat-history', args=[group.id])).status_code, 400)
        self.assertContains(self.client.get(reverse('join-group', args=[group.invite])), 'Midsem crew')
        self.assertContains(self.client.get(reverse('join-group', args=['nope'])), 'no longer works')


class ArrivalAndInsightTests(Base):
    def test_login_moves_to_a_new_place_once(self):
        self.client.logout()
        self.client.post(reverse('login'), {'email': self.me.email, 'password': 'test-pass-123'})
        self.assertContains(self.client.get(reverse('home')), 'data-arriving')
        self.assertNotContains(self.client.get(reverse('home')), 'data-arriving')

    def test_goal_and_hours(self):
        start = timezone.localtime().replace(hour=9, minute=30) - timedelta(days=1)
        StudySession.objects.create(user=self.me, subject='Physics', start_time=start, duration=60)
        rhythm = study.rhythm(self.me, study.collect(self.me))
        self.assertEqual([h['minutes'] for h in rhythm['hours']][9:11], [30, 30])
        self.assertEqual(rhythm['best_part'], 'Morning')
        self.assertEqual(self.client.post(reverse('set-goal'), {'hours': '0'}).status_code, 400)
        self.client.post(reverse('set-goal'), {'hours': '7.5'})
        self.me.refresh_from_db()
        self.assertEqual(self.me.weekly_goal, 450)


@override_settings(CHANNEL_LAYERS={'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}})
class LiveSocketTests(TransactionTestCase):
    def test_message_ticks_typing_and_presence(self):
        a, b = make_user('asha'), make_user('ravi')
        chat = messaging.direct_chat(a, b)

        async def talk():
            from base.live import LiveConsumer

            async def enter(user):
                ws = WebsocketCommunicator(LiveConsumer.as_asgi(), '/ws/live/')
                ws.scope.update(user=user)
                self.assertTrue((await ws.connect())[0])
                return ws

            async def wait_for(ws, kind, **match):
                while True:
                    data = json.loads(await ws.receive_from(timeout=5))
                    if data['t'] == kind and all(data[k] == v for k, v in match.items()):
                        return data

            one, two = await enter(a), await enter(b)
            self.assertTrue((await wait_for(one, 'presence', user=b.id))['on'])
            await one.send_json_to({'t': 'send', 'chat': chat.id, 'body': 'hello', 'key': 'k1'})
            self.assertEqual((await wait_for(one, 'msg'))['key'], 'k1')
            got = (await wait_for(two, 'msg'))['m']
            self.assertEqual(got['body'], 'hello')
            await two.send_json_to({'t': 'read', 'chat': chat.id})
            self.assertEqual((await wait_for(one, 'tick', user=b.id, read=got['id']))['read'], got['id'])
            await two.send_json_to({'t': 'typing', 'chat': chat.id, 'on': True})
            self.assertTrue((await wait_for(one, 'typing'))['on'])
            await two.send_json_to({'t': 'edit', 'id': got['id'], 'body': 'changed'})
            await wait_for(two, 'refused')
            await two.disconnect()
            self.assertFalse((await wait_for(one, 'presence', on=False))['on'])
            await one.disconnect()

        async_to_sync(talk)()
        self.assertEqual(ChatMessage.objects.get().content, 'hello')


class ProfilePictureTests(TestCase):
    def save(self, mode, kind, **fields):
        import io
        from PIL import Image
        self.user = User.objects.create_user(email=f'{mode}{kind}@example.test', username='pic', password='pass-word-9')
        self.client.force_login(self.user)
        picture = io.BytesIO()
        Image.new(mode, (900, 500)).save(picture, kind)
        self.response = self.client.post('/update-user/', {
            'username': 'pic', 'email': self.user.email, 'bio': '', **fields,
            'avatar_upload': SimpleUploadedFile(f'me.{kind.lower()}', picture.getvalue(), f'image/{kind.lower()}')})
        self.user.refresh_from_db()

    def test_every_common_picture_replaces_the_old_one(self):
        for mode, kind in (('RGBA', 'PNG'), ('P', 'PNG'), ('LA', 'PNG'), ('RGBA', 'WEBP'), ('RGB', 'JPEG'), ('P', 'GIF')):
            with self.subTest(mode=mode, kind=kind):
                self.save(mode, kind)
                self.assertEqual(self.response.status_code, 302)
                self.assertTrue(self.user.avatar_url.startswith('data:image/jpeg'))

    def test_a_broken_picture_is_reported(self):
        user = User.objects.create_user(email='x@example.test', username='x', password='pass-word-9')
        self.client.force_login(user)
        r = self.client.post('/update-user/', {'username': 'x', 'email': user.email, 'bio': 'hi',
                                               'avatar_upload': SimpleUploadedFile('me.png', b'not a picture', 'image/png')})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context['form'].errors['avatar_upload'])


class EmailTests(TestCase):
    def test_emails_carry_the_code_and_link_and_escape_names(self):
        from unittest.mock import patch
        from base import emails
        user = User.objects.create_user(email='m@example.test', username='<b>mo</b>', password='pass-word-9')
        with patch.dict('os.environ', BREVO_API_KEY='test'), patch('base.emails.requests.post') as post:
            post.return_value.status_code = 201
            self.assertTrue(emails.send_verification_email(user, '402917')['success'])
            sent = post.call_args.kwargs['json']
            self.assertIn('402917', sent['subject'])
            self.assertIn('402917', sent['htmlContent'])
            self.assertIn('402917', sent['textContent'])
            self.assertNotIn('<b>mo</b>', sent['htmlContent'])
            emails.send_password_reset_email(user, 'https://x.test/reset/abc/')
            sent = post.call_args.kwargs['json']
            self.assertIn('href="https://x.test/reset/abc/"', sent['htmlContent'])

    def test_a_pasted_code_with_spaces_works(self):
        user = User.objects.create_user(email='n@example.test', username='n', password='pass-word-9')
        user.email_verification_token = '402917'
        user.save()
        self.client.post(reverse('verify-email', args=[user.id]), {'verification_code': '40 29 17'})
        user.refresh_from_db()
        self.assertTrue(user.email_verified)


class AppTests(Base):
    def test_the_app_can_be_installed_and_opens_without_a_login(self):
        self.client.logout()
        manifest = self.client.get('/manifest.webmanifest')
        self.assertEqual(manifest['Content-Type'], 'application/manifest+json')
        data = manifest.json()
        for icon in data['icons']:
            self.assertTrue(finders.find(icon['src'].removeprefix('/static/')), icon['src'])
        self.client.force_login(self.me)
        for url in [data['start_url'], *(s['url'] for s in data['shortcuts']), '/offline/', '/app/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        worker = self.client.get('/sw.js')
        self.assertIn('javascript', worker['Content-Type'])
        self.assertIn('no-cache', worker['Cache-Control'])
        self.assertEqual(self.client.get('/push/OneSignalSDKWorker.js').status_code, 200)

    def test_sharing_without_the_worker_still_lands_in_chats(self):
        strict = self.client_class(enforce_csrf_checks=True)
        self.assertRedirects(strict.post('/share/', {'text': 'hi'}), '/chats/', fetch_redirect_response=False)


class PushTests(Base):
    def setUp(self):
        super().setUp()
        self.pal = make_user('pushpal')
        User.objects.filter(id__in=[self.me.id, self.pal.id]).update(push_on=True)
        self.pal.refresh_from_db()
        self.client.force_login(self.me)
        self.at = timezone.make_aware(datetime(2026, 12, 23, 6, 0))
        for patch in (mock.patch.dict(os.environ, {'ONESIGNAL_REST_API_KEY': 'test'}),
                      mock.patch('base.push.requests.delete', return_value=mock.Mock(ok=True, status_code=200))):
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch('base.push.requests.post')
        self.post = patch.start()
        self.addCleanup(patch.stop)
        self.post.return_value.ok = True
        self.post.return_value.json.return_value = {'id': 'abc'}

    def sent(self):
        return [c.kwargs['json'] for c in self.post.call_args_list]

    def keys(self, now=None):
        user = User.objects.get(id=self.pal.id)
        return {w['key'].split(':')[0]: w for w in nudges.wanted(user, now or self.at)}

    def studied(self, *days_ago, minutes=30):
        for n in days_ago:
            start = self.at + timedelta(hours=6) - timedelta(days=n)
            StudySession.objects.create(user=self.pal, subject='Optics', start_time=start,
                                        end_time=start + timedelta(minutes=minutes), duration=minutes)

    def test_a_follow_reaches_only_that_person_once(self):
        for _ in range(3):
            self.client.post(reverse('toggle-follow', args=[self.pal.id]))
        self.assertEqual(len(self.sent()), 1)
        self.assertEqual(self.sent()[0]['include_aliases'], {'external_id': [push.push_id(self.pal.id)]})

    def test_chat_messages_respect_mute_choices_and_focus(self):
        chat = Chat.objects.create()
        chat.participants.add(self.me, self.pal)
        messaging.send(self.me, chat.id, 'See you at 8')
        self.assertEqual(self.sent()[-1]['contents'], {'en': 'See you at 8'})
        User.objects.filter(id=self.pal.id).update(push_prefs={'preview': False})
        messaging.send(self.me, chat.id, 'Secret')
        self.assertEqual(self.sent()[-1]['contents'], {'en': 'New message'})
        count = len(self.sent())
        User.objects.filter(id=self.pal.id).update(push_prefs={'chats': False})
        messaging.send(self.me, chat.id, 'Off')
        User.objects.filter(id=self.pal.id).update(push_prefs={})
        with mock.patch('base.push.presence.focusing', mock.AsyncMock(return_value={self.pal.id: 1})):
            messaging.send(self.me, chat.id, 'Still arrives')
            count += 1
            self.assertEqual(len(self.sent()), count)
            User.objects.filter(id=self.pal.id).update(push_prefs={'quiet': True})
            messaging.send(self.me, chat.id, 'Busy')
        ChatParticipant.objects.update_or_create(chat=chat, user=self.pal, defaults={'muted': True})
        messaging.send(self.me, chat.id, 'Muted')
        self.assertEqual(len(self.sent()), count)

    def test_an_open_laptop_does_not_silence_the_phone(self):
        chat = Chat.objects.create()
        chat.participants.add(self.me, self.pal)
        with mock.patch('base.presence.people', mock.AsyncMock(return_value={self.pal.id})):
            messaging.send(self.me, chat.id, 'Are you there?')
        self.assertEqual(len(self.sent()), 1)

    def test_a_working_test_message_switches_the_rest_on(self):
        User.objects.filter(id=self.me.id).update(push_on=False)
        self.assertEqual(self.client.post('/api/push/test/').status_code, 200)
        self.assertTrue(User.objects.get(id=self.me.id).push_on)

    def test_messages_go_straight_to_known_devices(self):
        phone, laptop = str(uuid.uuid4()), str(uuid.uuid4())
        chat = Chat.objects.create()
        chat.participants.add(self.me, self.pal)
        theirs = self.client_class()
        theirs.force_login(self.pal)
        for device in (phone, laptop):
            self.assertFalse(theirs.post('/api/push/on/', {'device': device}).json()['renew'])
        messaging.send(self.me, chat.id, 'Hi')
        self.assertEqual(set(self.sent()[-1]['include_subscription_ids']), {phone, laptop})
        self.assertNotIn('include_aliases', self.sent()[-1])
        self.post.return_value.json.return_value = {'id': 'abc', 'errors': {'invalid_player_ids': [phone]}}
        messaging.send(self.me, chat.id, 'Hi again')
        self.assertTrue(theirs.post('/api/push/on/', {'device': phone}).json()['renew'])
        self.post.return_value.json.return_value = {'id': 'abc'}
        messaging.send(self.me, chat.id, 'Third')
        self.assertEqual(self.sent()[-1]['include_subscription_ids'], [laptop])
        theirs.get('/logout/')
        self.assertFalse(Device.objects.filter(push_id=laptop).exists())
        self.assertEqual(theirs.post('/api/push/on/', {'device': 'nope'}).status_code, 302)
        self.assertEqual(self.client.post('/api/push/on/', {'device': 'nope'}).status_code, 400)

    def test_a_phone_belongs_to_whoever_is_logged_in(self):
        phone = str(uuid.uuid4())
        theirs = self.client_class()
        theirs.force_login(self.pal)
        theirs.post('/api/push/on/', {'device': phone})
        self.client.post('/api/push/on/', {'device': phone})
        self.assertEqual(Device.objects.get(push_id=phone).user, self.me)

    def test_a_broken_sender_never_breaks_a_message(self):
        chat = Chat.objects.create()
        chat.participants.add(self.me, self.pal)
        self.post.side_effect = requests.ConnectionError
        self.assertEqual(messaging.send(self.me, chat.id, 'Still here').content, 'Still here')

    def test_streak_and_comeback_messages(self):
        self.studied(1, 2, 3)
        self.assertIn('3', self.keys()['streak']['title'] + self.keys()['streak']['body'])
        self.studied(0)
        self.assertNotIn('streak', self.keys())
        self.assertIn('back', self.keys(self.at + timedelta(days=3)))
        self.assertNotIn('back', self.keys(self.at + timedelta(days=5)))

    def test_weekly_messages(self):
        self.studied(0, 1, minutes=100)
        sunday = self.keys(self.at + timedelta(days=4))
        self.assertEqual(timezone.localtime(sunday['week']['at']).hour, 19)
        self.assertIn('goal', self.keys(self.at + timedelta(days=2)))

    def test_cards_wait_for_three_and_stop_after_a_review(self):
        deck = FlashDeck.objects.create(user=self.pal, title='Bio')
        cards = [Flashcard.objects.create(deck=deck, front='a', back='b', due=self.at) for _ in range(3)]
        self.assertIn('cards', self.keys())
        cards[0].delete()
        self.assertNotIn('cards', self.keys())

    def test_plans_are_scheduled_moved_and_cancelled(self):
        start = timezone.now() + timedelta(hours=5)
        plan = StudyPlan.objects.create(user=self.pal, title='Waves', subject='Physics', start_date=start,
                                        end_date=start + timedelta(hours=1), reminder=60)
        row = lambda: Nudge.objects.filter(user=self.pal, key__startswith='plan:')
        nudges.refresh(self.pal.id)
        nudges.refresh(self.pal.id)
        self.assertEqual(row().count(), 1)
        self.assertEqual(sum(p['web_push_topic'] == 'plan' for p in self.sent()), 1)
        plan.start_date += timedelta(hours=1)
        plan.save()
        nudges.refresh(self.pal.id)
        self.assertEqual(row().count(), 1)
        self.assertEqual(push.requests.delete.call_count, 1)
        plan.delete()
        nudges.refresh(self.pal.id)
        self.assertEqual(row().count(), 0)

    def test_every_message_can_be_filled_in(self):
        words = dict(title='T', when='5 minutes', subject='S', n=3, next=4, name='N', minutes='2 minutes', left='1 hour',
                     percent=80, total='2 hours', more='1 hour', before='1 hour', top='S', days='2 days')
        for options in (nudges.PLAN, nudges.STREAK, nudges.CARDS, nudges.GOAL, nudges.WEEK_UP, nudges.WEEK, nudges.DONE,
                        list(nudges.BACK.values()), list(nudges.FIRST.values())):
            for i in range(len(options)):
                self.assertNotIn('{', ''.join(nudges.pick(options, i, **words)))

    def test_the_daily_run_happens_once_and_can_be_locked(self):
        self.assertEqual(self.client.get('/api/nudges/').json()['people'], 2)
        self.assertEqual(self.client.get('/api/nudges/').json()['people'], 0)
        with mock.patch.dict(os.environ, {'CRON_SECRET': 'x' * 20}):
            self.assertEqual(self.client.get('/api/nudges/').status_code, 401)

    def test_choices_and_private_ids(self):
        page = self.client.get('/notifications/settings/')
        self.assertContains(page, push.push_id(self.me.id))
        self.client.post('/api/push/choose/', {'kind': 'habits', 'on': '0'})
        self.assertEqual(User.objects.get(id=self.me.id).push_prefs, {'habits': False})
        self.assertEqual(self.client.post('/api/push/choose/', {'kind': 'nope'}).status_code, 400)
        self.client.logout()
        self.assertNotContains(self.client.get('/login/'), push.push_id(self.me.id))

class WorldTests(Base):
    def setUp(self):
        super().setUp()
        self.pal = make_user('worldpal')
        self.stranger = make_user('stranger')
        self.group = Chat.objects.create(is_group=True, name='Physics gang')
        for u in (self.me, self.pal):
            self.group.participants.add(u)
            ChatParticipant.objects.get_or_create(chat=self.group, user=u)
        self.client.force_login(self.me)
        self.today = timezone.localdate()

    def boss(self, **over):
        fields = dict(creator=self.me, chat=self.group, name='Beast', subject='Physics', exam_on=self.today + timedelta(days=5),
                      hp=100, hp_max=100, settled_on=self.today)
        return Boss.objects.create(**{**fields, **over})

    def as_user(self, user):
        c = self.client_class()
        c.force_login(user)
        return c

    def test_every_page_opens_for_a_new_person(self):
        self.client.force_login(self.stranger)
        for url in ('/buddy/', '/bosses/', '/duels/', '/campus/', '/api/campus/', '/ghost/', '/wrapped/', '/wrapped/?span=month', '/wrapped/?span=term',
                    '/wrapped/?span=nope', '/focus/', '/', '/api/buddies/?ids=1,x,99999'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.logout()
        for url in ('/buddy/', '/bosses/', '/duels/', '/campus/', '/ghost/', '/wrapped/', '/api/campus/', '/api/buddies/'):
            self.assertEqual(self.client.get(url).status_code, 302, url)

    def test_locked_outfits_stay_locked(self):
        self.assertEqual(self.client.post('/api/buddy/', {'hat': 'crown'}).status_code, 400)
        self.assertEqual(self.client.post('/api/buddy/', {'hat': 'nonsense'}).status_code, 400)
        self.boss(state='won', ended=timezone.now()).hits.create(user=self.me, kind='focus', amount=5, day=self.today)
        self.assertEqual(self.client.post('/api/buddy/', {'hat': 'crown', 'name': 'Bo'}).json()['buddy']['h'], 'crown')
        self.client.post('/api/buddy/', {'colour': 'red;}'})
        self.assertIn(world.buddies([self.me.id])[self.me.id]['c'], world.COLOURS)

    def test_starting_a_battle_tells_the_group(self):
        exam = self.today + timedelta(days=10)
        r = self.client.post('/bosses/new/', {'subject': 'Physics', 'exam': exam.isoformat(), 'pace': '30', 'look': '2', 'chat': self.group.id})
        boss = Boss.objects.get()
        self.assertRedirects(r, f'/boss/{boss.id}/')
        self.assertEqual((boss.hp, boss.look, boss.name), (420, 2, 'The Physics Beast'))
        self.assertIn(f'/boss/{boss.id}/', self.group.messages.get().content)
        self.client.post('/bosses/new/', {'subject': 'Physics', 'exam': self.today.isoformat(), 'pace': '30'})
        self.assertEqual(Boss.objects.count(), 1)

    def test_studying_hits_and_the_right_subject_counts_double(self):
        boss = self.boss()
        d = self.client.post('/api/focus/log/', {'minutes': 10, 'subject': 'physics'}).json()
        self.assertEqual((d['hits'][0]['hurt'], d['hits'][0]['weak']), (20, True))
        self.as_user(self.pal).post('/api/focus/log/', {'minutes': 10, 'subject': 'Biology'})
        self.as_user(self.stranger).post('/api/focus/log/', {'minutes': 90, 'subject': 'Physics'})
        boss.refresh_from_db()
        self.assertEqual(boss.hp, 70)

    def test_the_last_hit_wins_and_never_goes_below_zero(self):
        boss = self.boss(hp=8)
        d = self.client.post('/api/focus/log/', {'minutes': 25, 'subject': 'Maths'}).json()
        boss.refresh_from_db()
        self.assertEqual((boss.hp, boss.state, d['hits'][0]['hurt']), (0, 'won', 8))
        self.assertEqual(world.strike(self.me, 25, 'focus', 'Maths'), [])

    def test_cards_hit_once_each_and_stop_at_the_daily_limit(self):
        boss = self.boss(hp=1000, hp_max=1000)
        deck = FlashDeck.objects.create(user=self.me, title='Bio', subject='Biology')
        card = Flashcard.objects.create(deck=deck, front='a', back='b')
        self.assertEqual(self.client.post(f'/flashcard/{card.id}/grade/', {'grade': 0}).json()['hits'], [])
        self.assertEqual(self.client.post(f'/flashcard/{card.id}/grade/', {'grade': 2}).json()['hits'][0]['hurt'], 1)
        for _ in range(105):
            world.strike(self.me, 1, 'card')
        boss.refresh_from_db()
        self.assertEqual((boss.hp, boss.hits.count()), (900, 1))

    def test_quiet_days_heal_and_a_missed_exam_ends_it(self):
        boss = self.boss(hp=50, settled_on=self.today - timedelta(days=3))
        Boss.objects.filter(id=boss.id).update(created=timezone.now() - timedelta(days=6))
        boss.hits.create(user=self.me, kind='focus', amount=5, day=self.today - timedelta(days=2))
        world.settled(self.me)
        world.settled(self.me)
        boss.refresh_from_db()
        self.assertEqual(boss.hp, 62)
        Boss.objects.filter(id=boss.id).update(exam_on=self.today - timedelta(days=1), settled_on=self.today - timedelta(days=1))
        world.settled(self.me)
        boss.refresh_from_db()
        self.assertEqual(boss.state, 'lost')

    def test_only_the_group_sees_a_battle_and_only_its_maker_ends_it(self):
        boss = self.boss()
        for url in (f'/boss/{boss.id}/', f'/boss/{boss.id}/state/'):
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.as_user(self.pal).get(url).status_code, 200)
            self.assertEqual(self.as_user(self.stranger).get(url).status_code, 404)
        self.assertEqual(self.as_user(self.pal).post(f'/boss/{boss.id}/end/').status_code, 404)
        self.client.post(f'/boss/{boss.id}/end/')
        self.assertFalse(Boss.objects.exists())

    def duel(self):
        self.me.following.add(self.pal)
        deck = FlashDeck.objects.create(user=self.me, title='Capitals', subject='Geography')
        for n in range(6):
            Flashcard.objects.create(deck=deck, front=f'Q{n}', back=f'A{n}')
        self.client.post('/duels/new/', {'with': self.pal.id, 'deck': deck.id})
        return Duel.objects.get()

    def begin(self, duel, user, ago=1000):
        duel.refresh_from_db()
        duel.play[str(user.id)] = world._blank(world.now_ms() - ago)
        duel.save()

    def test_a_whole_duel(self):
        duel, pal = self.duel(), self.as_user(self.pal)
        self.assertEqual(self.client.post(f'/duel/{duel.id}/go/', {}).json()['me'].get('start'), None)
        both = pal.post(f'/duel/{duel.id}/go/', {}).json()
        self.assertEqual(both['me']['start'], both['them']['start'])
        self.begin(duel, self.me), self.begin(duel, self.pal)
        for i in range(3):
            right = duel.questions[i]['answer']
            d = self.client.post(f'/duel/{duel.id}/answer/', {'i': i, 'pick': right}).json()
            self.assertTrue(d['result']['right'])
        self.assertEqual(d['me']['combo'], 3)
        again = self.client.post(f'/duel/{duel.id}/answer/', {'i': 2, 'pick': duel.questions[2]['answer']}).json()
        self.assertEqual((again['result'], again['me']['score']), (None, d['me']['score']))
        wrong = pal.post(f'/duel/{duel.id}/answer/', {'i': 0, 'pick': (duel.questions[0]['answer'] + 1) % 4}).json()
        self.assertEqual((wrong['result']['right'], wrong['me']['score']), (False, 0))
        duel.refresh_from_db()
        for p in duel.play.values():
            p['start'] -= 70000
        duel.save()
        end = self.client.get(f'/duel/{duel.id}/state/').json()
        self.assertEqual((end['done'], end['won']), (True, True))
        self.assertFalse(pal.get(f'/duel/{duel.id}/state/').json()['won'])
        for page in ('/duels/', f'/duel/{duel.id}/'):
            self.assertEqual(self.client.get(page).status_code, 200)

    def test_duels_do_not_leak_answers_or_let_others_in(self):
        duel = self.duel()
        self.begin(duel, self.me)
        state = self.client.get(f'/duel/{duel.id}/state/').json()
        self.assertEqual(set(state['question']), {'i', 'q', 'options'})
        self.assertNotIn('"answer"', self.client.get(f'/duel/{duel.id}/').content.decode())
        self.assertEqual(self.as_user(self.stranger).get(f'/duel/{duel.id}/state/').status_code, 404)
        self.assertEqual(self.as_user(self.stranger).post(f'/duel/{duel.id}/answer/', {'i': 0, 'pick': 0}).status_code, 404)

    def test_powers_work_once(self):
        duel = self.duel()
        self.begin(duel, self.me)
        gone = self.client.post(f'/duel/{duel.id}/power/', {'power': 'fifty'}).json()['hide']
        self.assertEqual(len(gone), 2)
        self.assertNotIn(duel.questions[0]['answer'], gone)
        self.assertEqual(self.client.post(f'/duel/{duel.id}/power/', {'power': 'fifty'}).status_code, 400)
        self.assertEqual(self.client.post(f'/duel/{duel.id}/power/', {'power': 'time'}).json()['state']['me']['extra'], world.EXTRA_MS)

    def test_strangers_and_tiny_decks_cannot_be_dueled(self):
        self.duel()
        self.client.post('/duels/new/', {'with': self.stranger.id, 'deck': FlashDeck.objects.get().id})
        tiny = FlashDeck.objects.create(user=self.me, title='Tiny')
        Flashcard.objects.create(deck=tiny, front='a', back='b')
        self.client.post('/duels/new/', {'with': self.pal.id, 'deck': tiny.id})
        self.assertEqual(Duel.objects.count(), 1)

    def test_hidden_people_are_not_on_the_campus(self):
        ends = world.now_ms() + 600000

        async def focusing():
            return {self.pal.id: ends, self.stranger.id: ends}
        with mock.patch('base.presence.focusing', focusing):
            seen = {p['id']: p for p in self.client.get('/api/campus/').json()['studying']}
            self.assertEqual((seen[self.pal.id]['name'], seen[self.stranger.id]['name']), ('worldpal', ''))
            self.as_user(self.pal).post('/api/buddy/', {'hidden': '1'})
            self.assertNotIn(self.pal.id, [p['id'] for p in self.client.get('/api/campus/').json()['studying']])
        self.assertEqual(self.client.post(f'/wave/{self.pal.id}/').status_code, 404)
        self.assertEqual(self.client.post(f'/wave/{self.stranger.id}/').status_code, 200)
        self.assertEqual(self.client.post(f'/wave/{self.stranger.id}/').status_code, 429)

    def test_the_ghost_is_last_week(self):
        now = timezone.now()
        StudySession.objects.create(user=self.me, subject='Old', start_time=now - timedelta(days=7), end_time=now, duration=40)
        StudySession.objects.create(user=self.me, subject='New', start_time=now, end_time=now, duration=15)
        g = world.ghost(self.me)
        self.assertEqual(([s['subject'] for s in g['last']], [s['min'] for s in g['me']]), (['Old'], [15]))
        self.assertAlmostEqual(g['last'][0]['at'], g['me'][0]['at'], delta=1)
        w = world.wrapped(self.me, 'week')
        self.assertEqual((w['total'], w['days'], w['subjects'][0]['name']), (15, 1, 'New'))


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class PlayTests(Base):
    def setUp(self):
        super().setUp()
        self.stranger = make_user('stranger')
        self.me.following.add(self.friend)
        self.chat = Chat.objects.create()
        self.chat.participants.add(self.me, self.friend)
        self.pal, self.out = self.client_class(), self.client_class()
        self.pal.force_login(self.friend)
        self.out.force_login(self.stranger)
        self.deck = FlashDeck.objects.create(user=self.me, title='Optics')
        self.card = Flashcard.objects.create(deck=self.deck, front='Refraction?', back='Light bends. It slows down.')

    def voice(self, size=400, kind='audio/webm'):
        return SimpleUploadedFile('v', b'x' * size, content_type=kind)

    def status(self, client, url):
        r = client.get(url)
        r.close()
        return r.status_code

    def heist(self, start=True, roles=('hacker', 'driver')):
        self.client.post('/heists/new/', {'chat': self.chat.id, 'minutes': 25})
        h = Heist.objects.latest('id')
        self.client.post(f'/heist/{h.id}/join/', {'role': roles[0]})
        self.pal.post(f'/heist/{h.id}/join/', {'role': roles[1]})
        if start:
            self.assertEqual(self.client.post(f'/heist/{h.id}/start/').json()['state'], 'running')
        return h

    def gone(self, heist, user, seconds):
        now = world.now_ms()
        Heist.objects.filter(id=heist.id).update(starts=now - 600000)
        HeistCrew.objects.filter(heist=heist).update(seen=now)
        HeistCrew.objects.filter(heist=heist, user=user).update(away=now - seconds * 1000)

    def test_pages_open(self):
        h = self.heist()
        self.client.post('/api/houses/join/')
        self.client.post('/time-machine/new/', {'subject': 'Physics', 'exam': timezone.localdate() + timedelta(days=10), 'syllabus': 'Optics 2h'})
        plan = ExamPlan.objects.get()
        for page in ('/heists/', f'/heist/{h.id}/', '/houses/', '/api/houses/', '/adventures/', '/palace/', f'/palace/{self.deck.id}/', '/teach/', '/capsules/',
                     '/time-machine/', f'/time-machine/{plan.id}/', '/radio/', '/', '/campus/', f'/room/{self.room.id}/'):
            with self.subTest(page):
                self.assertEqual(self.client.get(page).status_code, 200)
        for page in (f'/heist/{h.id}/', f'/heist/{h.id}/state/', f'/palace/{self.deck.id}/', f'/time-machine/{plan.id}/'):
            with self.subTest(page):
                self.assertEqual(self.out.get(page).status_code, 404)
        self.assertEqual(self.client_class().get('/heists/').status_code, 302)

    def test_a_heist_needs_two_people_and_separate_roles(self):
        self.client.post('/heists/new/', {'chat': self.chat.id, 'minutes': 25})
        h = Heist.objects.get()
        self.client.post(f'/heist/{h.id}/join/', {'role': 'hacker'})
        self.assertEqual(self.client.post(f'/heist/{h.id}/start/').status_code, 400)
        self.assertEqual(self.pal.post(f'/heist/{h.id}/join/', {'role': 'hacker'}).status_code, 400)
        self.pal.post(f'/heist/{h.id}/join/', {'role': 'driver'})
        self.pal.post(f'/heist/{h.id}/start/')
        h.refresh_from_db()
        self.assertEqual(h.state, 'waiting')
        self.assertEqual(self.out.post(f'/heist/{h.id}/join/', {'role': 'muscle'}).status_code, 404)

    def test_leaving_raises_the_alarm_after_a_grace(self):
        h = self.heist()
        self.gone(h, self.me, 15)
        self.assertEqual(self.client.post(f'/heist/{h.id}/here/').json()['alarm'], 0)
        self.gone(h, self.me, 50)
        self.assertAlmostEqual(self.pal.get(f'/heist/{h.id}/state/').json()['alarm'], 10, delta=.5)
        d = self.client.post(f'/heist/{h.id}/here/').json()
        self.assertAlmostEqual(d['alarm'], 10, delta=.5)
        self.assertEqual(next(c for c in d['crew'] if c['me'])['slips'], 1)
        self.gone(h, self.friend, 50)
        self.assertAlmostEqual(self.pal.post(f'/heist/{h.id}/here/').json()['alarm'], 15, delta=.8)
        self.assertEqual(self.client.post(f'/heist/{h.id}/power/').json()['alarm'], 0)
        self.assertTrue(all(c['used'] for c in self.client.post(f'/heist/{h.id}/power/').json()['crew'] if c['me']))

    def test_a_long_absence_gets_everyone_caught(self):
        h = self.heist()
        self.gone(h, self.me, 400)
        self.assertEqual(self.pal.get(f'/heist/{h.id}/state/').json()['state'], 'lost')
        self.client.post(f'/heist/{h.id}/here/')
        h.refresh_from_db()
        self.assertEqual(h.state, 'lost')

    def test_staying_cracks_the_vault_and_unlocks_the_mask(self):
        h = self.heist()
        now = world.now_ms()
        Heist.objects.filter(id=h.id).update(starts=now - 1500000, ends=now - 100)
        HeistCrew.objects.filter(heist=h).update(seen=now)
        self.assertEqual(self.client.get(f'/heist/{h.id}/state/').json()['state'], 'won')
        self.client.post('/api/buddy/', {'face': 'bandit'})
        self.assertEqual(Buddy.objects.get(user=self.me).face, 'bandit')

    def test_silence_counts_as_leaving_and_a_freeze_holds(self):
        h = self.heist(roles=('cracker', 'muscle'))
        self.gone(h, self.me, 0)
        now = world.now_ms()
        HeistCrew.objects.filter(heist=h, user=self.friend).update(seen=now - 80000)
        self.assertAlmostEqual(self.client.get(f'/heist/{h.id}/state/').json()['alarm'], 20, delta=.8)
        Heist.objects.filter(id=h.id).update(frozen=now + 90000)
        d = self.client.get(f'/heist/{h.id}/state/').json()
        self.assertEqual((d['alarm'], d['limit']), (0, 130))

    def test_houses_stay_even_and_minutes_capture(self):
        mine = play.join_house(self.me)
        self.assertEqual(play.join_house(self.me), mine)
        theirs = play.join_house(self.friend)
        self.assertNotEqual(mine, theirs)
        self.client.post('/api/houses/target/', {'building': 3})
        self.assertTrue(play.fight_for(self.me, 25)['taken'])
        self.assertFalse(play.fight_for(self.me, 25)['taken'])
        self.pal.post('/api/houses/target/', {'building': 3})
        self.assertFalse(play.fight_for(self.friend, 50)['taken'])
        self.assertIsNone(play.war()['owners'][3])
        self.assertTrue(play.fight_for(self.friend, 1)['taken'])
        self.assertIsNone(play.fight_for(self.stranger, 25))
        WarPoint.objects.update(week=play.monday() - timedelta(days=7))
        self.assertEqual(self.client.get('/api/campus/').json()['war']['flag'], theirs)
        self.assertEqual(self.client.get('/api/houses/').json()['owners'], [None] * 8)

    def test_a_focus_block_feeds_everything(self):
        play.join_house(self.me)
        ExamPlan.objects.create(user=self.me, subject='Physics', exam_on=timezone.localdate() + timedelta(days=9)).topics.create(title='Optics', minutes=20)
        d = self.client.post('/api/focus/log/', {'minutes': 25, 'subject': 'physics'}).json()
        self.assertTrue(d['success'])
        self.assertTrue(d['trip']['new'])
        self.assertLessEqual(play.PLACES[d['trip']['id']][1], 25)
        self.assertEqual(ExamPlan.objects.get().topics.get().spent, 20)
        self.assertEqual(WarPoint.objects.get().minutes, d['minutes'])

    def test_far_places_need_long_sessions(self):
        self.assertIsNone(play.travel(self.me, 5))
        for _ in range(60):
            play.travel(self.me, 24)
        self.assertEqual({play.PLACES[p][1] for p in Trip.objects.values_list('place', flat=True)}, {10})
        for _ in range(200):
            play.travel(self.me, 90)
        self.assertEqual(Trip.objects.values('place').distinct().count(), 16)

    def test_palace_shows_what_is_fading(self):
        now, c = timezone.now(), self.card
        states = [play.palace_card(c, now)['state']]
        for reps, interval, due in ((2, 3, 1), (4, 20, 9), (2, 3, -1), (2, 3, -6)):
            c.reps, c.interval, c.due = reps, interval, now + timedelta(days=due)
            states.append(play.palace_card(c, now)['state'])
        self.assertEqual(states, ['new', 'clean', 'glow', 'dusty', 'cobweb'])

    def test_lessons_are_private_until_shared(self):
        r = self.client.post('/api/teach/', {'card': self.card.id, 'got': 9, 'parts': 2, 'seconds': 12, 'audio': self.voice()}).json()['take']
        self.assertEqual((r['got'], r['shared']), (2, False))
        url = f"/take/{r['id']}/"
        self.friend.following.add(self.me)
        self.assertEqual([self.status(c, url) for c in (self.client, self.pal, self.out)], [200, 404, 404])
        self.assertEqual(self.pal.post(f'{url}share/').status_code, 404)
        self.client.post(f'{url}share/')
        self.assertEqual([self.status(c, url) for c in (self.pal, self.out)], [200, 404])
        self.assertContains(self.pal.get('/teach/'), 'Refraction?')
        for bad in ({'audio': self.voice(kind='text/html')}, {}):
            self.assertEqual(self.client.post('/api/teach/', {'card': self.card.id, **bad}).status_code, 400)
        self.assertEqual(self.pal.post('/api/teach/', {'card': self.card.id, 'audio': self.voice()}).status_code, 404)
        self.client.post(f'{url}remove/')
        self.assertFalse(Take.objects.exists())

    def test_capsules_keep_their_secret(self):
        day = timezone.localdate()
        self.assertEqual(self.client.post('/api/capsules/', {'to': self.friend.id, 'text': 'SECRETWORDS', 'lock': 'date', 'date': day + timedelta(days=2), 'audio': self.voice()}).status_code, 200)
        c = Capsule.objects.get()
        self.assertNotContains(self.pal.get('/capsules/'), 'SECRETWORDS')
        self.assertEqual(self.pal.post(f'/capsule/{c.id}/open/').status_code, 403)
        self.assertEqual(self.pal.get(f'/capsule/{c.id}/audio/').status_code, 404)
        Capsule.objects.update(open_on=day)
        self.assertNotContains(self.pal.get('/capsules/'), 'SECRETWORDS')
        self.assertEqual(self.client.post(f'/capsule/{c.id}/open/').status_code, 404)
        d = self.pal.post(f'/capsule/{c.id}/open/').json()
        self.assertEqual((d['text'], d['from'], d['audio']), ('SECRETWORDS', 'asha', True))
        self.assertEqual(self.pal.get(f'/capsule/{c.id}/audio/').status_code, 200)
        self.assertEqual(self.client.get(f'/capsule/{c.id}/audio/').status_code, 404)

    def test_capsule_locks(self):
        send = lambda **d: self.client.post('/api/capsules/', {'text': 'hi', **d}).status_code
        today = timezone.localdate()
        self.assertEqual([send(lock='date', date=today), send(lock='date', date='x'), send(lock='nope'), send(lock='level', amount=1), send(lock='boss', boss=99),
                          send(lock='hours', amount=1, to=self.stranger.id)], [400] * 6)
        self.assertEqual(send(lock='hours', amount=1), 200)
        now = timezone.now()
        self.assertEqual(play.ripen(self.me), 0)
        StudySession.objects.create(user=self.me, subject='x', start_time=now, end_time=now, duration=60)
        self.assertEqual((play.ripen(self.me), play.ripen(self.me)), (1, 0))
        boss = Boss.objects.create(creator=self.me, name='Ohm', subject='Physics', exam_on=today + timedelta(days=5), hp=9, hp_max=9, settled_on=today)
        self.assertEqual(send(lock='boss', boss=boss.id), 200)
        self.assertEqual(play.ripen(self.me), 0)
        Boss.objects.update(state='won')
        self.assertEqual(play.ripen(self.me), 1)

    def test_syllabus_and_plan(self):
        self.assertEqual(play.read_syllabus('1. Kinematics 2h\n- Laws of motion, 90 min\n\n* Heat (1.5 hours)\nChapter 4\nWaves'),
                         [('Kinematics', 120), ('Laws of motion', 90), ('Heat', 90), ('Chapter 4', 60), ('Waves', 60)])
        self.client.post('/time-machine/new/', {'subject': 'Physics', 'exam': timezone.localdate() + timedelta(days=10), 'syllabus': 'A 5h\nB 5h'})
        plan = ExamPlan.objects.get()
        f = play.forecast(plan)
        self.assertEqual((f['total'], f['days'], len(f['plan'])), (600, 10, 10))
        self.assertEqual(sum(p['min'] for d in f['plan'] for p in d['parts']), 600)
        self.assertTrue(f['plan'][-1]['revise'])
        self.assertGreater(f['futures'][1]['percent'], f['futures'][0]['percent'])
        ExamPlan.objects.update(created=timezone.now() - timedelta(days=4))
        late = play.forecast(ExamPlan.objects.get())
        self.assertEqual(late['missed'], 3)
        topic = plan.topics.first()
        self.assertEqual(self.pal.post(reverse('exam-topic', args=[topic.id])).status_code, 404)
        self.client.post(reverse('exam-topic', args=[topic.id]))
        self.assertEqual(play.forecast(plan)['done'], 300)
        for exam in (timezone.localdate(), 'x'):
            self.client.post('/time-machine/new/', {'subject': 'P', 'exam': exam, 'syllabus': 'A'})
        self.assertEqual(ExamPlan.objects.count(), 1)

    def test_radio_has_one_dj(self):
        here = {self.me.id, self.friend.id}
        with mock.patch('base.play_views.listeners', lambda room: here):
            url = f'/room/{self.room.id}/radio/'
            self.assertEqual(self.client.post(url, {'station': 'lofi', 'rain': 500}).json()['show']['mix']['rain'], 100)
            self.assertEqual([self.pal.post(url, {'station': 'space'}).status_code, self.out.post(url, {'station': 'space'}).status_code, self.client.post(url, {'station': 'x'}).status_code], [403, 403, 400])
            self.assertContains(self.client.get('/radio/'), 'Optics')
            here.discard(self.me.id)
            self.assertEqual(self.pal.post(url, {'station': 'space'}).status_code, 200)
            self.assertEqual(RadioShow.objects.get().dj, self.friend)

    def test_shouts_are_for_breaks(self):
        url = f'/room/{self.room.id}/shout/'
        with mock.patch('base.play_views.listeners', lambda room: {self.me.id}):
            self.assertEqual(self.out.post(url, {'audio': self.voice()}).status_code, 403)
            self.assertEqual(self.client.post(url, {'audio': self.voice(100 * 1024)}).status_code, 400)
            Room.objects.update(focus_ends=timezone.now() + timedelta(minutes=5))
            self.assertEqual(self.client.post(url, {'audio': self.voice()}).status_code, 400)
            Room.objects.update(focus_ends=None)
            self.assertEqual(self.client.post(url, {'audio': self.voice()}).status_code, 200)
            self.assertEqual(self.client.post(url, {'audio': self.voice()}).status_code, 429)


class MindTests(Base):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.out_user = make_user('zoya')
        self.pal, self.out = self.client_class(), self.client_class()
        self.client.force_login(self.me)
        self.pal.force_login(self.friend)
        self.out.force_login(self.out_user)
        self.me.following.add(self.friend)
        self.files = tempfile.TemporaryDirectory()
        self.addCleanup(self.files.cleanup)
        holder = override_settings(MEDIA_ROOT=self.files.name)
        holder.enable()
        self.addCleanup(holder.disable)

    def deck(self, user, n=10, subject='Physics'):
        deck = FlashDeck.objects.create(user=user, title=subject, subject=subject)
        return deck, [Flashcard.objects.create(deck=deck, front=f'{subject} {i}?', back=str(i)) for i in range(n)]

    def review(self, user, card, days, grade=2):
        r = CardReview.objects.create(user=user, card=card, grade=grade)
        CardReview.objects.filter(id=r.id).update(created=timezone.now() - timedelta(days=days))

    def note(self, words=30, days=10):
        raw = [{'t': f'word{i}', 'b': [.1, i / 40, .2, .02], 'c': '#ffffff'} for i in range(words)]
        return self.client.post('/vanishing/new/', {'title': 'Heat', 'subject': 'Physics', 'exam': timezone.localdate() + timedelta(days=days),
                                'words': json.dumps(raw), 'photo': SimpleUploadedFile('p.jpg', b'jpeg-bytes', 'image/jpeg')})

    def test_pages_open(self):
        for page in ('future', 'galaxy', 'vanishing', 'echo', 'constellation', 'mirror'):
            self.assertEqual(self.client.get(f'/{page}/').status_code, 200)
            self.assertEqual(self.client_class().get(f'/{page}/').status_code, 302)

    def test_learns_how_fast_someone_forgets(self):
        rng = random.Random(4)

        def person(k):
            logs, truth = {}, []
            for card in range(70):
                at, s, log = rng.random() * 5, None, []
                for gap in (0, 1, 3, 7, 14):
                    at += gap
                    grade = 2 if not s or rng.random() < mind.recall(gap, s) else 0
                    s = mind.step(s, gap, grade, k, 2.4)
                    log.append((at, grade))
                logs[card] = log
                truth.append(mind.recall(10, s))
            m = mind.learn(logs)
            guess = [mind.recall(10, mind.strength_of(log, m['k'], m['g'])[0]) for log in logs.values()]
            self.assertTrue(m['enough'])
            self.assertLess(abs(sum(guess) - sum(truth)) / 70, .06)
            return sum(guess) / 70
        self.assertLess(person(.45) + .05, person(2))

    def test_twin(self):
        self.assertTrue(mind.twin(self.me)['empty'])
        deck, cards = self.deck(self.me, 12)
        self.deck(self.me, 5, 'History')
        for c in cards[:8]:
            self.review(self.me, c, 6)
        self.review(self.friend, cards[9], 1)
        plan = ExamPlan.objects.create(user=self.me, subject='physics', exam_on=timezone.localdate() + timedelta(days=5))
        t = mind.twin(self.me, plan)
        self.assertEqual((t['cards'], t['days'], len(t['stop']), len(t['keep'])), (12, 5, 6, 6))
        self.assertGreater(t['after'], t['score'])
        self.assertGreater(t['keep'][-1], t['stop'][-1])
        self.assertTrue(t['low'] <= t['score'] <= t['high'])
        self.assertEqual(t['paper'], mind.twin(self.me, plan)['paper'])
        self.assertFalse(t['model']['enough'])
        other = ExamPlan.objects.create(user=self.friend, subject='Secret', exam_on=timezone.localdate() + timedelta(days=5))
        self.assertNotContains(self.client.get(f'/future/?exam={other.id}'), 'Secret')

    def test_twin_nudge_waits_until_it_knows_you(self):
        User.objects.filter(id=self.me.id).update(push_on=True)
        self.me.refresh_from_db()
        deck, cards = self.deck(self.me, 12)
        for c in cards:
            self.review(self.me, c, 9)
        ExamPlan.objects.create(user=self.me, subject='Physics', exam_on=timezone.localdate() + timedelta(days=5))
        kinds = lambda: [str(h) for h in nudges.habits(self.me, timezone.now()) if 'twin' in str(h)]
        self.assertFalse(kinds())
        for days in (7, 5, 3, 1):
            for c in cards:
                self.review(self.me, c, days)
        self.assertTrue(kinds())

    def test_words_vanish_on_schedule(self):
        self.assertEqual(self.note().status_code, 200)
        note, today = VanishingNote.objects.get(), timezone.localdate()
        gone = [mind.note_today(note, today + timedelta(days=d))['gone'] for d in range(11)]
        self.assertEqual(gone, sorted(gone))
        self.assertEqual((gone[0], gone[9], gone[10]), (3, 30, 30))
        t = mind.note_today(note)
        self.assertEqual(len(t['ask']), 3)
        url, (a, b) = f'/vanishing/{note.id}/answer/', t['ask'][:2]
        self.assertEqual(self.pal.post(url, {'i': a, 'ok': 1}).status_code, 404)
        self.client.post(url, {'i': a, 'ok': 1})
        self.client.post(url, {'i': b, 'ok': 0})
        note.refresh_from_db()
        after = mind.note_today(note)
        self.assertTrue(after['words'][a]['gone'])
        self.assertFalse(after['words'][b]['gone'])
        self.assertEqual((after['left'], after['known']), (1, 1))
        tomorrow = mind.note_today(note, today + timedelta(days=1))
        self.assertTrue(tomorrow['words'][b]['gone'])
        self.assertIn(b, tomorrow['ask'])
        self.assertNotIn(a, tomorrow['ask'])
        self.assertEqual(self.client.post(url, {'i': 999, 'ok': 1}).status_code, 400)

    def test_notes_are_private(self):
        self.note()
        note = VanishingNote.objects.get()
        photo = self.client.get(f'/vanishing/{note.id}/photo/')
        self.assertEqual(photo.status_code, 200)
        photo.close()
        for path in ('', 'photo/'):
            self.assertEqual(self.pal.get(f'/vanishing/{note.id}/{path}').status_code, 404)
        self.assertEqual(self.pal.post(f'/vanishing/{note.id}/remove/').status_code, 404)
        name = note.photo.path
        self.client.post(f'/vanishing/{note.id}/remove/')
        self.assertFalse(os.path.exists(name))
        self.assertEqual(self.note(words=2).status_code, 400)
        self.assertEqual(self.note(days=0).status_code, 400)
        junk = [{'t': 'x'}, 5, {'t': 'ok', 'b': [float('nan'), 0, 1, 1]}, {'t': 'fine', 'b': [0, 0, 1, 1], 'c': 'red;background:url(x)'}]
        self.assertEqual([w['c'] for w in mind.read_words(junk)], ['#ffffff'])

    def test_galaxy_is_shared_only_by_choice(self):
        deck, cards = self.deck(self.friend, 8, 'Chemistry')
        for c in cards:
            self.review(self.friend, c, 0, 3)
        self.deck(self.me, 4, 'Chemistry')
        self.assertEqual(mind.neighbours(self.me, [self.friend]), [])
        self.assertEqual(self.client.post('/galaxy/ask/', {'user': self.friend.id, 'subject': 'Chemistry'}).status_code, 400)
        self.assertTrue(self.pal.post('/galaxy/share/', {'on': 1}).json()['shared'])
        near = mind.neighbours(self.me, [self.friend])
        self.assertEqual(near[0]['learn'], ['Chemistry'])
        page = self.client.get('/galaxy/')
        self.assertContains(page, 'ravi')
        self.assertNotContains(page, 'Chemistry 7?')
        self.assertNotContains(self.out.get('/galaxy/'), 'ravi')
        with mock.patch('base.messaging.push'):
            self.assertEqual(self.client.post('/galaxy/ask/', {'user': self.friend.id, 'subject': 'Chemistry'}).status_code, 200)
        self.assertIn('Chemistry', ChatMessage.objects.get().content)
        self.assertEqual(self.client.post('/galaxy/ask/', {'user': self.friend.id, 'subject': 'Anything'}).status_code, 400)
        self.assertEqual(self.out.post('/galaxy/ask/', {'user': self.friend.id, 'subject': 'Chemistry'}).status_code, 400)

    def test_echo_is_a_fair_test(self):
        deck, cards = self.deck(self.me, 21)
        self.pal.post('/echo/new/', {'deck': deck.id})
        self.assertFalse(EchoNight.objects.exists())
        self.client.post('/echo/new/', {'deck': deck.id})
        night = EchoNight.objects.get()
        self.assertEqual((len(night.cards), sum(c['on'] for c in night.cards)), (16, 8))
        url = f'/echo/{night.id}/'
        results = ','.join(f"{c['id']}:{int(c['on'])}" for c in night.cards)
        self.assertEqual(self.client.post(url + 'morning/', {'results': results}).status_code, 404)
        self.assertEqual(self.pal.post(url + 'slept/', {'plays': 9}).status_code, 404)
        self.client.post(url + 'slept/', {'plays': 300, 'minutes': 420})
        r = self.client.post(url + 'morning/', {'results': results + f',{cards[0].id + 999}:1'}).json()
        self.assertEqual((r['on'], r['off'], r['stats']['verdict']), ([8, 8], [0, 8], 'wait'))
        EchoNight.objects.bulk_create([EchoNight(user=self.me, deck=deck, cards=night.cards, results=dict(EchoNight.objects.get(id=night.id).results), state='done', plays=5) for _ in range(5)])
        self.assertEqual(mind.echo_stats(self.me)['verdict'], 'helps')
        EchoNight.objects.update(plays=0)
        self.assertEqual(mind.echo_stats(self.me)['nights'], 0)

    def test_constellation(self):
        clock = [10 ** 12]
        with mock.patch('base.mind.now_ms', lambda: clock[0]), mock.patch('base.messaging.push'):
            self.client.post('/constellation/new/', {'minutes': 15})
            sky = Sky.objects.get()
            url = f'/constellation/{sky.code}/'
            self.assertEqual(self.client.get(url).status_code, 200)
            self.pal.post(url + 'join/')
            self.pal.post(url + 'start/')
            self.assertEqual(self.client.get(url + 'state/').json()['state'], 'waiting')
            self.client.post(url + 'start/')
            for c in (self.client, self.pal):
                c.post(url + 'down/')
            self.out.post(url + 'down/')
            self.assertEqual(SkyStar.objects.count(), 2)
            clock[0] += 10000
            for _ in range(15):
                clock[0] += 20000
                self.client.post(url + 'beat/')
                self.pal.post(url + 'beat/')
            state = self.pal.post(url + 'up/').json()
            self.assertEqual([s['down'] for s in state['stars']], [True, False])
            for _ in range(31):
                clock[0] += 20000
                self.client.post(url + 'beat/')
            done = self.client.get(url + 'state/').json()
            self.assertEqual(done['state'], 'done')
            self.assertEqual([s['part'] for s in done['stars']], [1, round(300 / 900, 3)])
            self.assertEqual([s['lifts'] for s in done['stars']], [0, 1])
            self.assertContains(self.client.get('/constellation/'), sky.name)

    def test_lost_phone_goes_dark(self):
        clock = [10 ** 12]
        with mock.patch('base.mind.now_ms', lambda: clock[0]), mock.patch('base.messaging.push'):
            self.client.post('/constellation/new/', {'minutes': 15})
            url = f'/constellation/{Sky.objects.get().code}/'
            self.client.post(url + 'start/')
            self.client.post(url + 'down/')
            clock[0] += 200000
            self.assertFalse(self.client.get(url + 'state/').json()['stars'][0]['down'])
            back = self.client.post(url + 'beat/').json()['stars'][0]
            self.assertEqual((back['down'], back['lifts'], back['part']), (True, 1, round(65 / 900, 3)))


FIRST = {'HELPER_KEY': 'k1', 'HELPER_URL': 'https://first.test/', 'HELPER_MODEL': 'one', 'HELPER_BACKUP_KEY': '', 'HELPER_BACKUP_URL': '', 'HELPER_BACKUP_MODEL': ''}
BACKUP = {'HELPER_BACKUP_KEY': 'k2', 'HELPER_BACKUP_URL': 'https://backup.test/', 'HELPER_BACKUP_MODEL': 'two'}


class HelperTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='asker', email='asker@example.com', password='x', email_verified=True)
        self.other = User.objects.create_user(username='stranger', email='stranger@example.com', password='x', email_verified=True)
        self.client.force_login(self.user)
        self.pal = Client()
        self.pal.force_login(self.other)
        self.deck = FlashDeck.objects.create(user=self.user, title='Cells')
        Flashcard.objects.create(deck=self.deck, front='What does the mitochondria make?', back='ATP')
        theirs = FlashDeck.objects.create(user=self.other, title='Hidden deck')
        self.secret = Flashcard.objects.create(deck=theirs, front='What is the zanzibar protocol?', back='A private thing')

    def ask(self, text, page='/', client=None):
        r = (client or self.client).post('/api/helper/ask/', {'text': text, 'page': page})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_needs_login(self):
        for url in ('/api/helper/', '/api/tour/'):
            self.assertEqual(Client().get(url).status_code, 302)
        self.assertEqual(Client().post('/api/helper/ask/', {'text': 'hi'}).status_code, 302)

    def test_knows_the_features(self):
        wanted = {
            'how do boss battles work': 'bosses', 'what is a heist': 'heists', 'where is my buddy': 'buddy', 'how do I change the theme': 'places', 'how do i make flashcards': 'cards',
            'boss battle kaise khelte hai': 'bosses', 'what is the focus mirror': 'mirror', 'how do duels work': 'duels', 'what is the memory palace': 'palace', 'how do i use the planer': 'planner',
        }
        for text, id in wanted.items():
            with self.subTest(text):
                self.ask(text)
                self.assertEqual(HelperNote.objects.get(mine=False).extra.get('id'), id)
                HelperNote.objects.all().delete()

    def test_every_page_it_links_to_opens(self):
        for x in guide.FEATURES:
            with self.subTest(x['id']):
                url = helper.link(x['id'], self.user)['url'].split('#')[0]
                self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_never_shows_another_persons_things(self):
        d = json.dumps(self.ask('what is the zanzibar protocol'))
        self.assertNotIn('private thing', d)
        self.assertNotIn('Hidden deck', d)
        self.assertIn('ATP', json.dumps(self.ask('what does the mitochondria make')))
        self.assertEqual(self.pal.get('/api/helper/').json()['notes'], [])
        row = HelperNote.objects.filter(user=self.user, mine=False).first()
        self.assertEqual(self.pal.post(f'/api/helper/{row.id}/vote/', {'vote': '1'}).status_code, 404)
        self.pal.post('/api/helper/clear/')
        self.assertTrue(HelperNote.objects.filter(user=self.user).exclude(text='').exists())
        self.assertEqual(self.pal.post('/api/helper/card/', {'deck': self.deck.id, 'front': 'a', 'back': 'b'}).status_code, 400)

    def test_commands(self):
        self.assertEqual(self.ask('start a 30 minute timer')['do']['minutes'], 30)
        self.assertEqual(self.ask('switch to monsoon')['do'], {'type': 'theme', 'place': 'monsoon'})
        self.assertEqual(self.ask('take me to the galaxy')['do']['type'], 'go')
        draft = self.ask('plan physics tomorrow at 6pm for 2 hours')['card']
        self.assertEqual((draft['from'], draft['minutes']), ('18:00', 120))
        self.assertFalse(StudyPlan.objects.exists())
        r = self.client.post('/api/helper/plan/', {k: draft[k] for k in ('title', 'subject', 'day', 'from', 'minutes')})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(StudyPlan.objects.get().user, self.user)

    def test_bad_input(self):
        good = {'title': 'x', 'day': '2099-01-01', 'from': '10:00', 'minutes': '30'}
        for change in ({'minutes': '0'}, {'minutes': 'x'}, {'day': 'nope'}, {'day': '2001-01-01'}, {'title': ' '}):
            self.assertEqual(self.client.post('/api/helper/plan/', {**good, **change}).status_code, 400)
        self.assertEqual(self.client.post('/api/helper/ask/', {'text': '  '}).status_code, 400)
        self.assertEqual(self.client.post('/api/helper/card/', {'deck': self.deck.id, 'front': 'a', 'back': ''}).status_code, 400)

    def test_too_many_at_once(self):
        HelperNote.objects.bulk_create(HelperNote(user=self.user, mine=True, text='hi') for _ in range(20))
        self.assertEqual(self.client.post('/api/helper/ask/', {'text': 'hello'}).status_code, 429)

    def test_history_vote_and_clear(self):
        id = self.ask('how do duels work')['id']
        self.client.post(f'/api/helper/{id}/vote/', {'vote': '1'})
        notes = self.client.get('/api/helper/').json()['notes']
        self.assertEqual([n['mine'] for n in notes], [True, False])
        self.assertEqual((notes[1]['id'], notes[1]['vote']), (id, 1))
        self.client.post('/api/helper/clear/')
        self.assertEqual(self.client.get('/api/helper/').json()['notes'], [])

    def test_care_comes_first(self):
        with override_settings(**FIRST), mock.patch('base.helper.requests.post') as sent:
            User.objects.filter(id=self.user.id).update(helper_more=True)
            self.assertIn('14416', self.ask('i want to kill myself')['text'])
            sent.assert_not_called()

    def test_outside_help_is_only_used_when_chosen(self):
        with override_settings(**FIRST), mock.patch('base.helper.requests.post') as sent:
            self.ask('what makes this better than a paper diary')
            sent.assert_not_called()
            self.assertTrue(self.client.get('/api/helper/').json()['can_more'])
        self.client.post('/api/helper/choose/', {'more': '1'})
        self.user.refresh_from_db()
        self.assertFalse(self.user.helper_more)

    @override_settings(**FIRST)
    def test_outside_reply_is_checked(self):
        self.client.post('/api/helper/choose/', {'more': '1'})
        said = {'text': 'Try **bosses**. https://evil.example/x <img src=x>', 'pages': ['bosses', 'https://evil.example', 'admin'], 'ask': ['How do I win?'], 'known': True}
        with mock.patch('base.helper.requests.post') as sent:
            sent.return_value.json.return_value = {'choices': [{'message': {'content': json.dumps(said)}}]}
            d = self.ask('what makes this better than a paper diary')
        sent.assert_called_once()
        self.assertNotIn('evil', json.dumps(d))
        self.assertEqual([x['url'] for x in d['links']], [helper.link('bosses')['url']])
        body = json.dumps(sent.call_args.kwargs['json'])
        for private in ('asker', 'stranger', '@example.com', 'zanzibar', 'Hidden deck'):
            self.assertNotIn(private, body)

    @override_settings(**FIRST)
    def test_falls_back_when_outside_breaks(self):
        User.objects.filter(id=self.user.id).update(helper_more=True)
        for broken in ({'side_effect': helper.requests.Timeout}, {'return_value': mock.Mock(json=lambda: {'choices': []})}, {'return_value': mock.Mock(json=lambda: {'choices': [{'message': {'content': 'not json'}}]})}):
            with mock.patch('base.helper.requests.post', **broken):
                self.assertTrue(self.ask('what makes this better than a paper diary')['text'])
        self.assertFalse(HelperNote.objects.filter(outside=True).exists())

    @override_settings(**FIRST, HELPER_EACH=1)
    def test_daily_limit_survives_clearing(self):
        User.objects.filter(id=self.user.id).update(helper_more=True)
        said = {'text': 'Fine.', 'pages': [], 'ask': [], 'known': True}
        with mock.patch('base.helper.requests.post') as sent:
            sent.return_value.json.return_value = {'choices': [{'message': {'content': json.dumps(said)}}]}
            self.ask('what makes this better than a paper diary')
            self.client.post('/api/helper/clear/')
            self.ask('what makes this better than a paper notebook')
        self.assertEqual(sent.call_count, 1)

    def test_backup_answers_when_the_first_fails(self):
        User.objects.filter(id=self.user.id).update(helper_more=True)
        StudyPlan.objects.create(user=self.user, title='Quokka revision', subject='Quokka', start_date=timezone.now(), end_date=timezone.now() + timedelta(hours=1), estimated_hours=1)
        good = mock.Mock(json=lambda: {'choices': [{'message': {'content': json.dumps({'text': 'From the backup.', 'pages': [], 'ask': [], 'known': True})}}]})
        limit = mock.Mock(raise_for_status=mock.Mock(side_effect=requests.HTTPError('429')))
        empty = mock.Mock(json=lambda: {'choices': []})
        for broken in (limit, empty, requests.Timeout()):
            HelperNote.objects.all().delete()
            self.ask('how do duels work')
            with override_settings(**{**FIRST, **BACKUP}), mock.patch('base.helper.requests.post', side_effect=[broken, good]) as sent:
                self.assertEqual(self.ask('what makes this better than a paper diary')['text'], 'From the backup.')
            first, second = sent.call_args_list
            self.assertEqual([c.args[0] for c in (first, second)], ['https://first.test/', 'https://backup.test/'])
            self.assertEqual([c.kwargs['headers']['Authorization'] for c in (first, second)], ['Bearer k1', 'Bearer k2'])
            self.assertIn('Quokka', json.dumps(first.kwargs['json']))
            self.assertNotIn('Quokka', json.dumps(second.kwargs['json']))
            self.assertEqual([m['role'] for m in second.kwargs['json']['messages']], ['system', 'user'])

    def test_backup_rests_while_the_first_works_and_both_can_fail(self):
        User.objects.filter(id=self.user.id).update(helper_more=True)
        good = mock.Mock(json=lambda: {'choices': [{'message': {'content': json.dumps({'text': 'From the first.', 'pages': [], 'ask': [], 'known': True})}}]})
        with override_settings(**{**FIRST, **BACKUP}):
            with mock.patch('base.helper.requests.post', side_effect=[good]) as sent:
                self.assertEqual(self.ask('what makes this better than a paper diary')['text'], 'From the first.')
                self.assertEqual(sent.call_count, 1)
            with mock.patch('base.helper.requests.post', side_effect=requests.ConnectionError) as sent:
                self.assertTrue(self.ask('what makes this better than a paper diary')['text'])
                self.assertEqual(sent.call_count, 2)


class TourTests(TestCase):
    def test_new_people_get_it_and_older_ones_do_not(self):
        old = User.objects.create_user(username='longtimer', email='l@example.com', password='x', email_verified=True)
        self.client.force_login(old)
        self.assertNotContains(self.client.get('/'), 'data-tour="new"')
        old.tour = {'state': 'new'}
        old.save()
        self.assertContains(self.client.get('/'), 'data-tour="new"')
        self.client.post('/api/tour/', {'state': 'done', 'seen': 'home,nonsense'})
        self.assertNotContains(self.client.get('/'), 'data-tour="new"')
        old.refresh_from_db()
        self.assertNotIn('nonsense', old.tour['seen'])
        self.assertEqual(self.client.post('/api/tour/', {'state': 'hacked'}).status_code, 400)

    def test_every_stop_opens(self):
        user = User.objects.create_user(username='walker', email='w@example.com', password='x', email_verified=True)
        self.client.force_login(user)
        steps = self.client.get('/api/tour/').json()['steps']
        self.assertGreater(len(steps), 30)
        for url in {s['url'].split('#')[0] for s in steps}:
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 200)

class ProgressTests(TestCase):
    def setUp(self):
        self.user, self.pal, self.odd = (User.objects.create_user(username=n, email=f'{n}@example.com', password='x', email_verified=True) for n in ('asha', 'bela', 'chirag'))
        self.client.force_login(self.user)
        self.now = timezone.localtime().replace(hour=0, minute=5, second=0, microsecond=0)
        for back, subject, minutes in ((0, 'Physics', 50), (3, 'Maths', 25), (10, 'Physics', 40), (75, 'History', 90)):
            StudySession.objects.create(user=self.user, subject=subject, start_time=self.now - timedelta(days=back), duration=minutes)
        StudySession.objects.create(user=self.odd, subject='Secret subject', start_time=self.now, duration=600)
        self.chat = messaging.direct_chat(self.user, self.pal)

    def send(self, **data):
        return self.client.post('/api/progress/share/', {'period': 'week', 'to': f'c{self.chat.id}', **data})

    def test_totals_by_period(self):
        for key, minutes in (('day', 50), ('week', 75), ('month', 115), ('m2', 115), ('m3', 205), ('m12', 205), ('all', 205)):
            with self.subTest(key):
                d = self.client.get('/api/progress/', {'period': key}).json()
                self.assertEqual(d['minutes'], minutes)
                self.assertEqual(sum(b['minutes'] for b in d['trend']), minutes)
                self.assertEqual(sum(s['minutes'] for s in d['subjects']), minutes)
        self.assertEqual(self.client.get('/api/progress/', {'period': 'week'}).json()['before'], 0 + 40)

    def test_a_day_adds_up_with_plans(self):
        StudyPlan.objects.create(user=self.user, title='Essay', subject='English', start_date=self.now + timedelta(minutes=10), end_date=self.now + timedelta(minutes=100), estimated_hours=1.5, status='completed')
        d = self.client.get('/api/progress/', {'period': 'day'}).json()
        self.assertEqual(d['minutes'], 140)
        self.assertEqual(sum(b['minutes'] for b in d['trend']), 140)

    def test_chosen_days(self):
        day = lambda n: (self.now - timedelta(days=n)).date().isoformat()
        self.assertEqual(self.client.get('/api/progress/', {'period': 'custom', 'from': day(11), 'to': day(2)}).json()['minutes'], 65)
        for bad in ({'period': 'custom'}, {'period': 'custom', 'from': 'x', 'to': 'y'}, {'period': 'custom', 'from': day(-5), 'to': day(-9)}, {'period': 'm99'}):
            self.assertEqual(self.client.get('/api/progress/', bad).status_code, 400)
            self.assertEqual(self.client.get('/progress/pdf/', bad).status_code, 400)

    def test_needs_login(self):
        for url in ('/progress/', '/progress/pdf/', '/api/progress/', '/api/progress/people/'):
            self.assertEqual(Client().get(url).status_code, 302)

    def test_pdf(self):
        StudySession.objects.create(user=self.user, subject='\u092d\u094c\u0924\u093f\u0915\u0940 \U0001f600 \u20b9', start_time=self.now, duration=30)
        for n in range(130):
            StudySession.objects.create(user=self.user, subject=f'Subject {n} ' + 'long ' * 12, start_time=self.now - timedelta(days=n % 20), duration=1500 if n == 3 else 5)
        for key, place in (('day', 'kites'), ('week', 'nowhere'), ('m5', 'train'), ('all', '')):
            r = self.client.get('/progress/pdf/', {'period': key, 'place': place})
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.content.startswith(b'%PDF'))
            self.assertIn('attachment', r['Content-Disposition'])
        self.client.force_login(self.pal)
        self.assertTrue(self.client.get('/progress/pdf/', {'period': 'all'}).content.startswith(b'%PDF'))

    def test_share(self):
        self.assertEqual(self.send(words='Look').status_code, 200)
        m = ChatMessage.objects.get(message_type='progress')
        self.assertEqual((m.data['minutes'], m.content), (75, 'Look'))
        self.assertIn('subjects', m.data)
        self.send(subjects='0', hours='0')
        hidden = ChatMessage.objects.filter(message_type='progress').latest('id').data
        self.assertFalse({'subjects', 'part', 'share'} & set(hidden))
        self.assertNotIn('Physics', json.dumps(hidden))
        self.assertEqual(self.send(period='custom', **{'from': self.now.date().isoformat(), 'to_day': self.now.date().isoformat()}).status_code, 200)

    def test_share_limits(self):
        theirs = messaging.direct_chat(self.pal, self.odd)
        for to in ('', f'c{theirs.id}', f'u{self.odd.id}', f'u{self.user.id}', 'c999999', 'u999999', 'zzz', ','.join(f'c{n}' for n in range(1, 8))):
            with self.subTest(to):
                self.assertEqual(self.send(to=to).status_code, 400)
        self.assertFalse(ChatMessage.objects.filter(message_type='progress').exists())
        self.odd.followers.add(self.user)
        self.assertEqual(self.send(to=f'u{self.odd.id}').status_code, 200)

    def test_cannot_forge(self):
        self.send(minutes='9999', level='99')
        self.assertEqual(ChatMessage.objects.get(message_type='progress').data['minutes'], 75)

    def test_no_forward(self):
        self.send()
        with self.assertRaises(messaging.Refused):
            messaging.forward(self.user, ChatMessage.objects.get(message_type='progress').id, [self.chat.id])

    def test_people(self):
        rows = self.client.get('/api/progress/people/').json()['rows']
        self.assertEqual([r['name'] for r in rows], ['bela'])


class HelperActsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='doer', email='doer@example.com', password='x', email_verified=True)

    def do(self, text):
        return helper.answer(self.user, text).get('do')

    def test_theme_lock(self):
        for text in ('lock this theme', 'do you want to lock this theme for every login?', 'keep this theme always'):
            self.assertEqual(self.do(text), {'type': 'lock', 'on': True, 'place': ''})
        self.assertEqual(self.do('lock monsoon for every login')['place'], 'monsoon')
        self.assertFalse(self.do('i want a new theme every login')['on'])

    def test_two_things_at_once(self):
        self.assertEqual([d['type'] for d in self.do('switch to library and start a 30 minute timer on physics')], ['theme', 'timer'])
        r = helper.answer(self.user, 'plan maths tomorrow at 5pm for 1 hour and lock this theme')
        self.assertEqual((r['do'][0]['type'], r['card']['kind']), ('lock', 'draft'))

    def test_reports(self):
        self.assertEqual(self.do('download my report for the last 3 months'), {'type': 'pdf', 'period': 'm3'})
        self.assertEqual(self.do('pichle 3 mahine ki report download karo'), {'type': 'pdf', 'period': 'm3'})
        self.assertEqual(self.do('share my weekly progress with bela'), {'type': 'share', 'period': 'week', 'to': 'bela'})

    @override_settings(HELPER_KEY='k', HELPER_URL='https://one.example/x', HELPER_MODEL='m', HELPER_BACKUP_KEY='')
    def test_outside_can_act(self):
        self.user.helper_more = True
        self.user.save()
        def said(**got):
            body = {'text': 'Done.', 'run': [], 'pages': [], 'ask': [], 'known': True, **got}
            return mock.Mock(status_code=200, ok=True, json=lambda: {'choices': [{'message': {'content': json.dumps(body)}, 'finish_reason': 'stop'}]})
        ask = 'the whole page looks much too bright for me when it gets late honestly'
        with mock.patch('base.helper.requests.post', return_value=said(run=['switch to observatory', 'lock this theme'], ask=['Do you want to lock it?', 'Start a 25 minute timer'])):
            r = helper.answer(self.user, ask)
        self.assertEqual([d['type'] for d in r['do']], ['theme', 'lock'])
        self.assertEqual(r['chips'], ['Start a 25 minute timer'])
        with mock.patch('base.helper.requests.post', return_value=said(run=['delete my account'])):
            self.assertFalse(helper.answer(self.user, ask).get('outside'))
