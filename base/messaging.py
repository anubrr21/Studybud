import secrets

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Count, F, Max, Q
from django.utils import timezone

from . import push as pushes
from .models import Chat, ChatMessage, ChatParticipant, User
from .reports import spell

PAGE = 50
MAX_MEMBERS = 256
GONE = 'This message was deleted'


class Refused(Exception):
    pass


def push(user_ids, **payload):
    send = async_to_sync(get_channel_layer().group_send)
    for uid in set(user_ids):
        send(f'user_{uid}', {'type': 'event', 'payload': payload})


def push_live(**payload):
    async_to_sync(get_channel_layer().group_send)('live', {'type': 'event', 'payload': payload})


def membership(user, chat_id):
    info = ChatParticipant.objects.select_related('chat').filter(
        chat_id=chat_id, user=user, chat__participants=user).first()
    if info:
        return info
    chat = Chat.objects.filter(id=chat_id, participants=user).first()
    if not chat:
        raise Refused('You are not in this chat.')
    return ChatParticipant.objects.get_or_create(chat=chat, user=user)[0]


def member_ids(chat_id):
    return list(Chat.participants.through.objects.filter(chat_id=chat_id).values_list('user_id', flat=True))


def reachable(user):
    return ChatMessage.objects.filter(
        chat__participants=user, id__in=ChatMessage.objects.filter(
            chat__participant_info__user=user, id__gt=F('chat__participant_info__from_id')).values('id'))


def visible(info):
    return ChatMessage.objects.filter(chat_id=info.chat_id, id__gt=info.from_id).exclude(hidden_for=info.user_id)


def summary(m):
    if m.deleted_for_everyone:
        return GONE
    if m.message_type == 'poll':
        return 'Poll: ' + m.data.get('q', '')
    if m.message_type == 'study':
        return f"Study together, {m.data.get('minutes')} min"
    if m.message_type == 'progress':
        return f"Progress: {spell(m.data.get('minutes', 0))}, {m.data.get('label', '').lower()}"
    if (m.file_type or '').startswith('video/'):
        return m.content or 'Video'
    return {'image': 'Photo', 'file': m.file_name or 'File', 'voice': 'Voice message'}.get(m.message_type, m.content)


def message_json(m, starred=()):
    gone, up = m.deleted_for_everyone, m.parent_message
    return {
        'id': m.id, 'chat': m.chat_id, 'uid': m.sender_id, 'kind': m.message_type,
        'body': '' if gone else m.content, 'at': int(m.created.timestamp() * 1000), 'gone': gone,
        'edited': m.is_edited, 'react': {} if gone else m.reactions, 'pinned': m.is_pinned and not gone,
        'star': m.id in starred, 'fwd': m.forwarded, 'data': {} if gone else m.data,
        'file': None if gone or not m.file else {'name': m.file_name, 'size': m.file_size, 'type': m.file_type},
        'parent': up and {'id': up.id, 'uid': up.sender_id, 'text': summary(up)[:120]},
    }


def unread_counts(user):
    rows = (ChatMessage.objects
            .filter(chat__participant_info__user=user, id__gt=F('chat__participant_info__read_id'),
                    deleted_for_everyone=False)
            .exclude(sender=user).exclude(message_type='system').exclude(hidden_for=user)
            .values('chat').annotate(n=Count('id', distinct=True)))
    return {r['chat']: r['n'] for r in rows}


