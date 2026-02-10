import json

from django.urls import reverse_lazy

from articles.tests.factories import ArticleCategoryFactory
from dictionaries.models import Category
from dictionaries.tests.factories import get_create_category, FunctionFactory
from utils.tests import CustomViewTestCase


class CategoryViewTest(CustomViewTestCase):

    def test_list(self):
        url = reverse_lazy('dictionaries:categories-list')
        data = {
            'name': self.generate_uniq_code(),
            'administrators': [self.user.pk, ],
            'experts': [self.user.pk, ],
        }
        create_response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(create_response, 201)

        list_response = self.client.get(url)
        self.check_status(list_response, 200)
        self.assertEqual(list_response.data[0]['data']['name'], data['name'], list_response.data)

    def test_manage(self):
        category = get_create_category(author=self.user)
        url = reverse_lazy('dictionaries:categories-manage', kwargs=dict(pk=category.pk))
        data = {'name': 'new_name', 'administrators': [self.user.pk, ], 'experts': [self.user.pk, ]}
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(response, 200)

        ArticleCategoryFactory(category=category)

        response = self.client.get(url)
        self.assertEqual(response.data['name'], data['name'], response.data)

        response = self.client.delete(url)
        self.assertFalse(Category.objects.filter(name=data['name']).exists(), response.data)

    def test_category_article_tree(self):
        category = get_create_category(author=self.user)
        ArticleCategoryFactory(category=category)
        ArticleCategoryFactory(category=category)
        url = reverse_lazy('dictionaries:categories-article_tree')
        response = self.client.get(url)
        self.check_status(response, 200)
        # self.assertEqual(response.data['name'], data['name'], response.data)

    def test_move_to_root(self):
        # Создание корневых категорий
        parent_category = self._create_category()
        parent_category2 = self._create_category()
        # Создание вложенной категории
        category = self._create_category(parent_category=parent_category.id)
        url = reverse_lazy('dictionaries:categories-manage', kwargs=dict(pk=category.pk))
        # Затем перемещение её в другую категорию
        data = {'parent_category': parent_category2.id}
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(response, 200)
        self.assertTrue(Category.objects.filter(path__startswith=parent_category2.path, pk=category.pk).exists())
        # Затем перемещение её в корень
        data = {'parent_category': None}
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(response, 200)
        self.assertTrue(Category.objects.filter(depth=1, pk=category.pk).exists())

    def _create_category(self, **kwargs):
        """
        Создание категории через ендпоинт
        """
        url = reverse_lazy('dictionaries:categories-list')
        data = {
            'name': self.generate_uniq_code(),
            'administrators': [self.user.pk, ],
            'experts': [self.user.pk, ],
        }
        if kwargs:
            data.update(kwargs)
        create_response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertTrue('id' in create_response.data, create_response.data)
        return Category.objects.filter(pk=create_response.data['id']).first()

    def test_bug_x5is_657(self):
        """
        Тест бага X5IS-657

        1. Создать 2 категории: "Категория1", "Категория2";
        2. Поменять местами
        3. Попытаться создать категорию в конце
        """
        category_1 = self._create_category(name='Категория1')
        category_2 = self._create_category(name='Категория2')
        sort_url = reverse_lazy('dictionaries:categories-change_sort')
        sort_data = [
            {'category_id': category_2.id, 'sort_order': 0},
            {'category_id': category_1.id, 'sort_order': 1},
        ]
        self.client.post(sort_url, data=json.dumps(sort_data), content_type=self.CONTENT_TYPE_JSON)
        self._create_category(name='Категория3')

    def test_bug_change_names(self):
        category_1 = self._create_category(name='Категория1')
        category_2 = self._create_category(name='Категория3')

        url = reverse_lazy('dictionaries:categories-manage', kwargs=dict(pk=category_1.pk))
        self.client.patch(url, data=json.dumps({'name': 'Категория5'}), content_type=self.CONTENT_TYPE_JSON)

        url = reverse_lazy('dictionaries:categories-manage', kwargs=dict(pk=category_2.pk))
        self.client.patch(url, data=json.dumps({'name': 'Категория0'}), content_type=self.CONTENT_TYPE_JSON)

        self._create_category(name='Категория2')


class FunctionViewTest(CustomViewTestCase):

    def test_list(self):
        url = reverse_lazy('dictionaries:functions-list')
        data = {
            'name': self.generate_uniq_code(),
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(response, 201)

        response = self.client.get(url)
        self.check_status(response, 200)
        self.assertEqual(response.data['results'][0]['name'], data['name'], response.data)

    def test_manage(self):
        function = FunctionFactory()
        url = reverse_lazy('dictionaries:functions-manage', kwargs=dict(pk=function.pk))
        data = {'name': self.generate_uniq_code()}
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.check_status(response, 200)

        response = self.client.get(url)
        self.assertEqual(response.data['name'], data['name'], response.data)

        response = self.client.delete(url)
        self.assertFalse(Category.objects.filter(name=data['name']).exists(), response.data)

    def test_autocomplete(self):
        url = reverse_lazy('dictionaries:functions-autocomplete')
        response = self.client.get(url)
        self.check_status(response, 200)
