from django.shortcuts import render,redirect
from django.http import FileResponse, Http404, HttpResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q,Count,Max
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.contrib.sites.shortcuts import get_current_site
from django.template.loader import render_to_string
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings
from .tokens import email_verification_token, generate_verification_code
from django.contrib.auth import authenticate,login,logout
from django.http import JsonResponse
from .models import Chat, ChatMessage, ChatTheme, ChatParticipant
from .models import Room,Topic,Message,User,Notification,Flashcard
from .forms import RoomForm,UserForm,MyUserCreationForm
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.shortcuts import render
from datetime import datetime,timedelta
from .models import StudyPlan, StudyResource, StudySession
from . import study
from django.urls import reverse
from django.db import models
import calendar
import os
import mimetypes
import subprocess
import sys
import json 
import requests
from PIL import Image
import io
from .emails import send_verification_email, send_password_reset_email
from django.contrib.auth.views import PasswordResetView


def send_push_notification(user_id, title, message, url=None, notification_type=None, sender_name=None):
    
    app_id = "9a9d316f-aaeb-4eca-95ee-c70a32e1b3d1"
    rest_api_key = os.environ.get('ONESIGNAL_REST_API_KEY')
    
    if not rest_api_key:
        print("❌ ONESIGNAL_REST_API_KEY not set in environment")
        return None
    
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Basic {rest_api_key}"
    }
    
    payload = {
        "app_id": app_id,
        "include_external_user_ids": [str(user_id)],
        "headings": {"en": title},
        "contents": {"en": message},
        "chrome_web_icon": settings.SITE_URL + "/static/images/logo.svg",
        "firefox_icon": settings.SITE_URL + "/static/images/logo.svg",
    }
    
    if url:
        payload["url"] = url
    else:
        payload["url"] = settings.SITE_URL + "/notifications/"
    
    payload["data"] = {
        "type": notification_type,
        "sender": sender_name,
        "timestamp": str(timezone.now())
    }
    
    payload["small_icon"] = "ic_stat_onesignal_default"
    
    try:
        response = requests.post(
            "https://onesignal.com/api/v1/notifications",
            headers=headers,
            data=json.dumps(payload)
        )
        result = response.json()
        print(f"✅ Push notification sent: {result}")
        return result
    except Exception as e:
        print(f"❌ Push notification error: {e}")
        return None


def loginPage(request):
    page = 'login'
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        login_input = request.POST.get('email', '').lower().strip()
        password = request.POST.get('password', '')

        if not login_input or not password:
            messages.error(request, 'Please fill in all fields')
            return render(request, 'base/login_register.html', {'page': page})

        try:
            if '@' in login_input:
                user = User.objects.get(email=login_input)
            else:
                user = User.objects.get(username=login_input)
        except User.DoesNotExist:
            messages.error(request, 'This username/email is not registered')
            return render(request, 'base/login_register.html', {'page': page})

        if not user.email_verified:
            messages.error(request, 'Please verify your email first. Check your inbox for the verification code.')
            return redirect('verify-email', user_id=user.id)

        user = authenticate(request, email=user.email, password=password)

        if user is not None:
            login(request, user)
            request.session['welcome_message'] = f'Welcome back, {user.username}!'
            request.session['welcome_type'] = 'returning'
            target = request.GET.get('next', '')
            if url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
                return redirect(target)
            return redirect('home')
        else:
            messages.error(request, 'Incorrect password')
           
    return render(request, 'base/login_register.html', {'page': page})

def logoutUser(request):
     logout(request)
     return redirect('home')


def registerPage(request):
    page = 'register'
    form = MyUserCreationForm()

    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = MyUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.username = user.username.lower()
            user.email = user.email.lower()
            
            dummy_emails = [
                'anubrata@gmail.com',
                'ashtu@gmail.com', 
                'annnnyyz@gmail.com',
                'anuyz@gmail.com',
            ]
            
            if user.email in dummy_emails:
                user.email_verified = True
                user.email_verification_token = None
                user.save()
                login(request, user)
                request.session['welcome_message'] = f'Welcome, {user.username}!'
                request.session['welcome_type'] = 'new'
                return redirect('home')
            else:
                user.email_verified = False
                user.save()
                
                verification_code = generate_verification_code()
                user.email_verification_token = verification_code
                user.save()
                
                current_site = get_current_site(request)
                site_url = f"{request.scheme}://{current_site.domain}"
                
                result = send_verification_email(user, verification_code, site_url)
                
                if result['success']:
                    messages.success(request, 'Account created! Please check your email for verification code.')
                else:
                    messages.warning(request, 'Account created but verification email could not be sent. You can request a new code.')
                
                return redirect('verify-email', user_id=user.id)
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{error}')
    
    context = {'form': form, 'page': page}
    return render(request, 'base/login_register.html', context)

