from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q
from django.db.models.functions import Greatest
from django_filters.rest_framework import FilterSet, CharFilter
from rest_framework.filters import OrderingFilter


class SearchFilterSet(FilterSet):
    search_fields = ()
    search_method = 'icontains'
    q = CharFilter(method='filter_search', help_text='Поиск')

    def filter_search(self, queryset, name, value):
        if value:
            q_objects = Q()
            for field in self.search_fields:
                q_objects |= Q(**{f'{field}__{self.search_method}': value})
            queryset = queryset.filter(q_objects)
        return queryset.distinct()


class FullSearchFilterSet(FilterSet):
    search_fields = ()
    q = CharFilter(method='filter_search', help_text='Поиск')

    def filter_search(self, queryset, name, value):
        if value:
            vector = SearchVector(*self.search_fields)
            query = SearchQuery(value, search_type='websearch')
            queryset = queryset.annotate(
                search=vector,
                rank=SearchRank(vector, query)
            ).filter(search__icontains=value).order_by("-rank")
        return queryset.distinct()


class TrigramSearchFilterSet(FilterSet):
    search_fields = ()
    q = CharFilter(method='filter_search', help_text='Поиск')

    def filter_search(self, queryset, name, value):
        """Полнотекстовый поиск"""
        search_text = value.strip() if value else value
        similarity_list = [TrigramWordSimilarity(search_text, field) for field in self.search_fields]
        if len(self.search_fields) > 1:
            qs = queryset.annotate(
                similarity=Greatest(*similarity_list)
            )
        else:
            qs = queryset.annotate(
                similarity=TrigramWordSimilarity(search_text, self.search_fields[0])
            )
        qs = qs.filter(
            similarity__gt=0.3
        ).order_by("-similarity")
        return qs.distinct()


class CustomOrderingFilter(OrderingFilter):
    ordering_description = 'Сортировка'
