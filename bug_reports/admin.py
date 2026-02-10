from django.contrib import admin
from django.contrib.admin import ModelAdmin

from bug_reports.models import PageBugReport


@admin.register(PageBugReport)
class PageBugReportAdmin(ModelAdmin):
    list_display = ('id', 'url_page', 'create_dt')
    raw_id_fields = ('author', 'article_comment', 'info_message_comment')
