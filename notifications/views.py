from notifications.filters import NotificationListFilterSet
from notifications.models import Notification
from notifications.serializers import (
    NotificationListSerializer,
    NotificationSetReadSerializer,
    NotificationSetReadAllTypeSerializer
)
from utils.views import MultiSerializerViewSet


class NotificationViewSet(MultiSerializerViewSet):
    queryset = Notification.objects.all()
    filtersets = {
        'list': NotificationListFilterSet,
    }
    serializers = {
        'list': NotificationListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список уведомлений
        """
        return super().list(request, *args, **kwargs)


class NotificationSetReadViewSet(MultiSerializerViewSet):
    queryset = Notification.objects.all()

    serializers = {
        'set_read': NotificationSetReadSerializer,
        'set_read_all': NotificationSetReadAllTypeSerializer,
    }

    def set_read(self, request, *args, **kwargs):
        """
        Отметить уведомления прочитанными
        """
        valid_data = self.get_valid_data()
        self.request.user.notifications.new_only().filter(
            id__in=valid_data['ids']
        ).set_as_read()
        return self.get_response({"status": "success"})

    def set_read_all(self, request, *args, **kwargs):
        """
        Отметить все уведомления прочитанными
        """
        valid_data = self.get_valid_data()
        notification_type = valid_data['type']
        self.request.user.notifications.filter(
            type=notification_type
        ).new_only().set_as_read()
        return self.get_response({"status": "success"})
