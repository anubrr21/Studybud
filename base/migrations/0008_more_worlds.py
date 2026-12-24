
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0007_living_world'),
    ]

    operations = [
        migrations.AddField(
            model_name='buddy',
            name='house',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='buddy',
            name='target',
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.CreateModel(
            name='Capsule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('text', models.TextField(blank=True)),
                ('audio', models.FileField(blank=True, upload_to='capsules/')),
                ('kind', models.CharField(blank=True, max_length=20)),
                ('lock', models.CharField(max_length=10)),
                ('target', models.PositiveIntegerField(default=0)),
                ('open_on', models.DateField(blank=True, null=True)),
                ('ready', models.DateTimeField(blank=True, null=True)),
                ('opened', models.DateTimeField(blank=True, null=True)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='capsules_buried', to=settings.AUTH_USER_MODEL)),
                ('boss', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='base.boss')),
                ('owner', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='capsules', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='ExamPlan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('subject', models.CharField(max_length=100)),
                ('exam_on', models.DateField()),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='exam_plans', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['exam_on', 'id'],
            },
        ),
        migrations.CreateModel(
            name='ExamTopic',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=160)),
                ('minutes', models.PositiveIntegerField(default=60)),
                ('spent', models.PositiveIntegerField(default=0)),
                ('plan', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='topics', to='base.examplan')),
            ],
            options={
                'ordering': ['id'],
            },
        ),
        migrations.CreateModel(
            name='Heist',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=60)),
                ('minutes', models.PositiveSmallIntegerField(default=50)),
                ('state', models.CharField(choices=[('waiting', 'Waiting'), ('running', 'Running'), ('won', 'Cracked'), ('lost', 'Caught')], default='waiting', max_length=7)),
                ('starts', models.BigIntegerField(default=0)),
                ('ends', models.BigIntegerField(default=0)),
                ('alarm', models.FloatField(default=0)),
                ('frozen', models.BigIntegerField(default=0)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('chat', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='heists', to='base.chat')),
                ('host', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='heists_hosted', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='RadioShow',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('station', models.CharField(max_length=10)),
                ('mix', models.JSONField(default=dict)),
                ('updated', models.DateTimeField(auto_now=True)),
                ('dj', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='shows', to=settings.AUTH_USER_MODEL)),
                ('room', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='radio', to='base.room')),
            ],
        ),
        migrations.CreateModel(
            name='Take',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('audio', models.FileField(upload_to='takes/')),
                ('kind', models.CharField(max_length=20)),
                ('seconds', models.PositiveSmallIntegerField(default=0)),
                ('got', models.PositiveSmallIntegerField(default=0)),
                ('parts', models.PositiveSmallIntegerField(default=1)),
                ('shared', models.BooleanField(default=False)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('card', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='takes', to='base.flashcard')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='takes', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='Trip',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('place', models.CharField(max_length=20)),
                ('minutes', models.PositiveSmallIntegerField()),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='trips', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='HeistCrew',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(max_length=10)),
                ('seen', models.BigIntegerField(default=0)),
                ('away', models.BigIntegerField(default=0)),
                ('slips', models.PositiveSmallIntegerField(default=0)),
                ('used', models.BooleanField(default=False)),
                ('heist', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='crew', to='base.heist')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='heists', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['id'],
                'constraints': [models.UniqueConstraint(fields=('heist', 'user'), name='one_place_per_heist'), models.UniqueConstraint(fields=('heist', 'role'), name='one_person_per_role')],
            },
        ),
        migrations.CreateModel(
            name='WarPoint',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('week', models.DateField()),
                ('building', models.PositiveSmallIntegerField()),
                ('house', models.PositiveSmallIntegerField()),
                ('minutes', models.PositiveIntegerField(default=0)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='war_points', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('week', 'building', 'user'), name='one_war_row')],
            },
        ),
    ]
