from django.contrib import admin
from distributions.models import EmailMessagesLog


@admin.register(EmailMessagesLog)
class EmailMessagesLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'info_message', 'create_dt', 'change_dt', 'send_status')
    list_filter = ('send_status', )
    search_fields = ('info_message__number', 'info_message__id')
