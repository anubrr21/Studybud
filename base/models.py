from django.db import models
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import BaseUserManager
from django.utils import timezone
import json
from PIL import Image, ImageOps
from django.contrib.auth.models import User 
import base64
import io

class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = models.CharField(max_length=200, null=True)
    email = models.EmailField(null=True, unique=True)
    email_verified = models.BooleanField(default=False)
    email_verification_token = models.CharField(max_length=100, blank=True, null=True)
    bio = models.TextField(null=True)
    
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    avatar_base64 = models.TextField(null=True, blank=True)
    
    followers = models.ManyToManyField(
        "self",
        symmetrical=False,
        related_name="following",
        blank=True
    )

    last_seen = models.DateTimeField(null=True, blank=True)
    weekly_goal = models.PositiveIntegerField(default=300)
    push_on = models.BooleanField(default=False)
    push_prefs = models.JSONField(default=dict, blank=True)
    nudged_on = models.DateField(null=True, blank=True)
    tour = models.JSONField(default=dict, blank=True)
    helper_more = models.BooleanField(default=False)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
    objects = CustomUserManager()

    @property
    def avatar_url(self):
        if self.avatar_base64:
            return f"data:image/jpeg;base64,{self.avatar_base64}"
        elif self.avatar:
            try:
                return self.avatar.url
            except:
                pass
        return "/static/images/avatar.svg"
    
    def set_avatar(self, file):
        img = ImageOps.exif_transpose(Image.open(file)).convert('RGBA')
        img = ImageOps.fit(img, (320, 320))
        flat = Image.new('RGB', img.size, 'white')
        flat.paste(img, mask=img.getchannel('A'))
        out = io.BytesIO()
        flat.save(out, format='JPEG', quality=80)
        self.avatar_base64 = base64.b64encode(out.getvalue()).decode()
        self.avatar = None


class Topic(models.Model):
    name = models.CharField(max_length=200)

    def __str__(self):
        return self.name


class Room(models.Model):
    host = models.ForeignKey(User, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=200)
    description = models.TextField(null=True, blank=True)
    participants = models.ManyToManyField(User, related_name='participants', blank=True)
    likes = models.ManyToManyField(User, related_name="liked_rooms", blank=True)
    updated = models.DateTimeField(auto_now=True)
    created = models.DateTimeField(auto_now_add=True)
    pinned_messages = models.ManyToManyField('Message', related_name='pinned_in_rooms', blank=True)

    focus_ends = models.DateTimeField(null=True, blank=True)
    focus_minutes = models.PositiveIntegerField(default=0)
    focus_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-updated', '-created']

    def __str__(self):
        return self.name


