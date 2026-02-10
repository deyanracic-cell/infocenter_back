from django.contrib import admin

from approvals.models import Approval


@admin.register(Approval)
class ApprovalAdmin(admin.ModelAdmin):
    list_display = (
        'get_type_name',
        'status',
        'user',
        'role',
        'need_approval',
        'create_dt',
        'change_dt',
    )
    list_filter = (
        'status',
        'role',
        'need_approval',
    )
    raw_id_fields = (
        'user',
        'author',
        'article',
        'info_message',
    )
