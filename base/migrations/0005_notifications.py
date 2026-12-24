
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0004_chat_members'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='nudged_on',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='user',
            name='push_on',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='user',
            name='push_prefs',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name='Nudge',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=80)),
                ('title', models.CharField(blank=True, max_length=200)),
                ('body', models.CharField(blank=True, max_length=300)),
                ('send_at', models.DateTimeField()),
                ('push_id', models.CharField(blank=True, default='', max_length=40)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='nudges', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'indexes': [models.Index(fields=['user', 'send_at'], name='base_nudge_user_id_b28e6d_idx')],
                'constraints': [models.UniqueConstraint(fields=('user', 'key'), name='one_nudge_per_key')],
            },
        ),
    ]
