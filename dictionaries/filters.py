from django_filters import rest_framework
from django_filters.rest_framework import NumberFilter

from articles.choices import ArticleType
from dictionaries.models import Category
from utils.filterset import SearchFilterSet


class DictionaryListFilter(SearchFilterSet):
    """
    Фильтр словарей
    """
    search_fields = ('name',)


class FunctionListFilter(SearchFilterSet):
    search_fields = ('name',)


class FunctionAutoCompleteFilter(SearchFilterSet):
    search_fields = ('name',)


class CategoryTreeFilter(SearchFilterSet):
    search_fields = ('name',)
    category_id = NumberFilter(method='filter_by_category_id')

    article_type = rest_framework.ChoiceFilter(choices=ArticleType.CHOICES, method='article_type_search')

    def article_type_search(self, queryset, name, value):
        return queryset

    def filter_by_category_id(self, queryset, name, value):
        item: Category = queryset.filter(id=value).first()
        if item:
            ids = list(item.get_tree(parent=item).values_list('id', flat=True))
            return queryset.filter(id__in=ids)
        return queryset.none()


class GeographyFilter(SearchFilterSet):
    search_fields = ('name', 'short_name', 'key')
