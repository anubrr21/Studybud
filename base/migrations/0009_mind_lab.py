
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0008_more_worlds'),
    ]

    operations = [
        migrations.AddField(
            model_name='buddy',
            name='galaxy',
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name='EchoNight',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('cards', models.JSONField(default=list)),
                ('results', models.JSONField(default=dict)),
                ('state', models.CharField(default='bed', max_length=5)),
                ('plays', models.PositiveIntegerField(default=0)),
                ('minutes', models.PositiveIntegerField(default=0)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('deck', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='echoes', to='base.flashdeck')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='echoes', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='Sky',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=5, unique=True)),
                ('name', models.CharField(max_length=60)),
                ('minutes', models.PositiveSmallIntegerField(default=25)),
                ('state', models.CharField(default='waiting', max_length=7)),
                ('starts', models.BigIntegerField(default=0)),
                ('ends', models.BigIntegerField(default=0)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('host', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='skies_hosted', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created'],
            },
        ),
        migrations.CreateModel(
            name='VanishingNote',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=80)),
                ('subject', models.CharField(blank=True, max_length=100)),
                ('exam_on', models.DateField()),
                ('photo', models.FileField(upload_to='pages/')),
                ('kind', models.CharField(max_length=20)),
                ('words', models.JSONField(default=list)),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='vanishing', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['exam_on', 'id'],
            },
        ),
        migrations.CreateModel(
            name='SkyStar',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('down', models.BooleanField(default=False)),
                ('since', models.BigIntegerField(default=0)),
                ('seen', models.BigIntegerField(default=0)),
                ('lit', models.BigIntegerField(default=0)),
                ('lifts', models.PositiveSmallIntegerField(default=0)),
                ('sky', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='stars', to='base.sky')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sky_stars', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['id'],
                'constraints': [models.UniqueConstraint(fields=('sky', 'user'), name='one_star_each')],
            },
        ),
    ]
