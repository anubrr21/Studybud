def notification_count(request):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    unread = user.notifications.filter(is_read=False)
    return {
        'arriving': request.session.pop('arriving', False),
        'nav_notifications': unread.select_related('sender', 'room')[:8],
        'notification_count': unread.count(),
    }