def chat_rows(user, only=None):
    chats = Chat.objects.filter(participants=user).prefetch_related('participants', 'admins')
    if only:
        chats = chats.filter(id=only)
    chats = list(chats)
    infos = {}
    for i in ChatParticipant.objects.filter(chat__in=chats):
        infos[i.chat_id, i.user_id] = i
    for chat in chats:
        if (chat.id, user.id) not in infos:
            infos[chat.id, user.id] = ChatParticipant.objects.get_or_create(chat=chat, user=user)[0]
    last_ids = (ChatMessage.objects
                .filter(chat__in=chats, chat__participant_info__user=user,
                        id__gt=F('chat__participant_info__from_id'))
                .exclude(hidden_for=user).values('chat').annotate(last=Max('id')).values_list('last', flat=True))
    last = {m.chat_id: m for m in ChatMessage.objects.filter(id__in=list(last_ids)).select_related('parent_message')}
    unread, people, rows = unread_counts(user), {}, []
    for chat in chats:
        mine, admins = infos[chat.id, user.id], {a.id for a in chat.admins.all()}
        members = []
        for p in chat.participants.all():
            people[p.id] = person_json(p)
            info = infos.get((chat.id, p.id))
            members.append({'id': p.id, 'admin': p.id in admins,
                            'read': info.read_id if info else 0, 'got': info.got_id if info else 0})
        m = last.get(chat.id)
        rows.append({
            'id': chat.id, 'group': chat.is_group, 'name': chat.name, 'about': chat.about,
            'other': next((x['id'] for x in members if x['id'] != user.id), None) if not chat.is_group else None,
            'members': members, 'last': m and message_json(m), 'unread': unread.get(chat.id, 0),
            'pinned': mine.pinned, 'muted': mine.muted, 'archived': mine.archived,
            'at': int((m.created if m else chat.created).timestamp() * 1000),
        })
    rows.sort(key=lambda r: -r['at'])
    return {'chats': rows, 'people': people}


def person_json(user):
    return {'name': user.username or 'Someone', 'face': user.avatar_url,
            'seen': int(user.last_seen.timestamp() * 1000) if user.last_seen else None}


def history(user, chat_id, before=None, since=None):
    info = membership(user, chat_id)
    found = visible(info).select_related('parent_message')
    if before:
        found = found.filter(id__lt=before)
    size = max(PAGE, min(2000, found.filter(id__gte=since).count() + 15)) if since else PAGE
    page = list(found.order_by('-id')[:size + 1])
    more, page = len(page) > size, page[:size][::-1]
    stars = set(user.starred_messages.filter(chat_id=chat_id).values_list('id', flat=True))
    writers = User.objects.filter(id__in={m.sender_id for m in page}).exclude(personal_chats=chat_id)
    return {'messages': [message_json(m, stars) for m in page], 'more': more,
            'people': {u.id: person_json(u) for u in writers}}


def extras(user, chat_id):
    info = membership(user, chat_id)
    found = visible(info).filter(deleted_for_everyone=False).select_related('parent_message').order_by('-id')
    return {
        'pinned': [message_json(m) for m in found.filter(is_pinned=True)[:20]],
        'starred': [message_json(m) for m in found.filter(starred_by=user)[:50]],
        'media': [message_json(m) for m in found.filter(message_type='image')[:60]],
        'files': [message_json(m) for m in found.filter(message_type='file')[:40]],
        'invite': info.chat.invite if info.chat.is_group and info.chat.admins.filter(id=user.id).exists() else '',
        'theme': info.chat.theme_id,
    }


def send(user, chat_id, body='', kind='text', parent=None, key=None, data=None, forwarded=False, wait=True, **file):
    info = membership(user, chat_id)
    body = str(body or '').strip()[:4000]
    if kind == 'text' and not body:
        raise Refused('Write something first.')
    up = ChatMessage.objects.filter(id=parent, chat_id=chat_id).first() if parent else None
    m = ChatMessage.objects.create(chat_id=chat_id, sender=user, content=body, message_type=kind, parent_message=up,
                                   data=data or {}, forwarded=forwarded, **file)
    Chat.objects.filter(id=chat_id).update(updated=timezone.now())
    ChatParticipant.objects.filter(id=info.id).update(read_id=m.id, got_id=m.id)
    ChatParticipant.objects.filter(chat_id=chat_id, archived=True, muted=False).update(archived=False)
    muted = set(ChatParticipant.objects.filter(chat_id=chat_id, muted=True).values_list('user_id', flat=True))
    everyone, packed = set(member_ids(chat_id)), message_json(m)
    for people, quiet in ((everyone - muted, False), (everyone & muted, True)):
        push(people, t='msg', m=packed, key=key, who=user.username, muted=quiet,
             group=info.chat.name if info.chat.is_group else '')
    if kind != 'system':
        title, text = user.username, summary(m)
        if kind == 'study':
            title, text = f'{user.username} saved you a seat 🪑', f"{m.data.get('minutes')} minutes of focus, together. Join in?"
        elif info.chat.is_group:
            text = f'{user.username}: {text}'
        if info.chat.is_group and kind != 'study':
            title = info.chat.name
        pushes.notify(everyone - muted - {user.id}, 'chats', title, text, f'/chat/{chat_id}/', topic=f'chat-{chat_id}',
                      hidden='New message', wait=wait)
    return m