class Message(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE)
    body = models.TextField()

    parent_message = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    reply_count = models.IntegerField(default=0)

    reactions = models.JSONField(default=dict, blank=True)

    is_pinned = models.BooleanField(default=False)
    pinned_at = models.DateTimeField(null=True, blank=True)
    pinned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='pinned_messages')
    updated = models.DateTimeField(auto_now=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_pinned', '-created']

    def __str__(self):
        return self.body[0:50]

    def save(self, *args, **kwargs):
        if self.parent_message:
            self.parent_message.reply_count = self.parent_message.replies.count()
            self.parent_message.save()
        super().save(*args, **kwargs)


class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('like', 'Like'),
        ('comment', 'Comment'),
        ('join', 'Join'),
        ('follow', 'Follow'),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_notifications")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, null=True, blank=True)
    message = models.ForeignKey(Message, on_delete=models.CASCADE, null=True, blank=True)
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    is_read = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    push_sent = models.BooleanField(default=False) 

    class Meta:
        ordering = ['-created']

    def __str__(self):
        return f"{self.sender} {self.type} {self.room}"
    

class ChatTheme(models.Model):
    name = models.CharField(max_length=100, default="Default")
    background_image = models.ImageField(upload_to='chat_themes/', null=True, blank=True)
    background_color = models.CharField(max_length=20, default="#2d2d39")
    message_bubble_user = models.CharField(max_length=20, default="#71c6dd")
    message_bubble_other = models.CharField(max_length=20, default="#3f4156")
    text_color = models.CharField(max_length=20, default="#e5e5e5")
    timestamp_color = models.CharField(max_length=20, default="#b2bdbd")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    is_public = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name

class Chat(models.Model):
    participants = models.ManyToManyField(User, related_name='personal_chats')
    theme = models.ForeignKey(ChatTheme, on_delete=models.SET_NULL, null=True, blank=True)
    custom_background = models.ImageField(upload_to='chat_backgrounds/', null=True, blank=True)
    is_group = models.BooleanField(default=False)
    name = models.CharField(max_length=80, blank=True, default='')
    about = models.CharField(max_length=300, blank=True, default='')
    admins = models.ManyToManyField(User, related_name='admin_of_chats', blank=True)
    invite = models.CharField(max_length=40, blank=True, default='')
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated']
    
    def __str__(self):
        return f"Chat between {', '.join([p.username for p in self.participants.all()])}"
    
    def get_other_participant(self, user):
        return self.participants.exclude(id=user.id).first()
    
    def get_last_message(self):
        return self.messages.first()

class ChatMessage(models.Model):
    MESSAGE_TYPES = (
        ('text', 'Text'),
        ('image', 'Image'),
        ('file', 'File'),
        ('voice', 'Voice'),
        ('poll', 'Poll'),
        ('study', 'Study together'),
        ('progress', 'Progress'),
        ('system', 'System'),
    )
    
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES, default='text')
    content = models.TextField()
    is_edited = models.BooleanField(default=False)
    file = models.FileField(upload_to='chat_files/', null=True, blank=True)
    file_name = models.CharField(max_length=255, null=True, blank=True)
    file_size = models.IntegerField(null=True, blank=True)
    file_type = models.CharField(max_length=100, null=True, blank=True)

    thumbnail = models.FileField(upload_to='chat_thumbnails/', null=True, blank=True)
    
    data = models.JSONField(default=dict, blank=True)
    forwarded = models.BooleanField(default=False)
    hidden_for = models.ManyToManyField(User, related_name='hidden_messages', blank=True)
    starred_by = models.ManyToManyField(User, related_name='starred_messages', blank=True)

    parent_message = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    reply_count = models.IntegerField(default=0)
    
    is_pinned = models.BooleanField(default=False)
    pinned_at = models.DateTimeField(null=True, blank=True)
    
    reactions = models.JSONField(default=dict, blank=True)
    
    read_by = models.ManyToManyField(User, related_name='read_messages', blank=True)
    delivered_to = models.ManyToManyField(User, related_name='delivered_messages', blank=True)
    
    deleted_for_sender = models.BooleanField(default=False)
    deleted_for_everyone = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created']
    
    def __str__(self):
        return f"{self.sender.username}: {self.content[:50]}"
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.parent_message_id:
            ChatMessage.objects.filter(id=self.parent_message_id).update(
                reply_count=ChatMessage.objects.filter(parent_message=self.parent_message_id).count())
    
    def add_reaction(self, user, reaction):
        if reaction not in self.reactions:
            self.reactions[reaction] = []
        if user.username not in self.reactions[reaction]:
            self.reactions[reaction].append(user.username)
        self.save()
    
    def remove_reaction(self, user, reaction):
        if reaction in self.reactions and user.username in self.reactions[reaction]:
            self.reactions[reaction].remove(user.username)
            if not self.reactions[reaction]:
                del self.reactions[reaction]
            self.save()
    
    def mark_as_read(self, user):
        if user not in self.read_by.all():
            self.read_by.add(user)
    
    def mark_as_delivered(self, user):
        if user not in self.delivered_to.all():
            self.delivered_to.add(user)

class ChatParticipant(models.Model):
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='participant_info')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    last_read_message = models.ForeignKey(ChatMessage, on_delete=models.SET_NULL, null=True, blank=True)
    muted = models.BooleanField(default=False)
    pinned = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    read_id = models.BigIntegerField(default=0)
    got_id = models.BigIntegerField(default=0)
    from_id = models.BigIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['chat', 'user']
    
    def __str__(self):
        return f"{self.user.username} in chat {self.chat.id}"
    
    def get_unread_count(self):
        return self.chat.messages.filter(id__gt=max(self.read_id, self.from_id), deleted_for_everyone=False).exclude(
            sender=self.user).exclude(message_type='system').count()