def verify_email(request, user_id):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, 'Invalid user')
        return redirect('login')
    
    if user.email_verified:
        messages.success(request, 'Your email is already verified!')
        return redirect('home')
    
    if request.method == 'POST':
        entered_code = ''.join(c for c in request.POST.get('verification_code', '') if c.isdigit())
        
        if entered_code and entered_code == user.email_verification_token:
            user.email_verified = True
            user.email_verification_token = None
            user.save()
            
            login(request, user)
            messages.success(request, 'Email verified successfully!')
            return redirect('home')
        else:
            messages.error(request, 'Invalid verification code')
    
    return render(request, 'base/verify_email.html', {'user_id': user_id})


def resend_verification(request, user_id):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, 'Invalid user')
        return redirect('login')
    
    verification_code = generate_verification_code()
    user.email_verification_token = verification_code
    user.save()
    
    result = send_verification_email(user, verification_code)
    
    if result['success']:
        messages.success(request, 'Verification code resent! Please check your email.')
    else:
        messages.error(request, 'Failed to send verification code. Please try again.')
    
    return redirect('verify-email', user_id=user_id)


class CustomPasswordResetView(PasswordResetView):
    template_name = 'base/password_reset.html'
    email_template_name = 'base/password_reset_email.html'
    subject_template_name = 'base/password_reset_subject.txt'
    
    def form_valid(self, form):
        email = form.cleaned_data['email']
        users = User.objects.filter(email=email)
        
        if users.exists():
            user = users.first()
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = self.token_generator.make_token(user)
            reset_link = f"{self.request.scheme}://{get_current_site(self.request).domain}/password-reset-confirm/{uid}/{token}/"

            current_site = get_current_site(self.request)
            site_url = f"{self.request.scheme}://{current_site.domain}"
            
            send_password_reset_email(user, reset_link, site_url)
            
        return redirect('password_reset_done')


def home(request):
    q = (request.GET.get('q') or '').strip()
    rooms = Room.objects.select_related('host', 'topic').annotate(
        people=Count('participants', distinct=True), last_message=Max('message__created'),
    ).annotate(active=Coalesce('last_message', 'created'))
    campus = list(rooms.order_by('-active')[:24])
    lit_since = timezone.now() - timedelta(hours=24)
    for r in campus:
        r.lit = r.active > lit_since
    if q:
        rooms = rooms.filter(
            Q(topic__name__icontains=q) | Q(name__icontains=q) | Q(description__icontains=q))
    context = {
        'q': q,
        'rooms': rooms.order_by('-active')[:20 if q else 6],
        'campus': campus,
        'dark_windows': range(max(0, 24 - len(campus))),
        'lit_count': sum(r.lit for r in campus),
        'topics': Topic.objects.annotate(rooms=Count('room')).order_by('-rooms', 'name')[:6],
        'topic_total': Topic.objects.count(),
        'room_count': Room.objects.count(),
        'room_messages': Message.objects.select_related('user', 'room').order_by('-created')[:6],
        'welcome_message': request.session.pop('welcome_message', None),
        'welcome_type': request.session.pop('welcome_type', None),
    }
    if request.user.is_authenticated:
        now = timezone.localtime()
        context.update({
            'suggested_users': User.objects.exclude(
                id__in=request.user.following.values('id')).exclude(
                    id=request.user.id).filter(username__gt='')[:4],
            'stats': _study_stats(request.user),
            'today_plans': StudyPlan.objects.filter(
                user=request.user, start_date__date=now.date()).order_by('start_date')[:4],
            'cards_due': Flashcard.objects.filter(deck__user=request.user, due__lte=now).count(),
            'daypart': ('Still up' if now.hour < 4 else 'Good morning' if now.hour < 12
                        else 'Good afternoon' if now.hour < 17 else 'Good evening'),
        })
    return render(request, 'base/home.html', context)


@login_required(login_url='login')
def room(request, pk):
    room = get_object_or_404(Room.objects.select_related('host', 'topic'), id=pk)
    room_messages = (room.message_set.select_related('user', 'parent_message__user')
                     .order_by('created'))
    participants = room.participants.all()

    if request.method == 'POST':
        body = request.POST.get('body')

        if body:
            message = Message.objects.create(
                user=request.user,
                room=room,
                body=body
            )

            if room.host != request.user:
                Notification.objects.create(
                    user=room.host,
                    sender=request.user,
                    room=room,
                    type='comment'
                )
                
                send_push_notification(
                    user_id=room.host.id,
                    title=f"💬 New comment in {room.name}",
                    message=f"@{request.user.username} commented: {body[:50]}...",
                    url=f"/room/{room.id}/",
                    notification_type='comment',
                    sender_name=request.user.username
                )
                
                participants_to_notify = room.participants.exclude(id=request.user.id).exclude(id=room.host.id)
                for participant in participants_to_notify:
                    Notification.objects.create(
                        user=participant,
                        sender=request.user,
                        room=room,
                        type='comment'
                    )
                    send_push_notification(
                        user_id=participant.id,
                        title=f"💬 New comment in {room.name}",
                        message=f"@{request.user.username} commented: {body[:50]}...",
                        url=f"/room/{room.id}/",
                        notification_type='comment',
                        sender_name=request.user.username
                    )

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    "id": message.id,
                    "username": message.user.username,
                    "user_id": message.user.id,
                    "avatar": message.user.avatar_url,
                    "body": message.body
                })

        return redirect('room', pk=room.id)

    context = {
        'room': room,
        'participants': participants,
        'history': [{
            'id': m.id, 'uid': m.user_id, 'name': m.user.username, 'body': m.body,
            'at': int(m.created.timestamp()), 'pinned': m.is_pinned,
            'parent': {'id': m.parent_message.id, 'username': m.parent_message.user.username,
                       'body': m.parent_message.body[:80]} if m.parent_message else None,
        } for m in room_messages],
        'faces': {m.user_id: m.user.avatar_url for m in room_messages},
        'reactions': {m.id: m.reactions for m in room_messages if m.reactions},
        'focus': {
            'ends': room.focus_ends.isoformat(),
            'minutes': room.focus_minutes,
            'by': room.focus_by.username if room.focus_by else '',
            'by_id': room.focus_by_id,
        } if room.focus_ends and room.focus_ends > timezone.now() else None,
    }

    return render(request, 'base/room.html', context)


