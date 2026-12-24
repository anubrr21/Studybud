from django.db import migrations
from django.db.models import Max, Q


def forwards(apps, schema_editor):
    Chat = apps.get_model('base', 'Chat')
    Info = apps.get_model('base', 'ChatParticipant')
    Message = apps.get_model('base', 'ChatMessage')
    for chat in Chat.objects.all():
        messages = Message.objects.filter(chat=chat)
        for user in chat.participants.all():
            read = messages.filter(Q(read_by=user) | Q(sender=user)).aggregate(n=Max('id'))['n'] or 0
            got = messages.filter(delivered_to=user).aggregate(n=Max('id'))['n'] or 0
            info, _ = Info.objects.get_or_create(chat=chat, user=user)
            info.read_id, info.got_id = read, max(read, got)
            info.save()
    for m in Message.objects.filter(deleted_for_sender=True):
        m.hidden_for.add(m.sender_id)
    for m in Message.objects.filter(message_type__in=['image', 'file'], content__startswith='['):
        if m.content.split(' ')[0] in ('[IMAGE]', '[FILE]', '[VIDEO]', '[DOCUMENT]', '[AUDIO]'):
            Message.objects.filter(id=m.id).update(content='')


class Migration(migrations.Migration):
    dependencies = [('base', '0003_groups_and_goals')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