class StudyPlan(models.Model):
    PRIORITY_CHOICES = [
        (1, '🔥 High'),
        (2, '📌 Medium'),
        (3, '📝 Low'),
    ]
    
    STATUS_CHOICES = [
        ('pending', '⏳ Pending'),
        ('in_progress', '▶️ In Progress'),
        ('completed', '✅ Completed'),
        ('overdue', '⚠️ Overdue'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='study_plans')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, null=True)
    subject = models.CharField(max_length=100)
    
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    reminder_time = models.DateTimeField(null=True, blank=True)
    
    estimated_hours = models.FloatField(default=1.0)
    actual_hours = models.FloatField(default=0.0)
    
    priority = models.IntegerField(choices=PRIORITY_CHOICES, default=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    is_recurring = models.BooleanField(default=False)
    recurring_pattern = models.JSONField(null=True, blank=True)
    
    resources = models.ManyToManyField('StudyResource', blank=True)
    resource_links = models.CharField(max_length=500, blank=True, default='')

    technique = models.CharField(max_length=30, blank=True, default='')
    reminder = models.PositiveIntegerField(default=60, help_text="Minutes before start, 0 for none")
    break_reminder = models.PositiveIntegerField(default=25)
    break_duration = models.PositiveIntegerField(default=5)
    focus_music = models.CharField(max_length=20, blank=True, default='none')
    tags = models.CharField(max_length=200, blank=True, default='')
    goals = models.TextField(blank=True, default='')
    notes = models.TextField(blank=True, default='')
    
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    notification_sent = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['start_date', 'priority']
    
    def __str__(self):
        return f"{self.title} - {self.user.username}"
    
    def duration_hours(self):
        delta = self.end_date - self.start_date
        return delta.total_seconds() / 3600
    
    def progress_percentage(self):
        if self.estimated_hours > 0:
            return min(100, (self.actual_hours / self.estimated_hours) * 100)
        return 0
    
    @property
    def duration_minutes(self):
        return int((self.end_date - self.start_date).total_seconds() // 60)

    @property
    def is_in_progress(self):
        return self.status != 'completed' and self.start_date <= timezone.now() <= self.end_date

    @property
    def technique_label(self):
        return self.technique.replace('_', ' ').capitalize()

    @property
    def tag_list(self):
        return [t for t in self.tags.split(',') if t]

    def is_overdue(self):
        return self.end_date < timezone.now() and self.status != 'completed'

class StudyResource(models.Model):
    RESOURCE_TYPES = [
        ('pdf', '📄 PDF'),
        ('video', '🎥 Video'),
        ('link', '🔗 Link'),
        ('note', '📝 Note'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    resource_type = models.CharField(max_length=10, choices=RESOURCE_TYPES)
    
    file = models.FileField(upload_to='study_resources/', null=True, blank=True)
    url = models.URLField(null=True, blank=True)
    
    subject = models.CharField(max_length=100)
    duration = models.IntegerField(default=0, help_text="Estimated time in minutes")
    is_public = models.BooleanField(default=False)
    
    created = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.title

class StudySession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    plan = models.ForeignKey(StudyPlan, on_delete=models.SET_NULL, null=True, blank=True)
    subject = models.CharField(max_length=100)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField(null=True, blank=True)
    duration = models.IntegerField(default=0, help_text="Duration in minutes")
    notes = models.TextField(blank=True)
    
    created = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.subject} - {self.start_time.date()}"


class FlashDeck(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='decks')
    title = models.CharField(max_length=120)
    subject = models.CharField(max_length=100, blank=True)
    is_public = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated']

    def __str__(self):
        return self.title


class Flashcard(models.Model):
    deck = models.ForeignKey(FlashDeck, on_delete=models.CASCADE, related_name='cards')
    front = models.TextField()
    back = models.TextField()

    ease = models.FloatField(default=2.5)
    interval = models.PositiveIntegerField(default=0, help_text="Days")
    reps = models.PositiveIntegerField(default=0)
    lapses = models.PositiveIntegerField(default=0)
    due = models.DateTimeField(default=timezone.now)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.front[:50]


class CardReview(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    card = models.ForeignKey(Flashcard, on_delete=models.SET_NULL, null=True)
    grade = models.PositiveSmallIntegerField()
    created = models.DateTimeField(auto_now_add=True)


class Nudge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='nudges')
    key = models.CharField(max_length=80)
    title = models.CharField(max_length=200, blank=True)
    body = models.CharField(max_length=300, blank=True)
    send_at = models.DateTimeField()
    push_id = models.CharField(max_length=40, blank=True, default='')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'key'], name='one_nudge_per_key')]
        indexes = [models.Index(fields=['user', 'send_at'])]