def userProfile(request, pk):
    user = get_object_or_404(User, id=pk)
    data = study.collect(user)
    best = study.longest_streak(data['by_day'])
    mutual_followers = []
    if request.user.is_authenticated and request.user != user:
        mutual_followers = user.followers.filter(
            id__in=request.user.following.values_list('id', flat=True))

    context = {
        'user': user,
        'rooms': user.room_set.select_related('host', 'topic').annotate(
            people=Count('participants', distinct=True)),
        'room_messages': user.message_set.select_related('user', 'room').order_by('-created')[:6],
        'mutual_followers': mutual_followers,
        'is_following': request.user.is_authenticated and user.followers.filter(id=request.user.id).exists(),
        'total_study_hours': round(data['total_minutes'] / 60, 1),
        'completed_plans': data['plans_done'],
        'current_streak': study.streak(data['by_day']),
        'level': study.level_for(data['xp']),
        'badges': [b for b in study.badges(user, data, best) if b['earned']],
        'heatmap': study.heatmap(data['by_day'], 20),
    }
    return render(request, 'base/profile.html', context)


@login_required(login_url='login')
def updateUser(request):
    user = request.user
    form = UserForm(instance=user)
    if request.method == 'POST':
        form = UserForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile saved.')
            return redirect('user-profile', pk=user.id)
    return render(request, 'base/update-user.html', {'form': form})


@login_required(login_url='login')
def createRoom(request):
    form = RoomForm()
    topics = Topic.objects.all()
    if request.method == 'POST':
        topic_name = request.POST.get('topic')
        topic, created = Topic.objects.get_or_create(name=topic_name)
        room = Room.objects.create(
            host=request.user,
            topic=topic,
            name=request.POST.get('name'),
            description=request.POST.get('description')
        )
        room.participants.add(request.user)
        return redirect('room', pk=room.id)

    context = {'form': form, 'topics': topics, 'topic_value': request.GET.get('topic', '')}
    return render(request, 'base/room_form.html', context)


@login_required(login_url='login')
def updateRoom(request, pk):
    room = Room.objects.get(id=pk)
    form = RoomForm(instance=room)
    topics = Topic.objects.all()
    if request.user != room.host:
        return HttpResponse('You are not allowed here!!')
    if request.method == 'POST':
        topic_name = request.POST.get('topic')
        topic, created = Topic.objects.get_or_create(name=topic_name)
        room.name = request.POST.get('name')
        room.topic = topic
        room.description = request.POST.get('description')
        room.save()
        return redirect('room', pk=room.id)
    context = {'form': form, 'topics': topics, 'room': room,
               'topic_value': room.topic.name if room.topic else ''}
    return render(request, 'base/room_form.html', context)


@login_required(login_url='login')
def deleteRoom(request, pk):
    room = Room.objects.get(id=pk)
    if request.user != room.host:
        return HttpResponse('You are not allowed here!!')
    if request.method == 'POST':
        room.delete()
        return redirect('home')
    return render(request, 'base/delete.html', {'obj': room})


@login_required(login_url='login')
def deleteMessage(request, pk):
    message = Message.objects.get(id=pk)
    if request.user != message.user:
        return HttpResponse('You are not allowed here!!')
    if request.method == 'POST':
        room_id = message.room_id
        message.delete()
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        return redirect('room', pk=room_id)
    return render(request, 'base/delete.html', {'obj': message})


def topicsPage(request):
    q = request.GET.get('q') if request.GET.get('q') != None else ''
    topics = Topic.objects.filter(name__icontains=q).annotate(rooms=Count('room')).order_by('-rooms', 'name')
    return render(request, 'base/topics.html', {'topics': topics, 'q': q})


