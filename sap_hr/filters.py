import django_filters as filters

from sap_hr.models import EnterpriseStructure
from utils.filterset import SearchFilterSet


def enterprises(request):
    if request is None:
        return EnterpriseStructure.objects.none()
    return EnterpriseStructure.objects.filter(is_view=True)


class EnterpriseStructureFilter(SearchFilterSet):
    """
    Фильтр дерева орг. структур
    """
    search_fields = ('name', 'sap_code')
    parent_id = filters.ModelChoiceFilter(queryset=enterprises, method='filter_parent_id')

    class Meta:
        model = EnterpriseStructure
        fields = (
            'type',
        )

    @property
    def qs(self):

        qs = super().qs
        parent_id = self.data.get('parent_id', False)
        type_ = self.data.get('type', None)
        all_ = self.data.get('all', None)

        # Если в фильтре не был передан родитель - возвращаем только торговые сети
        if not parent_id:
            qs = qs.for_view()
            if not type_:
                qs = qs.retail_chain()
            else:
                if not all_:
                    qs = qs.ts5_only()  # отдаем только регионы относящиеся к ТС Пятерочка
                qs = qs.by_type(node_type=type_)
            return qs

        parent_node = EnterpriseStructure.objects.filter(id=parent_id).first()
        ids = list(parent_node.get_next_child().is_view().values_list('id', flat=True))
        qs = qs.filter(id__in=ids)
        return qs

    def filter_parent_id(self, qs, name, value: 'EnterpriseStructure'):
        return qs.filter(path__startswith=value.path)
