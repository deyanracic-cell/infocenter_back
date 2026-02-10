from django.contrib import admin
from .models import FileStorage


@admin.register(FileStorage)
class FileStorageAdmin(admin.ModelAdmin):
    list_per_page = 20
    list_display = ['guid', 'create_dt', 'file']
    list_display_links = ['guid']