def activityPage(request):
    q = request.GET.get('q') if request.GET.get('q') else ''
    room_messages = Message.objects.filter(
        Q(user__username__icontains=q) |
        Q(room__name__icontains=q) |
        Q(body__icontains=q)
    ).select_related('user', 'room', 'room__topic').order_by('-created')
    
    unique_users = room_messages.order_by().values('user').distinct().count()
    room_messages = room_messages[:200]
    
    return render(request, 'base/activity.html', {
        'room_messages': room_messages,
        'search_query': q,
        'unique_users': unique_users,
    })


def all_rooms(request):
    rooms = Room.objects.select_related('host', 'topic').annotate(
        people=Count('participants', distinct=True), hearts=Count('likes', distinct=True))
    return render(request, 'base/all_rooms.html', {
        'rooms': rooms,
        'topics': Topic.objects.filter(room__isnull=False).distinct().order_by('name'),
        'room_count': rooms.count(),
        'search_query': request.GET.get('q') or '',
    })


@login_required(login_url='login')
def toggle_like(request, pk):
    room = Room.objects.get(id=pk)
    if request.user in room.likes.all():
        room.likes.remove(request.user)
        liked = False
    else:
        room.likes.add(request.user)
        liked = True
        if room.host != request.user:
            Notification.objects.create(
                user=room.host,
                sender=request.user,
                room=room,
                type='like'
            )
            
            send_push_notification(
                user_id=room.host.id,
                title=f"❤️ {request.user.username} liked your room",
                message=f"@{request.user.username} liked '{room.name}'",
                url=f"/room/{room.id}/",
                notification_type='like',
                sender_name=request.user.username
            )
    return JsonResponse({
        "liked": liked,
        "total_likes": room.likes.count()
    })


@login_required
def notifications(request):
    notifications = list(request.user.notifications.select_related('sender', 'room', 'message'))
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return render(request, 'base/notifications.html', {
        'notifications': notifications
    })


@login_required(login_url='login')
def mark_notifications_read(request):
    request.user.notifications.update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required(login_url='login')
def toggle_follow(request, pk):
    target_user = User.objects.get(id=pk)
    if request.user == target_user:
        return JsonResponse({"error": "You cannot follow yourself"}, status=400)
    if request.user in target_user.followers.all():
        target_user.followers.remove(request.user)
        following = False
    else:
        target_user.followers.add(request.user)
        following = True
        
        Notification.objects.create(
            user=target_user,
            sender=request.user,
            type='follow'
        )
        
        send_push_notification(
            user_id=target_user.id,
            title=f"@{request.user.username} followed you",
            message=f"{request.user.username} started following you",
            url=f"/profile/{request.user.id}/",
            notification_type='follow',
            sender_name=request.user.username
        )
    return JsonResponse({
        "following": following,
        "followers_count": target_user.followers.count()
    })


def profile_followers(request, pk):
    user = User.objects.get(id=pk)
    followers = user.followers.all()
    data = [
        {
            "id": u.id,
            "username": u.username,
            "avatar": u.avatar_url
        }
        for u in followers
    ]
    return JsonResponse({"users": data})


def profile_following(request, pk):
    user = User.objects.get(id=pk)
    following = user.following.all()
    data = [
        {
            "id": u.id,
            "username": u.username,
            "avatar": u.avatar_url
        }
        for u in following
    ]
    return JsonResponse({"users": data})


@login_required(login_url='login')
def edit_message(request, pk):
    message = Message.objects.get(id=pk)
    if request.user != message.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)
    if request.method == "POST":
        new_body = request.POST.get("body")
        if new_body:
            message.body = new_body
            message.save()
            return JsonResponse({
                "success": True,
                "body": message.body
            })
    return JsonResponse({"error": "Invalid request"}, status=400)


@login_required(login_url='login')
def delete_account(request):
    if request.method == "POST":
        password = request.POST.get("password")
        user = authenticate(
            request,
            email=request.user.email,
            password=password
        )
        if user is not None:
            request.user.delete()
            logout(request)
            return redirect('home')
        else:
            messages.error(request, "Incorrect password. Try again.")
    return render(request, 'base/delete_account.html')


@login_required
def pin_message(request, message_id):
    message = get_object_or_404(Message, id=message_id)
    room = message.room
    if request.user not in room.participants.all() and request.user != room.host:
        return redirect('home')
    pinned_count = Message.objects.filter(room=room, is_pinned=True).count()
    if pinned_count < 3:
        message.is_pinned = True
        message.pinned_at = timezone.now()
        message.pinned_by = request.user
        message.save()
        room.pinned_messages.add(message)
    return redirect('room', pk=room.id)


@login_required
def unpin_message(request, message_id):
    message = get_object_or_404(Message, id=message_id)
    room = message.room
    message.is_pinned = False
    message.pinned_at = None
    message.pinned_by = None
    message.save()
    room.pinned_messages.remove(message)
    return redirect('room', pk=room.id)


@login_required
def search_users(request):
    query = request.GET.get('q', '')
    
    users = User.objects.filter(
        username__icontains=query
    ).exclude(id=request.user.id)[:20]
    
    data = {
        'users': [
            {
                'id': user.id,
                'username': user.username,
                'avatar': user.avatar_url
            }
            for user in users
        ]
    }
    return JsonResponse(data)