class Device(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='devices')
    push_id = models.UUIDField(unique=True)
    stale = models.BooleanField(default=False)
    seen = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-seen']


class Buddy(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='buddy')
    name = models.CharField(max_length=20, blank=True, default='')
    colour = models.CharField(max_length=7, blank=True, default='')
    hat = models.CharField(max_length=20, blank=True, default='')
    face = models.CharField(max_length=20, blank=True, default='')
    level = models.PositiveIntegerField(default=1)
    studied = models.DateField(null=True, blank=True)
    hidden = models.BooleanField(default=False)
    house = models.PositiveSmallIntegerField(null=True, blank=True)
    target = models.PositiveSmallIntegerField(default=0)
    galaxy = models.BooleanField(default=False)


class Boss(models.Model):
    STATES = (('alive', 'Alive'), ('won', 'Beaten'), ('lost', 'Got away'))

    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bosses')
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, null=True, blank=True, related_name='bosses')
    name = models.CharField(max_length=60)
    subject = models.CharField(max_length=100)
    look = models.PositiveSmallIntegerField(default=0)
    exam_on = models.DateField()
    hp = models.PositiveIntegerField()
    hp_max = models.PositiveIntegerField()
    state = models.CharField(max_length=5, choices=STATES, default='alive')
    settled_on = models.DateField()
    created = models.DateTimeField(auto_now_add=True)
    ended = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['exam_on', 'id']


class BossHit(models.Model):
    boss = models.ForeignKey(Boss, on_delete=models.CASCADE, related_name='hits')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='boss_hits')
    kind = models.CharField(max_length=5)
    amount = models.PositiveIntegerField()
    weak = models.BooleanField(default=False)
    day = models.DateField()
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated']
        indexes = [models.Index(fields=['boss', 'day'])]


class Duel(models.Model):
    a = models.ForeignKey(User, on_delete=models.CASCADE, related_name='duels_sent')
    b = models.ForeignKey(User, on_delete=models.CASCADE, related_name='duels_received')
    deck = models.ForeignKey(FlashDeck, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=120)
    questions = models.JSONField(default=list)
    play = models.JSONField(default=dict)
    done = models.BooleanField(default=False)
    winner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='duels_won')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class Heist(models.Model):
    STATES = (('waiting', 'Waiting'), ('running', 'Running'), ('won', 'Cracked'), ('lost', 'Caught'))

    host = models.ForeignKey(User, on_delete=models.CASCADE, related_name='heists_hosted')
    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name='heists')
    name = models.CharField(max_length=60)
    minutes = models.PositiveSmallIntegerField(default=50)
    state = models.CharField(max_length=7, choices=STATES, default='waiting')
    starts = models.BigIntegerField(default=0)
    ends = models.BigIntegerField(default=0)
    alarm = models.FloatField(default=0)
    frozen = models.BigIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class HeistCrew(models.Model):
    heist = models.ForeignKey(Heist, on_delete=models.CASCADE, related_name='crew')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='heists')
    role = models.CharField(max_length=10)
    seen = models.BigIntegerField(default=0)
    away = models.BigIntegerField(default=0)
    slips = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)

    class Meta:
        ordering = ['id']
        constraints = [models.UniqueConstraint(fields=['heist', 'user'], name='one_place_per_heist'),
                       models.UniqueConstraint(fields=['heist', 'role'], name='one_person_per_role')]