def note(user, chat, text):
    return send(user, chat.id, text, kind='system')


def send_poll(user, chat_id, question, options, many=False):
    question = str(question or '').strip()[:200]
    options = [o for o in (str(x).strip()[:100] for x in options or []) if o][:10]
    if not question or len(set(options)) < 2:
        raise Refused('A poll needs a question and at least two different choices.')
    return send(user, chat_id, question, kind='poll', data={
        'q': question, 'options': list(dict.fromkeys(options)), 'votes': {}, 'many': bool(many)})


def study_together(user, chat_id, minutes):
    minutes = max(5, min(180, int(minutes)))
    ends = int(timezone.now().timestamp() * 1000) + minutes * 60000
    return send(user, chat_id, kind='study', data={'minutes': minutes, 'ends': ends}, wait=False)


def send_progress(user, chat_id, card, words=''):
    return send(user, chat_id, str(words or '')[:500], kind='progress', data=card, wait=False)


def forward(user, message_id, chat_ids):
    m = reachable(user).filter(id=message_id, deleted_for_everyone=False).first()
    if not m:
        raise Refused('That message was deleted.')
    if m.message_type in ('system', 'poll', 'study', 'progress'):
        raise Refused('That cannot be forwarded.')
    for chat_id in chat_ids[:5]:
        extra = {'file': m.file.name, 'file_name': m.file_name, 'file_size': m.file_size,
                 'file_type': m.file_type} if m.file else {}
        send(user, chat_id, m.content, kind=m.message_type, data=m.data, forwarded=True, **extra)


def _message(user, message_id, own=False):
    m = reachable(user).select_related('parent_message').filter(
        id=message_id, deleted_for_everyone=False).first()
    if not m or (own and m.sender_id != user.id):
        raise Refused('You cannot change that message.')
    return m


def _changed(m):
    push(member_ids(m.chat_id), t='change', m=message_json(m))


def react(user, message_id, emoji):
    emoji = str(emoji or '')
    if not emoji or len(emoji) > 8:
        raise Refused('Pick a reaction.')
    with transaction.atomic():
        m = _message(user, message_id)
        already = user.username in m.reactions.get(emoji, [])
        left = {e: [n for n in names if n != user.username] for e, names in m.reactions.items()}
        if not already:
            left.setdefault(emoji, []).append(user.username)
        m.reactions = {e: names for e, names in left.items() if names}
        ChatMessage.objects.filter(id=m.id).update(reactions=m.reactions)
    _changed(m)


def vote(user, message_id, choice):
    with transaction.atomic():
        m = _message(user, message_id)
        if m.message_type != 'poll' or not isinstance(choice, int) or not 0 <= choice < len(m.data['options']):
            raise Refused('That is not one of the choices.')
        votes, me = m.data['votes'], str(user.id)
        mine = votes.get(me, [])
        if choice in mine:
            mine = [c for c in mine if c != choice]
        else:
            mine = mine + [choice] if m.data.get('many') else [choice]
        votes[me] = mine
        if not mine:
            votes.pop(me)
        ChatMessage.objects.filter(id=m.id).update(data=m.data)
    _changed(m)


