from django.contrib import admin
from security.models import Events


@admin.register(Events)
class EventsAdmin(admin.ModelAdmin):
    verbose_name_plural = 'События безопасности'
    actions = None
    list_display = (
        'create_dt', 'user', 'type', 'status',
        'ip_address', 'source_id', 'source_name'
    )

    search_fields = ['=user__username', ]
    fieldsets = [
        (None, {'fields': ()}),
        ]
    list_display_links = None
