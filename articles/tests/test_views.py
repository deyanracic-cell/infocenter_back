import json
from unittest.mock import patch

from django.urls import reverse_lazy
from django.utils import timezone

from approvals.choices import ApprovalRole
from approvals.tests.factories import ApprovalFactory
from articles.choices import AccessType, ArticleType
from articles.models import Article, New, NewView, ArticleCategory, TestQuestion
from articles.tests.factories import ArticleFactory, NewFactory, ArticleCategoryFactory, ArticleCommentFactory, \
    TestQuestionFactory, TestAnswerFactory
from dictionaries.tests.factories import FunctionFactory, get_create_category
from dictionaries.tests.factories import GeographyFactory
from info_messages.choices import InfoMessageToType
from info_messages.tests.factories import InfoMessageFactory, InfoMessageEnterpriseStructFactory
from sap_hr.choices import NodeTypeEnterprise
from sap_hr.tests.factories import EnterpriseStructureFactory, PostGroupFactory
from users.choices import UserRole
from users.tests.factories import UserFactory, UserEnterpriseStructFactory
from utils.tests import CustomViewTestCase


class ArticleViewTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.article = ArticleFactory()
        self.function = FunctionFactory()
        self.enterprise_structure = EnterpriseStructureFactory(type=NodeTypeEnterprise.RETAIL_CHAIN)
        self.category = get_create_category(author=self.user)
        self.list_url = reverse_lazy('articles:list')
        self.postgroup = PostGroupFactory()

    def test_list(self):
        self._test_list('articles:list', self.article)

    def test_favourites_list(self):
        article = ArticleFactory()
        article.favourites.set([self.user])

        url = reverse_lazy('articles:favourites_list')
        data = dict(type=ArticleType.ARTICLE)
        response = self.client.get(url, data=data)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == article.pk], [article.pk])
        self.assertEqual(response.status_code, 200)

    def test_trash_list(self):
        article = ArticleFactory(is_delete=True)
        self._test_list('articles:trash', article)

    def test_create(self):
        # Создание под админом
        article = self._test_create('articles:list', Article, 'title')
        self.assertEqual(article.enterprise_struct.count(), 1)
        self.assertEqual(article.articlepostgroup_set.count(), 1)

        # Создание от сотрудника без доступа
        staff_user = UserFactory()
        self.auth_user(staff_user)
        data = self._generate_data()
        response = self.client.post(
            reverse_lazy('articles:list'), data=json.dumps(data),
            content_type=self.CONTENT_TYPE_JSON
        )
        self.assertEqual(response.status_code, 403, response.data)

    def test_edit(self):
        article = ArticleFactory()
        ApprovalFactory(user=self.user, article=article, need_approval=True, role=ApprovalRole.FROM_FUNCTION)
        data = self._generate_data()
        data['experts'] = [
            {
                "role": "from_teach",
                "user": self.user.pk
            }
        ]
        data['access'] = 'all'
        article = self._test_edit('articles:manage', article, 'title', data)  # type: Article
        self.assertTrue(ArticleCategory.objects.filter(category=self.category, article=article).exists())
        self._test_detail('articles:manage', article, 'title')
        self.assertEqual(article.enterprise_struct.count(), 1)
        self.assertEqual(article.articlepostgroup_set.count(), 1)

        # тест ошибки должности
        url = reverse_lazy('articles:manage', kwargs=dict(pk=article.pk))
        data = {
            'title': 'Новая статья 33333',
            'content_html': 'content_html 111',
            'geography': 'tc5',
            "postgroup": [],
        }
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 400)

        # тест
        data = {
            'title': 'Новая статья 44444',
            'content_html': 'content_html 222',
            'geography': 'tc5',
            "postgroup": [1],
        }
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['id'], article.pk)
        article = Article.objects.filter(pk=response.data['id']).first()
        self.assertEqual(article.content_html, data['content_html'])

    def test_delete(self):
        self._test_delete('articles:manage', ArticleFactory())

    def _generate_data(self):
        return {
            "title": self.generate_uniq_code(),
            "content_html": "content_html",
            "type": "article",
            "access_type": "federal",
            "geography": InfoMessageToType.TC5,
            "recipient": "recipient",
            "categories": [self.category.pk],
            "functions": [self.function.pk],
            "experts": [
                {
                    "role": "from_teach",
                    "user": self.user.pk,
                    "need_approval": True,
                }
            ],
            "attachments": [
                {
                    "order_num": 2,
                    "url": "url",
                    "name": "attachment",
                    "format": "format",
                    "size": 10,
                    "about": "about",
                    "type": "attachment"
                },
                {
                    "order_num": 2,
                    "url": "url",
                    "name": "media",
                    "format": "format",
                    "size": 10,
                    "about": "about",
                    "type": "media"
                }
            ],
            'enterprise_struct': [self.enterprise_structure.pk],
            'postgroup': [self.postgroup.pk],
            'is_director_encyclopedia': True,
            'is_salesman_encyclopedia': False
        }

    def test_like(self):
        article = ArticleFactory()
        ArticleCategoryFactory(article=article)
        self._test_like('articles', article)

    def test_comments(self):
        url = reverse_lazy('articles:comments', kwargs=dict(pk=self.article.pk))
        data = {
            'comment': 'comment',
            'parent': None,
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 201, response.data)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['results'][0]['comment'], data['comment'], response.data)

    def test_autocomplete(self):
        url = reverse_lazy('articles:autocomplete')
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual(rows[0]['id'], self.article.pk)
        self.assertEqual(response.status_code, 200)

    def test_approvals_list(self):
        ApprovalFactory(article=self.article, user=self.user, role=ApprovalRole.FROM_FUNCTION, need_approval=True)
        url = reverse_lazy('articles:approvals', kwargs=dict(pk=self.article.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['results'][0]['user']['username'], self.user.username, response.data)

    def test_statuses(self):
        user = UserFactory(role=UserRole.SUPER_ADMIN)
        self.auth_user(user)
        article = ArticleFactory(author=user)
        approval = ApprovalFactory(article=article, user=user, role=ApprovalRole.FROM_FUNCTION, need_approval=True)
        url = reverse_lazy('articles:on_approval', kwargs=dict(pk=article.pk))
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)

        url = reverse_lazy('articles:agreed', kwargs=dict(pk=article.pk))
        data = dict(approval_id=approval.pk)
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        url = reverse_lazy('articles:on_actualization', kwargs=dict(pk=article.pk))
        data = dict(comment='comment')
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        article.approvals.update(need_approval=False)
        url = reverse_lazy('articles:published', kwargs=dict(pk=article.pk))
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)

    def test_retrieve(self):
        article = ArticleFactory()  # type: Article
        ArticleCategoryFactory(article=article)
        url = reverse_lazy('articles:manage', kwargs=dict(pk=article.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['id'], article.id, response.data)

    def test_test_questions(self):
        test_question = TestQuestionFactory(
            article=self.article,
            question='Сложный вопрос',
            author=self.user
        )
        url = reverse_lazy('articles:article_test_questions_list', kwargs=dict(article_id=self.article.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['results'][0]['id'], test_question.id)
        self.assertEqual(response.data['results'][0]['question'], test_question.question)

    def test_restore_from_trash(self):
        article = ArticleFactory(is_delete=True)
        NewFactory(article=article, is_delete=True)

        # отправим запрос на восстановление из корзины
        url = reverse_lazy('articles:restore_from_trash', kwargs=dict(pk=article.pk))
        response = self.client.put(url)
        self.assertEqual(response.status_code, 200, response.data)

        # в БД найдем статью
        article = Article.objects.filter(pk=article.pk).first()
        self.assertEqual(article.is_delete, False)

        # в БД найдем новости
        news = New.objects.filter(article_id=article.id).all()
        for item in news:
            self.assertEqual(item.is_delete, False)

    def test_copy(self):
        """
        Создание копии Статьи
        """
        article = ArticleFactory()
        url = reverse_lazy('articles:copy', kwargs=dict(pk=article.id))
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)
        copy = Article.objects.filter(id=response.data['id']).first()
        self.assertEqual(article.title, copy.title)


class NewViewTest(CustomViewTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.category = get_create_category(author=self.user)
        self.article = ArticleFactory(author=self.user)
        self.new = NewFactory()  # type: New
        self.function = FunctionFactory()

    def test_list(self):
        self._test_list('articles:news:list', self.new)

    def test_favourites_list(self):
        new = NewFactory()
        new.favourites.set([self.user])

        url = reverse_lazy('articles:news:favourites_list')
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == new.pk], [new.pk])
        self.assertEqual(response.status_code, 200)

    def test_trash_list(self):
        new = NewFactory(is_delete=True)
        self._test_list('articles:news:trash', new)

    def test_create(self):

        # Запрос под пользователем у которого есть все права (админ)
        user_admin = UserFactory(role=UserRole.ADMIN)
        self.auth_user(user_admin)
        self._test_create('articles:news:list', New, 'title')

        # Запрос под обычным пользователем - доступа быть не должно
        user = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user)
        NewFactory()
        url = reverse_lazy('articles:news:list')
        data = self._generate_data()
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 403, response.data)

    def test_edit(self):
        new = NewFactory()

        # Запрос под пользователем у которого есть все права (админ)
        user_admin = UserFactory(role=UserRole.ADMIN)
        self.auth_user(user_admin)
        self._test_edit('articles:news:manage', new, 'title')

        # Запрос под обычным пользователем - доступа быть не должно
        user = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user)
        url = reverse_lazy('articles:news:manage', kwargs=dict(pk=(new.pk + 1)))  # почему он делает pk-1 ????
        data = self._generate_data()
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 403, response.data)

    def test_delete(self):

        # Запрос под пользователем у которого есть все права (админ)
        user_admin = UserFactory(role=UserRole.ADMIN)
        self.auth_user(user_admin)
        self._test_delete('articles:news:manage', NewFactory())

        # Запрос под обычным пользователем - доступа быть не должно
        new = NewFactory()
        user = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user)
        url = reverse_lazy('articles:news:manage', kwargs=dict(pk=(new.pk + 1)))  # почему он делает pk-1 ????
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 403, response.data)

    def test_tape(self):
        article = ArticleFactory()
        ArticleCategoryFactory(article=article, category=self.category)
        new = NewFactory(article=article)
        new.functions.add(self.function)
        new.save()
        info_message = InfoMessageFactory()
        info_message.articles.add(article)
        info_message.save()
        es = EnterpriseStructureFactory()
        InfoMessageEnterpriseStructFactory(info_message=info_message, enterprise_struct=es)
        UserEnterpriseStructFactory(user=self.user, enterprise_struct=es)
        im_new = NewFactory(info_message=info_message)
        self._test_list('articles:news:tape', im_new)

    def test_like(self):
        self._test_like('articles:news', NewFactory())

    def test_views(self):
        # Очищаем просмотры
        NewView.objects.filter(new=self.new).delete()
        # При создании нет просмотров
        self.assertEqual(NewView.objects.filter(new=self.new).count(), 0)
        # При открытии списка создается просмотр
        self.client.get(reverse_lazy('articles:news:list'))
        self.assertEqual(NewView.objects.filter(new=self.new).count(), 1)
        # При повторном открытии списка счетчик должен оставаться прежним
        response = self.client.get(reverse_lazy('articles:news:list'))
        self.assertEqual(response.data['results'][0]['views_count'], 1, response.data)

    def _generate_data(self):
        return {
            'title': self.generate_uniq_code(),
            'recipient': 'recipient',
            'content_html': 'content_html',
            'is_view': True,
            'is_send_my_work': False,
            'geography_id': GeographyFactory(is_active=True).id,
            'plan_public_date': str(timezone.now()),
            'access_type': AccessType.REGIONAL,
            'functions': [self.function.pk]
        }

    def test_restore_from_trash(self):
        new = NewFactory(is_delete=True)

        # отправим запрос на восстановление из корзины
        url = reverse_lazy('articles:news:restore_from_trash', kwargs=dict(pk=new.pk))
        response = self.client.put(url)
        self.assertEqual(response.status_code, 200, response.data)

        # в БД найдем новость
        new = New.objects.filter(pk=new.pk).first()
        self.assertEqual(new.is_delete, False)


