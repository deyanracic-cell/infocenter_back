from django.db.models import Q
from django_filters.filters import NumberFilter

from bug_reports.models import PageBugReport
from utils.filterset import SearchFilterSet


class PageBugReportListFilter(SearchFilterSet):
    search_fields = ('info_message__about', 'article__title',)
    user_id = NumberFilter(method='filter_user_id', help_text='Поиск')

    class Meta:
        model = PageBugReport
        fields = (
            'type',
            'is_processed'
        )

    def filter_user_id(self, qs, name, value):
        return qs.filter(
            Q(author_id=value) |
            Q(article__change_last_user_id=value) |
            Q(info_message__change_last_user_id=value)
        )
