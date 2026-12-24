
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0006_devices'),
    ]

    operations = [
        migrations.CreateModel(
            name='Boss',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=60)),
                ('subject', models.CharField(max_length=100)),
                ('look', models.PositiveSmallIntegerField(default=0)),
                ('exam_on', models.DateField()),
                ('hp', models.PositiveIntegerField()),
                ('hp_max', models.PositiveIntegerField()),
                ('state', models.CharField(choices=[('alive', 'Alive'), ('won', 'Beaten'), ('lost', 'Got away')], default='alive', max_length=5)),
                ('settled_on', models.DateField()),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('ended', models.DateTimeField(blank=True, null=True)),
                ('chat', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='bosses', to='base.chat')),
                ('creator', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='bosses', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['exam_on', 'id'],
            },
        ),
        migrations.CreateModel(
            name='Buddy',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(blank=True, default='', max_length=20)),
                ('colour', models.CharField(blank=True, default='', max_length=7)),
                ('hat', models.CharField(blank=True, default='', max_length=20)),
                ('face', models.CharField(blank=True, default='', max_length=20)),
                ('level', models.PositiveIntegerField(default=1)),
                ('studied', models.DateField(blank=True, null=True)),
                ('hidden', models.BooleanField(default=False)),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='buddy', to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name='Duel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=120)),
                ('questions', models.JSONField(default=list)),
                ('play', models.JSONField(default=dict)),
                ('done', models.BooleanField(default=False)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('a', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='duels_sent', to=settings.AUTH_USER_MODEL)),
                ('b', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='duels_received', to=settings.AUTH_USER_MODEL)),
                ('deck', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='base.flashdeck')),
                ('winner', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='duels_won', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='BossHit',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=5)),
                ('amount', models.PositiveIntegerField()),
                ('weak', models.BooleanField(default=False)),
                ('day', models.DateField()),
                ('updated', models.DateTimeField(auto_now=True)),
                ('boss', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='hits', to='base.boss')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='boss_hits', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-updated'],
                'indexes': [models.Index(fields=['boss', 'day'], name='base_bosshi_boss_id_0b3c27_idx')],
            },
        ),
    ]