class ArticleCommentTest(CustomViewTestCase):
    def test_list(self):
        comment = ArticleCommentFactory()
        child_comment = ArticleCommentFactory(parent=comment)
        child_child_comment = ArticleCommentFactory(parent=child_comment)

        url = reverse_lazy('articles:comments', kwargs=dict(pk=comment.article_id))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)

        result_comment = response.data['results'][0]
        result_child_comment = result_comment['comments'][0]
        result_child_child_comment = result_child_comment['comments'][0]
        self.assertEqual(result_comment['comment'], comment.comment, response.data)
        self.assertEqual(result_child_comment['comment'], child_comment.comment, response.data)
        self.assertEqual(result_child_child_comment['comment'], child_child_comment.comment, response.data)

    def test_create(self):
        article = ArticleFactory()
        url = reverse_lazy('articles:comments', kwargs=dict(pk=article.id))
        data = {
            'comment': 'comment',
            'parent': None,
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue('permissions' in response.data, response.data)

    def test_edit(self):
        comment = ArticleCommentFactory()
        url = reverse_lazy('articles:comments_manage', kwargs=dict(article_id=comment.article_id, pk=comment.pk))
        data = {'comment': 'comment'}
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

    def test_delete(self):
        comment = ArticleCommentFactory()
        url = reverse_lazy('articles:comments_manage', kwargs=dict(article_id=comment.article_id, pk=comment.pk))
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204, response.data)


