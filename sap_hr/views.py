from sap_hr.filters import EnterpriseStructureFilter
from sap_hr.models import EnterpriseStructure, PostGroup
from sap_hr.serializers import EnterpriseStructureListSerializer, PostGroupListSerializer
from utils.views import MultiSerializerViewSet
from utils.paginations import LargeResultsSetPagination


class EnterpriseStructureViewSet(MultiSerializerViewSet):
    queryset = EnterpriseStructure.objects.all()
    pagination_class = LargeResultsSetPagination
    filtersets = {
        'list': EnterpriseStructureFilter,
    }
    serializers = {
        'list': EnterpriseStructureListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Дерево орг. структур
        """
        return super().list(request, *args, **kwargs)


class PostGroupViewSet(MultiSerializerViewSet):
    queryset = PostGroup.objects.all()
    serializers = {
        'list': PostGroupListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Группы должностей
        """
        return super().list(request, *args, **kwargs)
