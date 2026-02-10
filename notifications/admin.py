from django.contrib import admin

from notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'chapter', 'category', 'type', 'is_read')
    list_filter = ('chapter', 'category', 'type', 'is_read')
