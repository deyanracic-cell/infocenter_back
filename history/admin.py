from django.contrib import admin
from . import models


@admin.register(models.HistoryArticleStatus)
class HistoryArticleStatusAdmin(admin.ModelAdmin):
    pass


@admin.register(models.HistoryInfoMessageStatus)
class HistoryInfoMessageStatusAdmin(admin.ModelAdmin):
    pass
