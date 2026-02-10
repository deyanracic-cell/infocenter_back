import re

from django.db.models import Q
from django_filters import CharFilter, FilterSet, NumberFilter

from articles.models import Article
from users.models import User
from utils.filterset import SearchFilterSet, FullSearchFilterSet


class UserAutoCompleteFilter(SearchFilterSet):
    """
    Фильтр автокомплита статей
    """
    search_fields = ('email', 'fio')

    class Meta:
        model = User
        fields = (
        )

    @property
    def qs(self):
        qs = super().qs
        return qs.annotate_search_fields()


class UserFilter(FullSearchFilterSet):
    search_fields = ('_email', '_fio', 'username')
    leader_type = CharFilter(field_name='leader__leader_type')

    class Meta:
        model = User
        fields = (
            'role',
        )


class UsersInfoArticlesFilter(FilterSet):
    article_search_fields = ['title']
    search_method = 'icontains'
    info_search_fields = ['about']
    q = CharFilter(method='filter_search', help_text='Поиск')
    view = CharFilter(
        method='filter_view',
        help_text='Тип просматриваемой информации'
    )

    class Meta:
        model = Article
        fields = (
        )

    def filter_search(self, queryset, name, value):
        return queryset

    def filter_view(self, queryset, name, value):
        return queryset

    @property
    def qs(self):
        """В запросе используется Union, что не позволяет использовать fiter
        в конце сформированного запроса, для этого используем специальную
        логику с передачей фильтрационных параметров на уровень выше - до
        использования union.
        """
        qs = super().qs
        article_filters = Q()
        info_filters = Q()
        # текстовый поиск по вхождению
        search = self.data.get('q', False)
        if search:
            article_q_objects = Q()
            for field in self.article_search_fields:
                article_q_objects |= Q(**{f'{field}__{self.search_method}': search})
            info_q_objects = Q()
            for field in self.info_search_fields:
                info_q_objects |= Q(**{f'{field}__{self.search_method}': search})
            info_filters &= Q(info_q_objects)
            article_filters &= Q(article_q_objects)

        # фильтр по типу содержимого
        view = self.data.get('view', None)
        if view:
            data_list = set(re.split(r',\s?|\s|\s?&\s?|;\S?', view))
            is_full = not bool({'article', 'info', 'project'} ^ data_list)
            # если указаны все возможные значения, то фильтр не нужен
            if not is_full:
                view_q_list = Q()
                for value in data_list:
                    view_q_list |= Q(type=value)
                article_filters &= Q(view_q_list)

                if 'info' not in data_list:
                    # исключаем выборку ИП
                    info_filters &= Q(id__isnull=True)

        # фильтр по статусу
        status = self.data.get('status', None)
        if status:
            article_filters &= Q(status=status)
            info_filters &= Q(status=status)

        return qs.my_info_article(self.request.user, article_filters, info_filters)


class ExportUserListFilter(FilterSet):
    user_id = NumberFilter(field_name='id')

    class Meta:
        model = User
        fields = [
            'is_active',
            'role',
            'email'
        ]
