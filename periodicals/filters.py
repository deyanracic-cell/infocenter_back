from periodicals.models import PeriodicInfoMessages
from utils.filterset import SearchFilterSet


class InfoMessagePeriodicalsListFilter(SearchFilterSet):
    search_fields = (
        'info_message__about', 'schedule_title',
        'author__fio', 'author__leader__fio', 'author__username',
        'author__email', 'author__leader__email',)

    class Meta:
        model = PeriodicInfoMessages
        fields = (
        )
