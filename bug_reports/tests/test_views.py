import json

from django.urls import reverse_lazy

from articles.tests.factories import ArticleFactory
from bug_reports.tests.factories import PageBugReportFactory
from info_messages.tests.factories import InfoMessageFactory
from utils.tests import CustomViewTestCase


class BugReportTest(CustomViewTestCase):

    def test_create(self):
        url = reverse_lazy('bug_reports:list_create')
        info_message = InfoMessageFactory()
        article = ArticleFactory()
        data = {
            'comment': self.generate_uniq_code(),
            'url_page': self.generate_uniq_code(),
            'info_message_id': info_message.id,
            'article_id': article.id,
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 201)

    def test_list(self):
        url = reverse_lazy('bug_reports:list_create')
        info_message = InfoMessageFactory()
        PageBugReportFactory(info_message=info_message)
        article = ArticleFactory()
        PageBugReportFactory(article=article)
        response = self.client.get(url,  content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 2)

    def test_update(self):
        info_message = InfoMessageFactory()
        report = PageBugReportFactory(info_message=info_message, is_processed=False)
        url = reverse_lazy('bug_reports:retrieve_update', kwargs=dict(pk=report.pk))
        data = {
            "is_processed": True
        }
        response = self.client.patch(url, data=json.dumps(data),  content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['is_processed'])
