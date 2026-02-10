from django.db.models import F
from django_filters.rest_framework import FilterSet

from articles.models import New
from info_messages.filters import MsgTypeFilterMixin
from utils.filterset import SearchFilterSet


class NewRestoreFromTrashDetailFilter(FilterSet):
    """
    Фильтр восстановления из корзины
    """
    class Meta:
        model = New
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter_permission(self.request.user)
        return qs


class NewFavouritesListFilter(MsgTypeFilterMixin, SearchFilterSet):

    class Meta:
        model = New
        fields = (
            'access_type',
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter(favourites=self.request.user)
        qs = qs.annotate(author_fio=F('author__fio'))
        qs = qs.annotate(author_email=F('author__email'))
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.prefetch_related(
            'functions',
        )
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_views_count()
        return qs
