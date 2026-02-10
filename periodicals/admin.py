from django.contrib import admin

from periodicals.models import PeriodicInfoMessages


@admin.register(PeriodicInfoMessages)
class PeriodicInfoMessagesAdmin(admin.ModelAdmin):
    list_display = ('schedule_title', 'info_message', 'author', )
    raw_id_fields = ('author', 'info_message', )
