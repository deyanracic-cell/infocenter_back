from django_filters import rest_framework as filters

from utils.filterset import SearchFilterSet


class ArticleIntegrationListFilter(SearchFilterSet):
    """
    Фильтр статей
    """
    search_method = 'icontains'
    search_params = {
        'q': ['title'],
        'q_content': ['content_html']
    }
    change_date_gte = filters.DateFilter(field_name='change_dt__date', lookup_expr='gte')
    change_date_lte = filters.DateFilter(field_name='change_dt__date', lookup_expr='lte')
