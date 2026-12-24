import os
from functools import wraps

import requests
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.files.storage import default_storage
from django.db.models import Q
from django.conf import settings as conf
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from . import messaging
from .models import Chat, ChatMessage, ChatTheme, User


def api(view):
    @login_required
    @wraps(view)
    def inner(request, *args, **kwargs):
        try:
            return JsonResponse(view(request, *args, **kwargs) or {'success': True})
        except messaging.Refused as e:
            return JsonResponse({'error': str(e)}, status=400)
    return inner


@login_required
def chats(request, chat_id=None):
    if chat_id and not Chat.objects.filter(id=chat_id, participants=request.user).exists():
        return redirect('chats')
    from .views import ensure_default_themes
    ensure_default_themes()
    ChatTheme.objects.get_or_create(name='Default')
    return render(request, 'base/chats.html', {
        'max_upload': conf.MAX_UPLOAD, 'direct': hasattr(default_storage, 'upload_link'),
        'inbox': messaging.chat_rows(request.user), 'open_chat': chat_id,
        'themes': list(ChatTheme.objects.filter(
            Q(name='Default') | Q(is_public=True) | Q(created_by=request.user)).order_by('id').values(
            'id', 'name', 'background_color', 'message_bubble_user', 'message_bubble_other', 'text_color')),
    })


@login_required
def start_chat(request, user_id):
    other = get_object_or_404(User, id=user_id)
    if other == request.user:
        return redirect('user-profile', pk=user_id)
    return redirect('chat-detail', chat_id=messaging.direct_chat(request.user, other).id)


@login_required
def join_group(request, token):
    chat = Chat.objects.filter(is_group=True, invite=token).exclude(invite='').first()
    if chat and chat.participants.filter(id=request.user.id).exists():
        return redirect('chat-detail', chat_id=chat.id)
    if request.method == 'POST':
        try:
            return redirect('chat-detail', chat_id=messaging.join(request.user, token).id)
        except messaging.Refused as e:
            messages.error(request, str(e))
            return redirect('chats')
    return render(request, 'base/join_group.html', {'chat': chat, 'count': chat.participants.count() if chat else 0})


@api
def row(request, chat_id):
    messaging.membership(request.user, chat_id)
    return messaging.chat_rows(request.user, only=chat_id)


@api
def history(request, chat_id):
    def number(name):
        value = request.GET.get(name, '')
        return int(value) if value.isdigit() else None
    return messaging.history(request.user, chat_id, before=number('before'), since=number('since'))


@api
def extras(request, chat_id):
    return messaging.extras(request.user, chat_id)


@api
def search(request):
    text = request.GET.get('q', '').strip()
    chat = request.GET.get('chat', '')
    return {'messages': messaging.search(request.user, text, int(chat) if chat.isdigit() else None)
            if len(text) > 1 else []}


@api
def unread(request):
    muted = set(request.user.chatparticipant_set.filter(
        Q(muted=True) | Q(archived=True)).values_list('chat_id', flat=True))
    return {'unread_chats_count': len(set(messaging.unread_counts(request.user)) - muted)}


@require_POST
@api
def create_group(request):
    chat = messaging.create_group(request.user, request.POST.get('name'),
                                  [p for p in request.POST.get('people', '').split(',') if p.isdigit()],
                                  request.POST.get('about', ''))
    return {'id': chat.id}


@require_POST
@api
def group(request, chat_id, action):
    post = request.POST
    messaging.group_action(request.user, chat_id, action, person=post.get('person') or None,
                           people=[p for p in post.get('people', '').split(',') if p.isdigit()],
                           name=post.get('name'), about=post.get('about'))


@require_POST
@api
def settings(request, chat_id):
    messaging.settings(request.user, chat_id, request.POST.dict())


@require_POST
@api
def theme(request, chat_id):
    chat = messaging.membership(request.user, chat_id).chat
    chat.theme = get_object_or_404(ChatTheme, id=request.POST.get('theme_id'))
    chat.save(update_fields=['theme'])
    messaging.push(messaging.member_ids(chat.id), t='theme', chat=chat.id, theme=chat.theme_id)


@require_POST
@api
def poll(request, chat_id):
    messaging.send_poll(request.user, chat_id, request.POST.get('question'),
                        request.POST.get('options', '').split('\n'), request.POST.get('many') == 'true')


