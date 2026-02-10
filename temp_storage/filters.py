from django_filters.rest_framework import FilterSet, BooleanFilter
from temp_storage.models import Draft


class DraftFilter(FilterSet):
    no_object_id = BooleanFilter(lookup_expr='isnull', field_name='object_id')

    class Meta:
        model = Draft
        fields = (
            'object_type',
            'object_id',
            'author_id'
        )