def edit(user, message_id, body):
    m, body = _message(user, message_id, own=True), str(body or '').strip()[:4000]
    if m.message_type != 'text' or not body:
        raise Refused('Only text messages can be edited.')
    m.content, m.is_edited = body, True
    ChatMessage.objects.filter(id=m.id).update(content=body, is_edited=True)
    _changed(m)


def delete(user, message_id, everyone=False):
    if everyone:
        m = _message(user, message_id, own=True)
        m.deleted_for_everyone, m.is_pinned = True, False
        ChatMessage.objects.filter(id=m.id).update(
            deleted_for_everyone=True, is_pinned=False, deleted_at=timezone.now(), content='', reactions={}, data={})
        if m.file and not ChatMessage.objects.filter(file=m.file.name, deleted_for_everyone=False).exists():
            m.file.delete(save=False)
        _changed(m)
        return
    m = reachable(user).filter(id=message_id).first()
    if m:
        m.hidden_for.add(user)
        push([user.id], t='hide', chat=m.chat_id, id=m.id)


def pin(user, message_id):
    m = _message(user, message_id)
    m.is_pinned = not m.is_pinned
    ChatMessage.objects.filter(id=m.id).update(
        is_pinned=m.is_pinned, pinned_at=timezone.now() if m.is_pinned else None)
    _changed(m)


def star(user, message_id):
    m = _message(user, message_id)
    on = not m.starred_by.filter(id=user.id).exists()
    (m.starred_by.add if on else m.starred_by.remove)(user)
    push([user.id], t='star', chat=m.chat_id, id=m.id, on=on)


def receipt(user, chat_id, read=False):
    info = membership(user, chat_id)
    newest = ChatMessage.objects.filter(chat_id=chat_id).aggregate(n=Max('id'))['n'] or 0
    if info.got_id >= newest and (not read or info.read_id >= newest):
        return
    info.got_id = max(info.got_id, newest)
    if read:
        info.read_id = max(info.read_id, newest)
    ChatParticipant.objects.filter(id=info.id).update(got_id=info.got_id, read_id=info.read_id)
    push(member_ids(chat_id), t='tick', chat=chat_id, user=user.id, got=info.got_id, read=info.read_id)


def receipt_all(user):
    for chat_id in Chat.objects.filter(participants=user).values_list('id', flat=True):
        receipt(user, chat_id)


def contacts(user_id):
    return list(User.objects.filter(personal_chats__participants=user_id).exclude(id=user_id)
                .distinct().values_list('id', flat=True))


def direct_chat(user, other):
    chat = Chat.objects.filter(is_group=False, participants=user).filter(participants=other).first()
    if not chat:
        chat = Chat.objects.create()
        chat.participants.add(user, other)
        for u in (user, other):
            ChatParticipant.objects.get_or_create(chat=chat, user=u)
    return chat


def refresh(chat_id, user_ids=None):
    push(user_ids or member_ids(chat_id), t='chat', chat=chat_id)


def create_group(user, name, people, about=''):
    name = str(name or '').strip()[:80]
    if not name:
        raise Refused('Give the group a name.')
    others = list(User.objects.filter(id__in=people).exclude(id=user.id)[:MAX_MEMBERS - 1])
    if not others:
        raise Refused('Add at least one person.')
    chat = Chat.objects.create(is_group=True, name=name, about=str(about or '').strip()[:300],
                               invite=secrets.token_urlsafe(16))
    chat.participants.add(user, *others)
    chat.admins.add(user)
    ChatParticipant.objects.bulk_create([ChatParticipant(chat=chat, user=u) for u in [user, *others]])
    refresh(chat.id)
    note(user, chat, f'{user.username} created the group')
    return chat


def _group(user, chat_id, admin=True):
    chat = membership(user, chat_id).chat
    if not chat.is_group or (admin and not chat.admins.filter(id=user.id).exists()):
        raise Refused('Only group admins can do that.')
    return chat


