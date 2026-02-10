from django.urls import reverse_lazy

from articles.choices import ArticleStatus
from articles.models import Article
from articles.tests.factories import (
    ArticleFactory, NewFactory, ArticleEnterpriseStructFactory,
    ArticlePostGroupFactory
)
from sap_hr.choices import StoreTypeEnterprise, NodeTypeEnterprise
from sap_hr.models import EnterpriseStructure
from sap_hr.tests.factories import (
    PostGroupFactory, EnterpriseStructureFactory, PostFactory, LeaderFactory
)
from users.tests.factories import UserFactory, UserEnterpriseStructFactory
from utils.tests import CustomViewTestCase


class PostGroupViewTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.postgroup = PostGroupFactory()

    def test_list(self):
        self._test_list('sap_hr:post_group', self.postgroup)


class TreeViewTest(CustomViewTestCase):

    @classmethod
    def setUpClass(cls):
        """
                (1)                 (user_root)
           (1.1)   (1.2)          (1.1)     (1.2)
        (1.1.1)     (1.2.1)    (user_1)      (user_2)
        """
        super().setUpClass()
        cls.post_group = PostGroupFactory()
        cls.post = PostFactory(staff_group=cls.post_group)

        cls.user_root = UserFactory(
            leader=LeaderFactory(post=cls.post), distribution_channel_codes=['D1'])
        cls.user_1 = UserFactory(leader=LeaderFactory(post=cls.post), distribution_channel_codes=['D1'])
        cls.user_2 = UserFactory(leader=LeaderFactory(post=cls.post), distribution_channel_codes=['D1'])
        cls.enterprise_structure_root = EnterpriseStructureFactory(path='1')
        cls.enterprise_structure_1_1 = EnterpriseStructureFactory(path='1.1')
        cls.enterprise_structure_1_2 = EnterpriseStructureFactory(path='1.2')
        cls.enterprise_structure_1_1_1 = EnterpriseStructureFactory(path='1.1.1')
        cls.enterprise_structure_1_2_1 = EnterpriseStructureFactory(path='1.2.1')
        # Привязываются пользователи к дереву
        UserEnterpriseStructFactory(user=cls.user_root, enterprise_struct=cls.enterprise_structure_root)
        UserEnterpriseStructFactory(user=cls.user_1, enterprise_struct=cls.enterprise_structure_1_1_1)
        UserEnterpriseStructFactory(user=cls.user_2, enterprise_struct=cls.enterprise_structure_1_2_1)

    def test_new_permission(self):
        # Статьи
        article_1: Article = ArticleFactory(
            distribution_channel_codes=['D1'],
            status=ArticleStatus.PUBLISHED
        )
        article_2: Article = ArticleFactory(
            distribution_channel_codes=['D1'],
            status=ArticleStatus.PUBLISHED
        )
        article_3: Article = ArticleFactory(
            distribution_channel_codes=['D1'],
            status=ArticleStatus.PUBLISHED
        )
        # Новости по статьям
        NewFactory(article=article_1)
        NewFactory(article=article_2)
        NewFactory(article=article_3)
        # Привязываются статьи к дереву
        ArticleEnterpriseStructFactory(article=article_1, enterprise_struct=self.enterprise_structure_root)
        ArticleEnterpriseStructFactory(article=article_2, enterprise_struct=self.enterprise_structure_1_1)
        ArticleEnterpriseStructFactory(article=article_3, enterprise_struct=self.enterprise_structure_1_1_1)
        ArticlePostGroupFactory(article=article_1, postgroup=self.post_group)
        ArticlePostGroupFactory(article=article_2, postgroup=self.post_group)
        ArticlePostGroupFactory(article=article_3, postgroup=self.post_group)
        self.user_root.update_available_article_list(save=True)
        self.user_root.update_available_news_list(save=True)
        self.user_1.update_available_article_list(save=True)
        self.user_1.update_available_news_list(save=True)
        self.user_2.update_available_article_list(save=True)
        self.user_2.update_available_news_list(save=True)
        # Пользователь видит новости сверху вниз
        self.auth_user(self.user_root)
        response = self.client.get(reverse_lazy('articles:news:tape'))
        self.assertEqual(len(response.data['results']), 3)
        # Пользователь видит новости снизу вверх
        self.auth_user(self.user_1)
        response = self.client.get(reverse_lazy('articles:news:tape'))
        self.assertEqual(len(response.data['results']), 3)
        # Пользователь видит только новости с верхушки (т.к. находится в другом узле дерева)
        self.auth_user(self.user_2)
        response = self.client.get(reverse_lazy('articles:news:tape'))
        self.assertEqual(len(response.data['results']), 1)

    def test_enterprise_structure(self):
        EnterpriseStructure.objects.all().delete()

        enterprise_structure_chain = EnterpriseStructureFactory(
            type=NodeTypeEnterprise.RETAIL_CHAIN,
            path='1',
            sap_code='C'
        )   # type: EnterpriseStructure

        enterprise_structure_region_1 = EnterpriseStructureFactory(
            path='1.1', type=NodeTypeEnterprise.REGION
        )  # type: EnterpriseStructure

        EnterpriseStructureFactory(
            path='1.1:2',
            distribution_channel_code=StoreTypeEnterprise.Y1,
            type=NodeTypeEnterprise.MARKET,
            is_view=True
        )   # type: EnterpriseStructure

        # проверка доступа к торговой сети
        url = reverse_lazy('sap_hr:enterprise_structure')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['path'], enterprise_structure_chain.path)

        # проверка доступа к регионам (должны быть только те, у кого есть в самом конце иерархии магазины)
        url = reverse_lazy('sap_hr:enterprise_structure') + f'?parent_id={enterprise_structure_chain.id}'
        response = self.client.get(url)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['path'], enterprise_structure_region_1.path)