def ensure_default_themes():
    default_themes = [
        {
            'name': 'StudyBud Dark',
            'background_color': '#2d2d39',
            'message_bubble_user': '#71c6dd',
            'message_bubble_other': '#3f4156',
            'text_color': '#e5e5e5',
            'timestamp_color': '#b2bdbd',
            'is_public': True
        },
        
        {
            'name': 'Ocean Blue',
            'background_color': '#1e3c72',
            'message_bubble_user': '#00b4d8',
            'message_bubble_other': '#023e8a',
            'text_color': '#ffffff',
            'timestamp_color': '#caf0f8',
            'is_public': True
        },
        
        {
            'name': 'Sunset',
            'background_color': '#ff6b6b',
            'message_bubble_user': '#feca57',
            'message_bubble_other': '#ff9f4a',
            'text_color': '#2d3436',
            'timestamp_color': '#636e72',
            'is_public': True
        },
        
        {
            'name': 'Forest',
            'background_color': '#134e5e',
            'message_bubble_user': '#71c6dd',
            'message_bubble_other': '#0b3b4b',
            'text_color': '#e0f2fe',
            'timestamp_color': '#a5d8ff',
            'is_public': True
        },
        
        {
            'name': 'Midnight Purple',
            'background_color': '#2c0e37',
            'message_bubble_user': '#ff6f91',
            'message_bubble_other': '#4a1d5e',
            'text_color': '#ffd3e0',
            'timestamp_color': '#ffb3c6',
            'is_public': True
        },
        
        {
            'name': 'Cyberpunk',
            'background_color': '#0d0221',
            'message_bubble_user': '#00ff9f',
            'message_bubble_other': '#b829fd',
            'text_color': '#ffffff',
            'timestamp_color': '#c77dff',
            'is_public': True
        },
        
        {
            'name': 'Matrix',
            'background_color': '#0f0f0f',
            'message_bubble_user': '#00ff41',
            'message_bubble_other': '#008f11',
            'text_color': '#00ff41',
            'timestamp_color': '#008f11',
            'is_public': True
        },
        
        {
            'name': 'Royal',
            'background_color': '#1a237e',
            'message_bubble_user': '#ffd700',
            'message_bubble_other': '#0d47a1',
            'text_color': '#ffffff',
            'timestamp_color': '#c5cae9',
            'is_public': True
        },
        
        {
            'name': 'Northern Lights',
            'background_color': '#0a1929',
            'message_bubble_user': '#64ffda',
            'message_bubble_other': '#2979ff',
            'text_color': '#e3f2fd',
            'timestamp_color': '#80deea',
            'is_public': True
        },
        
        {
            'name': 'Galaxy',
            'background_color': '#0b0c2b',
            'message_bubble_user': '#9c4dca',
            'message_bubble_other': '#2d1b45',
            'text_color': '#ffffff',
            'timestamp_color': '#8b5cf6',
            'is_public': True
        }
    ]
    
    for theme_data in default_themes:
        ChatTheme.objects.get_or_create(
            name=theme_data['name'],
            defaults=theme_data
        )
def about_us(request):
    return render(request, 'base/about_us.html')

def privacy_policy(request):
    return render(request, 'base/privacy_policy.html')

def terms_of_service(request):
    return render(request, 'base/terms_of_service.html')

def help_center(request):
    return render(request, 'base/help_center.html')

