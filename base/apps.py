from django.apps import AppConfig


class BaseConfig(AppConfig):
    name = 'base'

    def ready(self):
        from django.contrib.auth.signals import user_logged_in
        user_logged_in.connect(arrive, dispatch_uid='arrive')


def arrive(sender, request, user, **kwargs):
    if request is not None and hasattr(request, 'session'):
        request.session['arriving'] = True
