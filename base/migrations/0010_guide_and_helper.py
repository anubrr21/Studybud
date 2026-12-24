import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0009_mind_lab'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='helper_more',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='user',
            name='tour',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name='HelperNote',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('mine', models.BooleanField(default=False)),
                ('text', models.TextField()),
                ('extra', models.JSONField(blank=True, default=dict)),
                ('outside', models.BooleanField(default=False)),
                ('vote', models.SmallIntegerField(default=0)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='helper_notes', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['id'],
                'indexes': [models.Index(fields=['user', 'created'], name='base_helper_user_id_d1c834_idx')],
            },
        ),
    ]
