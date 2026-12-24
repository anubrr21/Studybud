from django.urls import re_path
from . import consumers, live

websocket_urlpatterns = [
    re_path(r'ws/room/(?P<room_id>\d+)/$', consumers.ChatConsumer.as_asgi()),
    re_path(r'ws/live/$', live.LiveConsumer.as_asgi()),
]
