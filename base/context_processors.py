from .push import key, push_id


def notification_count(request):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    unread = user.notifications.filter(is_read=False)
    return {
        'push_id': push_id(user.id),
        'push_ready': user.push_on and bool(key()),
        'tour_state': (user.tour or {}).get('state', ''),
        'arriving': request.session.pop('arriving', False),
        'nav_notifications': unread.select_related('sender', 'room')[:8],
        'notification_count': unread.count(),
    }