@user_passes_test(lambda u: u.is_superuser)
def debug_brevo_api(request):
    import os
    import requests
    
    output = []
    output.append("<h1>🔍 Brevo API Debug</h1>")
    
    api_key = os.environ.get('BREVO_SMTP_KEY')
    
    output.append(f"<h2>Environment Variable:</h2>")
    output.append(f"<p>BREVO_SMTP_KEY: {'✅ Found' if api_key else '❌ NOT FOUND'}</p>")
    
    if api_key:
        output.append(f"<p>Length: {len(api_key)} characters</p>")
        output.append(f"<p>Starts with: {api_key[:20]}...</p>")
        output.append(f"<p>Ends with: ...{api_key[-10:]}</p>")
        output.append(f"<p>Format: {'✅ xsmtpsib prefix' if api_key.startswith('xsmtpsib') else '❌ wrong prefix'}</p>")
        
        output.append("<h2>Testing API Connection:</h2>")
        headers = {
            "api-key": api_key.strip(),
            "accept": "application/json"
        }
        
        try:
            response = requests.get(
                "https://api.brevo.com/v3/account",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                output.append("<p style='color:green'>✅ API key is VALID!</p>")
                data = response.json()
                output.append(f"<p>Account: {data.get('email', 'N/A')}</p>")
            else:
                output.append(f"<p style='color:red'>❌ API key INVALID! Status: {response.status_code}</p>")
                output.append(f"<p>Response: {response.text}</p>")
        except Exception as e:
            output.append(f"<p style='color:red'>❌ Error: {e}</p>")
    
    return HttpResponse(''.join(output))


def _lay_out(plans, day_start, day_end):
    group, group_end = [], 0

    def close():
        for p in group:
            p.lanes = max(q.lane for q in group) + 1

    for p in plans:
        start = timezone.localtime(p.start_date)
        p.top = start.hour * 60 + start.minute - day_start
        p.height = max(42, min(p.duration_minutes, day_end - day_start - p.top))
        if group and p.top >= group_end:
            close()
            group = []
        taken = {q.lane for q in group if q.top + q.height > p.top}
        p.lane = next(n for n in range(len(group) + 1) if n not in taken)
        group.append(p)
        group_end = max(group_end if len(group) > 1 else 0, p.top + p.height)
    if group:
        close()


@login_required
def study_planner(request):
    user = request.user
    today = timezone.localdate()

    def parse(value, fmt, fallback):
        try:
            return datetime.strptime(value or '', fmt).date()
        except ValueError:
            return fallback

    month = request.GET.get('month')
    if month and not request.GET.get('date'):
        current_date = parse(month, '%Y-%m', today)
        if (current_date.year, current_date.month) == (today.year, today.month):
            current_date = today
    else:
        current_date = parse(request.GET.get('date'), '%Y-%m-%d', today)

    now = timezone.now()
    StudyPlan.objects.filter(
        user=user, end_date__lt=now, status__in=['pending', 'in_progress']
    ).update(status='overdue')

    all_plans = StudyPlan.objects.filter(user=user)
    day_plans = list(all_plans.filter(start_date__date=current_date).order_by('start_date'))
    completed_count = sum(p.status == 'completed' for p in day_plans)

    first = current_date.replace(day=1)
    weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(first.year, first.month)
    by_day = {}
    for start, status in all_plans.filter(
        start_date__date__gte=weeks[0][0], start_date__date__lte=weeks[-1][-1]
    ).values_list('start_date', 'status'):
        by_day.setdefault(timezone.localtime(start).date(), []).append(status)
    calendar_days = [{
        'date': d,
        'day': d.day,
        'is_today': d == today,
        'other_month': d.month != first.month,
        'count': len(by_day.get(d, [])),
        'has_plans': d in by_day,
        'all_completed': d in by_day and all(s == 'completed' for s in by_day[d]),
    } for week in weeks for d in week]

    hours = [timezone.localtime(p.start_date).hour for p in day_plans]
    ends = [22] + [
        24 if timezone.localtime(p.end_date).date() > current_date
        else -(-(timezone.localtime(p.end_date).hour * 60 + timezone.localtime(p.end_date).minute) // 60)
        for p in day_plans]
    hour_range = range(min(hours + [8]), min(24, max(ends)))
    _lay_out(day_plans, hour_range[0] * 60, hour_range[-1] * 60 + 60)

    data = study.collect(user)
    week_start = today - timedelta(days=today.weekday())
    context = {
        'plans': day_plans,
        'plans_count': len(day_plans),
        'completed_count': completed_count,
        'progress': round(completed_count / len(day_plans) * 100) if day_plans else 0,
        'upcoming_plans': all_plans.filter(start_date__gt=now, status='pending').order_by('start_date')[:5],
        'overdue_plans': all_plans.filter(status='overdue').order_by('-end_date')[:6],
        'current_date': current_date,
        'is_today': current_date == today,
        'prev_date': current_date - timedelta(days=1),
        'next_date': current_date + timedelta(days=1),
        'prev_month': (first - timedelta(days=1)).strftime('%Y-%m'),
        'next_month': (first + timedelta(days=32)).strftime('%Y-%m'),
        'calendar_days': calendar_days,
        'hour_range': hour_range,
        'day_start': hour_range[0] * 60,
        'streak': study.streak(data['by_day']),
        'total_study_time': data['by_day'].get(today, 0),
        'week_study_time': sum(m for d, m in data['by_day'].items() if d >= week_start),
        'subjects': sorted({p.subject for p in day_plans}),
    }
    return render(request, 'base/study_planner.html', context)


PLAN_CHOICES = {
    'priorities': [(1, 'High'), (2, 'Medium'), (3, 'Low')],
    'reminders': [(0, 'Not needed'), (5, '5 minutes before'), (15, '15 minutes before'),
                  (30, '30 minutes before'), (60, '1 hour before'), (120, '2 hours before'),
                  (1440, 'The day before')],
    'techniques': [('', 'My own way'), ('pomodoro', 'Pomodoro'), ('active_recall', 'Active recall'),
                   ('spaced_repetition', 'Spaced repetition'), ('feynman', 'Feynman technique')],
    'breaks': [(0, 'No breaks'), (25, '25 min'), (30, '30 min'), (45, '45 min'), (50, '50 min'),
               (60, '60 min'), (90, '90 min')],
    'break_lengths': [5, 10, 15, 20],
    'sounds': [('none', 'None'), ('rain', 'Rain'), ('nature', 'Waves'), ('white', 'Low hum')],
}


def _positive_int(value, default, maximum):
    try:
        return max(0, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def _plan_from_post(request):
    post = request.POST
    title = (post.get('title') or '').strip()[:200]
    subject = (post.get('subject') or '').strip()[:100]
    if not title or not subject:
        return None, 'Give the plan a title and a subject.'
    try:
        start = timezone.make_aware(datetime.strptime(
            f"{post.get('start_date')} {post.get('start_time')}", '%Y-%m-%d %H:%M'))
        end = timezone.make_aware(datetime.strptime(
            f"{post.get('end_date')} {post.get('end_time')}", '%Y-%m-%d %H:%M'))
    except ValueError:
        return None, 'Pick a start and end date and time.'
    if end <= start:
        return None, 'The end time must be after the start time.'

    return {
        'title': title,
        'subject': subject,
        'description': post.get('description', ''),
        'start_date': start,
        'end_date': end,
        'priority': _positive_int(post.get('priority'), 2, 3) or 2,
        'estimated_hours': round((end - start).total_seconds() / 3600, 2),
        'technique': post.get('technique', '')[:30],
        'reminder': _positive_int(post.get('reminder'), 60, 10080),
        'break_reminder': _positive_int(post.get('break_reminder'), 25, 240),
        'break_duration': _positive_int(post.get('break_duration'), 5, 60),
        'focus_music': post.get('focus_music', 'none')[:20],
        'tags': post.get('tags', '')[:200],
        'goals': post.get('goals', ''),
        'notes': post.get('notes', ''),
        'resource_links': post.get('resources', '')[:500],
    }, None


def _repeat_offsets(recurrence, start):
    if recurrence == 'daily':
        return list(range(1, 7))
    if recurrence == 'weekly':
        return [7, 14, 21]
    if recurrence == 'weekdays':
        day = timezone.localtime(start).date()
        return [n for n in range(1, 7) if (day + timedelta(days=n)).weekday() < 5]
    return []


@login_required
def create_study_plan(request):
    plan_id = request.POST.get('plan_id') or request.GET.get('edit')
    plan = get_object_or_404(StudyPlan, id=plan_id, user=request.user) if plan_id else None

    if request.method == 'POST':
        fields, error = _plan_from_post(request)
        if error:
            messages.error(request, error)
        elif plan:
            moved = plan.start_date != fields['start_date'] or plan.reminder != fields['reminder']
            for name, value in fields.items():
                setattr(plan, name, value)
            if moved:
                plan.notification_sent = False
            if plan.status == 'overdue' and plan.end_date > timezone.now():
                plan.status = 'pending'
            plan.save()
            messages.success(request, f'"{plan.title}" updated.')
            return redirect(f"{reverse('study-planner')}?date={timezone.localtime(plan.start_date):%Y-%m-%d}")
        else:
            recurrence = request.POST.get('recurrence', 'none')
            offsets = _repeat_offsets(recurrence, fields['start_date'])
            repeat = {'is_recurring': bool(offsets),
                      'recurring_pattern': {'repeat': recurrence} if offsets else None}
            for days in [0] + offsets:
                shift = timedelta(days=days)
                StudyPlan.objects.create(user=request.user, **{
                    **fields, **repeat,
                    'start_date': fields['start_date'] + shift,
                    'end_date': fields['end_date'] + shift,
                })
            count = len(offsets) + 1
            messages.success(request, f'"{fields["title"]}" added to your planner'
                             + (f' on {count} days.' if count > 1 else '.'))
            return redirect(f"{reverse('study-planner')}?date={timezone.localtime(fields['start_date']):%Y-%m-%d}")

    used = StudyPlan.objects.filter(user=request.user).values_list('subject', flat=True).distinct()[:20]
    common = ['Mathematics', 'Physics', 'Chemistry', 'Biology', 'Computer Science', 'Programming',
              'English', 'History', 'Geography', 'Economics']
    return render(request, 'base/create_study_plan.html', {
        'plan': plan, 'edit_mode': plan is not None,
        'chosen': plan or StudyPlan(priority=2, break_reminder=25, break_duration=5, focus_music='none'),
        'subjects': sorted(set(used) | set(common)),
        **PLAN_CHOICES,
    })


@login_required
def edit_study_plan(request, plan_id):
    return redirect(f"{reverse('create-study-plan')}?edit={plan_id}")


@login_required
def delete_study_plan(request, plan_id):
    if request.method != 'POST':
        return redirect('study-planner')
    get_object_or_404(StudyPlan, id=plan_id, user=request.user).delete()
    return JsonResponse({'success': True})

@login_required
def update_plan_status(request, plan_id):
    if request.method == 'POST':
        plan = get_object_or_404(StudyPlan, id=plan_id, user=request.user)
        status = request.POST.get('status')
        actual_hours = request.POST.get('actual_hours', 0)
        
        plan.status = status
        if actual_hours:
            plan.actual_hours = float(actual_hours)
        plan.save()
        
        return JsonResponse({'success': True})
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def start_study_session(request, plan_id=None):
    if request.method == 'POST':
        subject = request.POST.get('subject')
        plan = None
        
        if plan_id:
            plan = get_object_or_404(StudyPlan, id=plan_id, user=request.user)
            subject = plan.subject
        
        session = StudySession.objects.create(
            user=request.user,
            plan=plan,
            subject=subject,
            start_time=timezone.now()
        )
        
        return JsonResponse({
            'success': True,
            'session_id': session.id,
            'start_time': session.start_time.isoformat()
        })
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def end_study_session(request, session_id):
    if request.method == 'POST':
        session = get_object_or_404(StudySession, id=session_id, user=request.user)
        
        if session.end_time:
            return JsonResponse({'success': True, 'duration': session.duration})
        session.end_time = timezone.now()
        duration = min(720, (session.end_time - session.start_time).total_seconds() / 60)
        session.duration = int(duration)
        session.save()
        
        if session.plan:
            session.plan.actual_hours += duration / 60
            session.plan.save()
        
        return JsonResponse({
            'success': True,
            'duration': session.duration
        })
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

@login_required
def calendar_data(request):
    user = request.user
    start = request.GET.get('start')
    end = request.GET.get('end')
    
    if start and end:
        start_date = datetime.fromisoformat(start)
        end_date = datetime.fromisoformat(end)
        
        plans = StudyPlan.objects.filter(
            user=user,
            start_date__gte=start_date,
            end_date__lte=end_date
        )
        
        events = []
        for plan in plans:
            events.append({
                'id': plan.id,
                'title': f"{plan.title} ({plan.subject})",
                'start': plan.start_date.isoformat(),
                'end': plan.end_date.isoformat(),
                'color': '#71c6dd' if plan.status == 'pending' else '#4caf50' if plan.status == 'completed' else '#ff9800',
                'url': f'/study-plan/{plan.id}/',
            })
        
        return JsonResponse(events, safe=False)
    
    return JsonResponse([], safe=False)


@login_required
def api_today_plans(request):
    plans = StudyPlan.objects.filter(
        user=request.user,
        start_date__date=timezone.localdate(),
    ).exclude(status='completed').order_by('start_date')
    return JsonResponse({'plans': [{
        'id': plan.id,
        'title': plan.title,
        'subject': plan.subject,
        'start_time': timezone.localtime(plan.start_date).strftime('%I:%M %p'),
        'end_time': timezone.localtime(plan.end_date).strftime('%I:%M %p'),
    } for plan in plans]})


def _study_stats(user):
    data = study.collect(user)
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    week_minutes = sum(m for d, m in data['by_day'].items() if d >= monday)
    todays = StudyPlan.objects.filter(user=user, start_date__date=today)
    return {
        'today_minutes': data['by_day'].get(today, 0),
        'week_minutes': week_minutes,
        'total_hours': round(data['total_minutes'] / 60, 1),
        'plans_today': todays.count(),
        'completed_today': todays.filter(status='completed').count(),
        'upcoming_count': StudyPlan.objects.filter(
            user=user, start_date__gt=timezone.now(), status='pending').count(),
        'completed_plans': data['plans_done'],
        'current_streak': study.streak(data['by_day']),
        'level': study.level_for(data['xp']),
    }


@login_required
def api_weekly_stats(request):
    today = timezone.localdate()
    monday = today - timedelta(days=today.weekday())
    return JsonResponse({
        'total_hours': round(_study_stats(request.user)['week_minutes'] / 60, 1),
        'total_plans': StudyPlan.objects.filter(
            user=request.user, status='completed',
            end_date__date__gte=monday, end_date__date__lte=monday + timedelta(days=6)).count(),
    })


@login_required
def api_study_stats(request):
    return JsonResponse(_study_stats(request.user))


@login_required
def check_plan_reminders(request):
    now = timezone.now()
    due = []
    for plan in StudyPlan.objects.filter(
        user=request.user, status='pending', notification_sent=False,
        reminder__gt=0, start_date__gt=now, start_date__lt=now + timedelta(days=7),
    ):
        if plan.start_date - timedelta(minutes=plan.reminder) <= now:
            due.append({
                'id': plan.id,
                'title': plan.title,
                'minutes_until': max(1, round((plan.start_date - now).total_seconds() / 60)),
            })
            plan.notification_sent = True
            plan.save(update_fields=['notification_sent'])
    return JsonResponse({'reminders': due})


@login_required
def mark_plan_complete(request, plan_id):
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST required'}, status=405)
    plan = get_object_or_404(StudyPlan, id=plan_id, user=request.user)
    before = study.level_for(study.collect(request.user)['xp'])['level']
    gained = study.plan_xp(plan) if plan.status != 'completed' else 0
    plan.status = 'completed'
    plan.save()
    level = study.level_for(study.collect(request.user)['xp'])
    return JsonResponse({'success': True, 'xp': gained, 'level': level,
                         'leveled_up': level['level'] > before})