class WarPoint(models.Model):
    week = models.DateField()
    building = models.PositiveSmallIntegerField()
    house = models.PositiveSmallIntegerField()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='war_points')
    minutes = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['week', 'building', 'user'], name='one_war_row')]


class Trip(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='trips')
    place = models.CharField(max_length=20)
    minutes = models.PositiveSmallIntegerField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class Take(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='takes')
    card = models.ForeignKey(Flashcard, on_delete=models.CASCADE, related_name='takes')
    audio = models.FileField(upload_to='takes/')
    kind = models.CharField(max_length=20)
    seconds = models.PositiveSmallIntegerField(default=0)
    got = models.PositiveSmallIntegerField(default=0)
    parts = models.PositiveSmallIntegerField(default=1)
    shared = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class Capsule(models.Model):
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='capsules_buried')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='capsules')
    text = models.TextField(blank=True)
    audio = models.FileField(upload_to='capsules/', blank=True)
    kind = models.CharField(max_length=20, blank=True)
    lock = models.CharField(max_length=10)
    target = models.PositiveIntegerField(default=0)
    open_on = models.DateField(null=True, blank=True)
    boss = models.ForeignKey(Boss, on_delete=models.SET_NULL, null=True, blank=True)
    ready = models.DateTimeField(null=True, blank=True)
    opened = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class ExamPlan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='exam_plans')
    subject = models.CharField(max_length=100)
    exam_on = models.DateField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['exam_on', 'id']


class ExamTopic(models.Model):
    plan = models.ForeignKey(ExamPlan, on_delete=models.CASCADE, related_name='topics')
    title = models.CharField(max_length=160)
    minutes = models.PositiveIntegerField(default=60)
    spent = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['id']


class RadioShow(models.Model):
    room = models.OneToOneField(Room, on_delete=models.CASCADE, related_name='radio')
    dj = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shows')
    station = models.CharField(max_length=10)
    mix = models.JSONField(default=dict)
    updated = models.DateTimeField(auto_now=True)


class VanishingNote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vanishing')
    title = models.CharField(max_length=80)
    subject = models.CharField(max_length=100, blank=True)
    exam_on = models.DateField()
    photo = models.FileField(upload_to='pages/')
    kind = models.CharField(max_length=20)
    words = models.JSONField(default=list)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['exam_on', 'id']


class EchoNight(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='echoes')
    deck = models.ForeignKey(FlashDeck, on_delete=models.CASCADE, related_name='echoes')
    cards = models.JSONField(default=list)
    results = models.JSONField(default=dict)
    state = models.CharField(max_length=5, default='bed')
    plays = models.PositiveIntegerField(default=0)
    minutes = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class Sky(models.Model):
    host = models.ForeignKey(User, on_delete=models.CASCADE, related_name='skies_hosted')
    code = models.CharField(max_length=5, unique=True)
    name = models.CharField(max_length=60)
    minutes = models.PositiveSmallIntegerField(default=25)
    state = models.CharField(max_length=7, default='waiting')
    starts = models.BigIntegerField(default=0)
    ends = models.BigIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created']


class SkyStar(models.Model):
    sky = models.ForeignKey(Sky, on_delete=models.CASCADE, related_name='stars')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sky_stars')
    down = models.BooleanField(default=False)
    since = models.BigIntegerField(default=0)
    seen = models.BigIntegerField(default=0)
    lit = models.BigIntegerField(default=0)
    lifts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['id']
        constraints = [models.UniqueConstraint(fields=['sky', 'user'], name='one_star_each')]


class HelperNote(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='helper_notes')
    mine = models.BooleanField(default=False)
    text = models.TextField()
    extra = models.JSONField(default=dict, blank=True)
    outside = models.BooleanField(default=False)
    vote = models.SmallIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        indexes = [models.Index(fields=['user', 'created'])]