def add_people(chat, users):
    newest = chat.messages.aggregate(n=Max('id'))['n'] or 0
    for u in users:
        chat.participants.add(u)
        ChatParticipant.objects.update_or_create(chat=chat, user=u, defaults={
            'from_id': newest, 'read_id': newest, 'got_id': newest, 'archived': False})


def group_action(user, chat_id, action, person=None, people=(), name='', about=''):
    if action == 'leave':
        chat = _group(user, chat_id, admin=False)
        note(user, chat, f'{user.username} left')
        return _remove(chat, user)
    chat = _group(user, chat_id)
    if action == 'edit':
        name = str(name or '').strip()[:80]
        if not name:
            raise Refused('Give the group a name.')
        renamed = name != chat.name
        chat.name, chat.about = name, str(about or '').strip()[:300]
        chat.save(update_fields=['name', 'about'])
        if renamed:
            note(user, chat, f'{user.username} named the group "{name}"')
    elif action == 'add':
        users = list(User.objects.filter(id__in=people).exclude(personal_chats=chat))
        if chat.participants.count() + len(users) > MAX_MEMBERS:
            raise Refused(f'A group can have up to {MAX_MEMBERS} people.')
        if users:
            add_people(chat, users)
            note(user, chat, f'{user.username} added {", ".join(u.username or "someone" for u in users)}')
    elif action == 'link':
        chat.invite = secrets.token_urlsafe(16)
        chat.save(update_fields=['invite'])
    elif action in ('remove', 'admin'):
        target = chat.participants.filter(id=person).exclude(id=user.id).first()
        if not target:
            raise Refused('That person is not in the group.')
        if action == 'remove':
            note(user, chat, f'{user.username} removed {target.username}')
            return _remove(chat, target)
        is_admin = chat.admins.filter(id=target.id).exists()
        (chat.admins.remove if is_admin else chat.admins.add)(target)
    else:
        raise Refused('Unknown action.')
    refresh(chat.id)


def _remove(chat, person):
    chat.participants.remove(person)
    chat.admins.remove(person)
    ChatParticipant.objects.filter(chat=chat, user=person).delete()
    push([person.id], t='left', chat=chat.id)
    first = chat.participants.order_by('id').first()
    if not first:
        chat.delete()
        return
    if not chat.admins.exists():
        chat.admins.add(first)
    refresh(chat.id)


def join(user, token):
    chat = Chat.objects.filter(is_group=True, invite=token).exclude(invite='').first()
    if not chat:
        raise Refused('This invite link no longer works.')
    if not chat.participants.filter(id=user.id).exists():
        if chat.participants.count() >= MAX_MEMBERS:
            raise Refused('This group is full.')
        add_people(chat, [user])
        note(user, chat, f'{user.username} joined with the invite link')
        refresh(chat.id)
    return chat


def settings(user, chat_id, wanted):
    info = membership(user, chat_id)
    for field in ('pinned', 'muted', 'archived'):
        if field in wanted:
            setattr(info, field, wanted[field] == 'true')
    if wanted.get('clear'):
        info.from_id = info.chat.messages.aggregate(n=Max('id'))['n'] or 0
        info.read_id = info.got_id = max(info.read_id, info.from_id)
    if wanted.get('unread'):
        last = visible(info).exclude(sender=user).exclude(message_type='system').order_by('-id').first()
        if last:
            info.read_id = last.id - 1
    info.save()
    refresh(chat_id, [user.id])


def search(user, text, chat_id=None):
    found = (reachable(user)
             .filter(Q(content__icontains=text) | Q(file_name__icontains=text), deleted_for_everyone=False)
             .exclude(message_type='system').exclude(hidden_for=user)
             .select_related('parent_message').order_by('-id'))
    if chat_id:
        found = found.filter(chat_id=chat_id)
    found = found[:30]
    return [message_json(m) for m in found]
