from django.contrib import admin
from .models import S3File


@admin.register(S3File)
class S3FileAdmin(admin.ModelAdmin):
    list_per_page = 20
