from django.db.models import F

from notifications.models import Notification
from utils.filterset import SearchFilterSet


class NotificationListFilterSet(SearchFilterSet):
    search_fields = ()

    class Meta:
        model = Notification
        fields = (
            'is_read',
            'type',
            'category',
            'chapter',
        )

    def filter_queryset(self, queryset):
        queryset = queryset.filter(user=self.request.user).annotate(
            info_message_number=F('info_message__number'),
        ).not_approval()
        queryset = queryset.select_related(
            'page_bug_report',
            'info_message',
            'article',
            'user',
            'article_comment',
            'info_message_comment'
        )
        return super().filter_queryset(queryset)
