from django.contrib import admin

from integrations.models import Stream, SecondaryStream


@admin.register(Stream)
class StreamAdmin(admin.ModelAdmin):
    list_display = ('id', 'send_code', 'stream_type', 'is_control', 'is_done', 'json', 'create_dt')
    search_fields = ('send_code', 'json')
    list_filter = ('stream_type', 'is_control', 'is_done')
    list_per_page = 20


@admin.register(SecondaryStream)
class SecondaryStreamAdmin(admin.ModelAdmin):
    list_display = ('id', 'request_dt', 'is_done', 'json', 'create_dt')
    search_fields = ('json', )
    list_filter = ('is_done', )
    list_per_page = 20