class TestQuestionViewTest(CustomViewTestCase):

    def test_list(self):
        question = TestQuestionFactory()
        response = self.client.get(reverse_lazy(
            'articles:article_test_questions_list', kwargs=dict(article_id=question.article_id)))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'][0]['question'], question.question, response.data)

    def test_create_edit(self):
        question = TestQuestionFactory()
        article_id = question.article_id
        answer_1 = TestAnswerFactory(test_question=question, is_true=True)
        answer_2 = TestAnswerFactory(test_question=question, is_true=False)

        data = [
            {
                'id': question.id,
                'question': 'Редактирование вопроса',
                'type': question.type,
                'answer_type': question.answer_type,
                'answers': [
                    {
                        'id': answer_1.id,
                        'answer': answer_1.answer,
                        'is_true': answer_1.is_true,
                    },
                    {
                        'id': answer_2.id,
                        'answer': answer_2.answer,
                        'is_true': answer_2.is_true,
                    }
                ]
            },
            {
                'question': 'Создание вопроса',
                'type': ['qualify', 'evaluate'],
                'answer_type': 'one',
                'answers': [
                    {'is_true': True, 'answer': 'Правильный ответ'},
                    {'is_true': False, 'answer': 'Не правильный ответ'},
                ],
            }
        ]

        url = reverse_lazy('articles:article_test_questions_list', kwargs=dict(article_id=article_id))
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        questions_from_db = TestQuestion.objects.filter(article_id=article_id).all()
        self.assertEqual(len(questions_from_db), 2)

        check_1 = set(x['question'] for x in data)
        check_2 = set(x.question for x in questions_from_db)
        self.assertEqual(check_1, check_2)

    def test_read(self):
        """
        Тест чтения тестового вопроса
        """
        question = TestQuestionFactory()
        TestAnswerFactory(test_question=question, is_true=True)
        TestAnswerFactory(test_question=question, is_true=False)
        response = self.client.get(reverse_lazy(
            'articles:article_test_questions_manage',
            kwargs=dict(article_id=question.article_id, pk=question.id))
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['question'], question.question, response.data)
