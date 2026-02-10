import json

from django.urls import reverse_lazy

from notifications.models import Notification
from notifications.tests.factories import NotificationFactory
from utils.tests import CustomViewTestCase
from notifications.choices import NotificationType, NotificationChapter


class NotificationViewTest(CustomViewTestCase):

    def test_list(self):
        self._test_list(
            reverse_lazy('notifications:list'),
            NotificationFactory(
                user=self.user,
                chapter=NotificationChapter.NEW_COMMENT
            )
        )

    def test_set_read(self):
        notification_1 = NotificationFactory(user=self.user)
        notification_2 = NotificationFactory(user=self.user)
        url = reverse_lazy('notifications:set_read')
        data = dict(ids=[notification_1.id, notification_2.id])
        qs = Notification.objects.filter(id__in=data['ids'], is_read=True)
        self.assertEqual(qs.count(), 0)
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(qs.count(), 2)

    def test_set_read_all(self):
        NotificationFactory(user=self.user, type=NotificationType.NEW_MESSAGES)
        NotificationFactory(user=self.user, type=NotificationType.NEW_TASKS)
        url = reverse_lazy('notifications:set_read_all')
        data = dict(type=NotificationType.NEW_MESSAGES)
        qs = Notification.objects.filter(user=self.user, is_read=True)
        self.assertEqual(qs.count(), 0)
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(qs.count(), 1)
