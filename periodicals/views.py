from periodicals.filters import InfoMessagePeriodicalsListFilter
from periodicals.models import PeriodicInfoMessages
from periodicals.serializers import (
    InfoMessagePeriodicalsListSerializer, InfoMessagePeriodicalsCreateEditSerializer,
    InfoMessagePeriodicalsDetailSerializer
)
from utils.views import MultiSerializerViewSet


class InfoMessagePeriodicalsViewSet(MultiSerializerViewSet):
    queryset = PeriodicInfoMessages.objects.all()
    filtersets = {
        'list': InfoMessagePeriodicalsListFilter,
    }
    serializers = {
        'list': InfoMessagePeriodicalsListSerializer,
        'retrieve': InfoMessagePeriodicalsDetailSerializer,
        'create': InfoMessagePeriodicalsCreateEditSerializer,
        'update': InfoMessagePeriodicalsCreateEditSerializer,
    }

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.select_related(
            'author', 'periodic_task', 'author__leader'
        ).annotate_related_info()

    def list(self, request, *args, **kwargs):
        """
        Список инфописем
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание инфописьма
        """
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр инфописьма
        """
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование инфописьма
        """
        return super().update(request, *args, **kwargs)
