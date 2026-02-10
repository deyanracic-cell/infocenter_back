import json
from unittest.mock import patch

from django.conf import settings
from django.test import override_settings
from django.urls import reverse_lazy
from django.utils.timezone import now as tz_now, timedelta
from pytz import timezone

from approvals.choices import ApprovalRole, ApprovalStatus
from approvals.tests.factories import ApprovalFactory
from articles.choices import ArticleStatus
from articles.tests.factories import ArticleCategoryFactory
from articles.tests.factories import ArticleFactory
from dictionaries.tests.factories import CategoryFactory
from info_messages.choices import InfoMessageStatus
from info_messages.tests.factories import InfoMessageFactory
from users.tests.factories import UserFactory
from utils.tests import CustomViewTestCase


class ApprovalViewTest(CustomViewTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_root = UserFactory()
        cls.user_1 = UserFactory()
        cls.user_2 = UserFactory()

    def setUp(self) -> None:
        super().setUp()
        self.article = ArticleFactory()
        self.approval = ApprovalFactory(
            article=self.article,
            user=self.user,
            role=ApprovalRole.FROM_FUNCTION,
            need_approval=True
        )

    def test_list(self):

        self.auth_user(self.user_1)
        article = ArticleFactory(author=self.user_1)
        ApprovalFactory(
            article=article,
            user=self.user_1,
            role=ApprovalRole.FROM_FUNCTION,
            need_approval=True
        )
        url = reverse_lazy('approvals:list')
        data = dict(need_approval=True, user_type='im_approval')
        response = self.client.get(url, data=data)
        self.assertEqual(response.data['count'], 1, response.data)

        self.auth_user(self.user_2)
        url = reverse_lazy('approvals:list')
        response = self.client.get(url, data=data)
        self.assertEqual(response.data['count'], 0, response.data)

    @override_settings(CELERY_TASK_ALWAYS_EAGER=True)
    def test_im_agreed(self):
        info_message = InfoMessageFactory(author=self.user, status=InfoMessageStatus.ON_APPROVAL)
        approval1 = ApprovalFactory(
            info_message=info_message,
            user=self.user,
            role=ApprovalRole.APPROVAL_IM,
            need_approval=True,
            status=ApprovalStatus.ON_APPROVAL,
        )
        url = reverse_lazy('approvals:agreed', kwargs=dict(pk=approval1.pk))
        data = json.dumps(self._data_chage_status())
        response = self.client.post(url, data=data, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        # Нужно, что бы было несколько записей (согласований) для одного согласующего на одно и тоже Инф.Письмо
        approval2 = ApprovalFactory(
            info_message=info_message,
            user=self.user,
            role=ApprovalRole.FIN_APPROVAL_IM,
            need_approval=True,
            status=ApprovalStatus.ON_APPROVAL,
        )
        url = reverse_lazy('approvals:agreed', kwargs=dict(pk=approval2.pk))
        response = self.client.post(url, data=json.dumps(self._data_chage_status()),
                                    content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

    def test_article_agreed(self):
        article = ArticleFactory(author=self.user, status=ArticleStatus.ON_APPROVAL)
        approval = ApprovalFactory(
            article=article, user=self.user, role=ApprovalRole.FROM_FUNCTION, need_approval=True,
            status=ApprovalStatus.ON_APPROVAL,
        )
        url = reverse_lazy('approvals:agreed', kwargs=dict(pk=approval.pk))
        data = json.dumps(self._data_chage_status())
        response = self.client.post(url, data=data, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

    def test_im_on_revision(self):
        info_message = InfoMessageFactory(author=self.user, status=InfoMessageStatus.ON_APPROVAL)
        approval = ApprovalFactory(
            info_message=info_message,
            user=self.user,
            role=ApprovalRole.APPROVAL_IM,
            need_approval=True,
            status=ApprovalStatus.ON_APPROVAL,
        )
        url = reverse_lazy('approvals:on_revision', kwargs=dict(pk=approval.pk))
        data = json.dumps(self._data_chage_status())
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url, data=data, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

    def test_article_on_revision(self):
        article = ArticleFactory(author=self.user, status=ArticleStatus.ON_APPROVAL)
        approval = ApprovalFactory(
            article=article, user=self.user, role=ApprovalRole.FROM_FUNCTION, need_approval=True,
            status=ApprovalStatus.ON_APPROVAL,
        )
        url = reverse_lazy('approvals:on_revision', kwargs=dict(pk=approval.pk))
        data = json.dumps(self._data_chage_status())
        response = self.client.post(url, data=data, content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

    def _data_chage_status(self):
        plane_public_date = tz_now() + timedelta(days=5)
        return {
            'comment': 'comment',
            'plan_public_date': plane_public_date.isoformat()
        }

    def test_list_for_approval(self):
        self.auth_user(self.user_1)
        article = ArticleFactory(author=self.user_1)
        info = InfoMessageFactory(author=self.user_1, is_publish_immediately=True)
        category = CategoryFactory()
        ArticleCategoryFactory(article=article, category=category)
        info.articles.add(article)
        ApprovalFactory(
            article=article,
            user=self.user_1,
            role=ApprovalRole.FROM_FUNCTION,
            need_approval=True
        )
        ApprovalFactory(
            info_message=info,
            user=self.user_1,
            role=ApprovalRole.FIN_APPROVAL_IM,
            need_approval=True,
        )
        existed_dict = {
            "last_history_status_dt": None,
            "status": "draft",
            "get_status_display": "Черновик",
            "info_message_id": info.id,
            "article_id": None,
            "name": info.about,
            "type": "info",
            "plan_public_date": info.plan_public_date.astimezone(
                tz=timezone(settings.TIME_ZONE)
            ).isoformat(),
            "is_publish_immediately": True,
            "first_category_id": category.id
        }
        url = reverse_lazy('approvals:for_approval')
        data = dict(
            status='draft',
            view='info')
        response = self.client.get(url, data=data)
        self.assertEqual(response.data['count'], 1, response.data)
        self.assertDictEqual(existed_dict, dict(response.data['results'][0]))
