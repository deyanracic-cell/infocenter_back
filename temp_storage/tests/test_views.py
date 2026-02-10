import json

from django.conf import settings
from django.urls import reverse_lazy

from temp_storage.tests.factories import DraftFactory
from utils.tests import CustomViewTestCase


class TempStorageViewTest(CustomViewTestCase):

    def test_aws(self):
        if settings.AWS_BUCKET_NAME:
            data = {
                'client_method': 'get_object',
                'key': self.generate_uniq_code(),
            }
            url = reverse_lazy('temp_storage:aws')
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
            self.assertEqual(response.status_code, 200, response.data)


class DraftViewTest(CustomViewTestCase):

    def test_draft_create(self):
        data = {
            "object_type": "info",
            "json": {
                "test": 123
            }
        }
        url = reverse_lazy('temp_storage:drafts')
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 201, response.data)

    def test_draft_list(self):
        draft = DraftFactory.create_batch(10)
        url = reverse_lazy('temp_storage:drafts')
        response = self.client.get(url, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.json()["count"], len(draft))

    def test_draft_edit(self):
        draft = DraftFactory()
        data = {
            "object_type": "info",
            "object_id": 14,
            "json": {
                "test": 123
            }
        }
        url = reverse_lazy('temp_storage:drafts-rud', kwargs=dict(pk=draft.pk))
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.json()['object_id'], 14, response.data)

    def test_draft_delete(self):
        draft = DraftFactory()
        url = reverse_lazy('temp_storage:drafts-rud', kwargs=dict(pk=draft.pk))
        response = self.client.delete(url, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 204, response.data)
