from django.contrib import admin

from .models import Room, Topic, Message,User,StudyPlan,StudySession,FlashDeck
admin.site.register(User)
admin.site.register(Room)
admin.site.register(Topic)
admin.site.register(Message)
admin.site.register(StudyPlan)
admin.site.register(StudySession)
admin.site.register(FlashDeck)
