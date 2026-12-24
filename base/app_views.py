from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control
from django.views.decorators.csrf import csrf_exempt


def _shortcut(name, url):
    return {'name': name, 'url': url, 'icons': [{'src': static('images/app/icon-192.png'), 'sizes': '192x192', 'type': 'image/png'}]}


def _icon(file, size, purpose='any'):
    return {'src': static(f'images/app/{file}.png'), 'sizes': f'{size}x{size}', 'type': 'image/png', 'purpose': purpose}


@cache_control(max_age=3600)
def manifest(request):
    return JsonResponse({
        'id': '/', 'name': 'StudyBuddy', 'short_name': 'StudyBuddy',
        'description': 'Study rooms, chats, focus timers and flashcards, together with other students.',
        'start_url': '/', 'scope': '/', 'display': 'standalone', 'lang': 'en',
        'background_color': '#1b1445', 'theme_color': '#1b1445', 'categories': ['education', 'productivity', 'social'],
        'related_applications': [{'platform': 'webapp', 'url': settings.SITE_URL + '/manifest.webmanifest'}],
        'launch_handler': {'client_mode': 'navigate-existing'},
        'icons': [_icon('icon-192', 192), _icon('icon-512', 512), _icon('maskable-512', 512, 'maskable'),
                  _icon('badge-96', 96, 'monochrome')],
        'shortcuts': [_shortcut('Chats', '/chats/'), _shortcut('Focus timer', '/focus/'),
                      _shortcut('Study rooms', '/all-rooms/'), _shortcut('Flashcards', '/flashcards/')],
        'share_target': {
            'action': '/share/', 'method': 'POST', 'enctype': 'multipart/form-data',
            'params': {'title': 'title', 'text': 'text', 'url': 'url', 'files': [{'name': 'files', 'accept': [
                'image/*', 'video/*', 'audio/*', 'application/pdf', 'text/plain', '.doc', '.docx', '.ppt', '.pptx', '.xls', '.xlsx', '.zip']}]},
        },
    }, content_type='application/manifest+json')


@cache_control(no_cache=True)
def service_worker(request):
    return render(request, 'app/sw.js', content_type='text/javascript')


def offline(request):
    return render(request, 'app/offline.html')


def get_app(request):
    return render(request, 'app/get.html')


@csrf_exempt
def share(request):
    return redirect('chats')