@require_POST
@api
def forward(request, message_id):
    messaging.forward(request.user, message_id,
                      [int(c) for c in request.POST.get('chats', '').split(',') if c.isdigit()])


PICTURES = ('image/png', 'image/jpeg', 'image/gif', 'image/webp')
VIDEOS = ('video/mp4', 'video/webm', 'video/quicktime')
SOUNDS = ('audio/webm', 'audio/ogg', 'audio/mp4')


def _check_size(size):
    if size > conf.MAX_UPLOAD:
        raise messaging.Refused(f'Files can be up to {conf.MAX_UPLOAD // 1048576} MB.')


@require_POST
@api
def start_upload(request, chat_id):
    messaging.membership(request.user, chat_id)
    size = request.POST.get('size', '')
    name = request.POST.get('name', '').replace('\\', '/').rpartition('/')[2][:255] or 'file'
    if not size.isdigit() or not int(size):
        raise messaging.Refused('That file is empty. Choose another one.')
    _check_size(int(size))
    kind = request.POST.get('type', '').split(';')[0].lower()[:100]
    kind = kind if kind in PICTURES + VIDEOS + SOUNDS else 'application/octet-stream'
    stem, ext = os.path.splitext(name)
    path = default_storage.get_available_name(f'chat_files/{slugify(stem)[:40] or "file"}{ext.lower() if ext[1:].isalnum() and ext.isascii() else ""}')
    try:
        link = default_storage.upload_link(path, int(size), kind)
    except requests.RequestException:
        raise messaging.Refused('File storage is not answering. Try again in a moment.')
    return {**link, 'ticket': signing.dumps([request.user.id, chat_id, path, name, kind], salt='chat-upload')}


@require_POST
@api
def upload(request, chat_id):
    if ticket := request.POST.get('ticket'):
        try:
            who, where, file, name, kind = signing.loads(ticket, salt='chat-upload', max_age=2 * 3600)
        except signing.BadSignature:
            raise messaging.Refused('That took too long. Send the file again.')
        if (who, where) != (request.user.id, chat_id):
            raise messaging.Refused('Send the file again.')
        if sent := ChatMessage.objects.filter(chat_id=chat_id, sender=request.user, file=file).first():
            return {'success': True, 'id': sent.id, 'm': messaging.message_json(sent)}
        try:
            size = default_storage.size(file)
        except FileNotFoundError:
            raise messaging.Refused('The file did not arrive. Try again.')
    else:
        file = request.FILES.get('file')
        if not file:
            raise messaging.Refused('Choose a file first.')
        _check_size(file.size)
        name, size, kind = file.name[:255], file.size, (file.content_type or '').split(';')[0][:100]
    data = {}
    if request.POST.get('voice') and kind in SOUNDS:
        shown = 'voice'
        length = request.POST.get('seconds', '')
        peaks = [min(100, int(p)) for p in request.POST.get('peaks', '').split(',') if p.isdigit()][:48]
        data = {'seconds': min(900, int(length)) if length.isdigit() else 0, 'peaks': peaks}
    else:
        shown = 'image' if kind in PICTURES else 'file'
    m = messaging.send(request.user, chat_id, request.POST.get('caption', ''), kind=shown, data=data,
                       key=request.POST.get('key'), file=file, file_name=name, file_size=size, file_type=kind)
    return {'success': True, 'id': m.id, 'm': messaging.message_json(m)}


@login_required
def chat_file(request, message_id):
    message = get_object_or_404(messaging.reachable(request.user), id=message_id, deleted_for_everyone=False)
    if not message.file:
        raise Http404
    inline = message.file_type in PICTURES + VIDEOS + SOUNDS and 'download' not in request.GET
    if hasattr(message.file.storage, 'link'):
        response = redirect(message.file.storage.link(message.file.name, download=not inline))
        response['Cache-Control'] = 'private, max-age=1800'
        return response
    try:
        content = message.file.open('rb')
    except FileNotFoundError:
        raise Http404
    response = FileResponse(content, as_attachment=not inline, filename=message.file_name,
                            content_type=message.file_type if inline else 'application/octet-stream')
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, max-age=86400'
    return response
