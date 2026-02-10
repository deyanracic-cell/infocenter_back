import json

from django.db.models import Model
from django.urls import reverse_lazy
from django.test import override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from users.choices import UserRole
from users.models import User
from utils.utils import generate_uniq_code


@override_settings(SQL_DEBUG=False)
class TestCaseBase(APITestCase):
    """
    Базовый (без авторизации)
    """
    CONTENT_TYPE_JSON = 'application/json'

    def check_status(self, response, status):
        self.assertEqual(response.status_code, status, response.data)

    def generate_uniq_code(self):
        return generate_uniq_code()


class WithLoginTestCase(TestCaseBase):
    """
    С авторизацией
    """
    @classmethod
    def setUpClass(cls):
        user, is_create = User.objects.get_or_create(username='admin')
        if is_create:
            user.role = UserRole.SUPER_ADMIN
            user.set_password('admin')
            user.save()
        cls.user = user
        cls.token, _ = Token.objects.get_or_create(user=user)
        super().setUpClass()

    def setUp(self) -> None:
        self.auth_user(self.user)
        super().setUp()

    def auth_user(self, user):
        """
        Авторизация
        """
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')


class CustomViewTestCase(WithLoginTestCase):

    def _test_list(self, url, object):
        if ':' in url:
            url = reverse_lazy(url)
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == object.pk], [object.pk])
        self.assertEqual(response.status_code, 200)

    def _test_create(self, url_name, model, check_field, status_code=201):
        url = reverse_lazy(url_name)
        data = self._generate_data()
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, status_code, response.data)
        object = model.objects.filter(pk=response.data['id']).first()
        self.assertEqual(getattr(object, check_field), data[check_field])
        return object

    def _test_response_create(self, url_name, status_code=201, data=None):
        url = reverse_lazy(url_name)
        if data is None:
            data = self._generate_data()
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, status_code, response.data)
        return response

    def _test_detail(self, url_name: str, object: 'Model', check_field: str = 'id'):
        url = reverse_lazy(url_name, kwargs=dict(pk=object.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(getattr(object, check_field), response.data[check_field])

    def _test_edit(self, url_name: str, object: 'Model', check_field: str = None, data=None):
        url = reverse_lazy(url_name, kwargs=dict(pk=object.pk))
        if data is None:
            data = self._generate_data()
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        object = type(object).objects.filter(pk=response.data['id']).first()
        if check_field:
            self.assertEqual(getattr(object, check_field), data[check_field])
        return object

    def _test_delete(self, url_name, object):
        url = reverse_lazy(url_name, kwargs=dict(pk=object.pk))
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204, response.data)
        qs = type(object).objects.filter(pk=object.pk, is_delete=False)
        self.assertIsNone(qs.first())

    def _test_full_delete(self, url_name, object, status_code=204):
        url = reverse_lazy(url_name, kwargs=dict(pk=object.pk))
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status_code, response.data)
        if response.status_code == 204:
            qs = type(object).objects.filter(pk=object.pk)
            self.assertIsNone(qs.first())

    def _test_like(self, module_name, object):
        like_url = reverse_lazy(f'{module_name}:like', kwargs=dict(pk=object.pk))
        manage_url = reverse_lazy(f'{module_name}:manage', kwargs=dict(pk=object.pk))
        dislike_url = reverse_lazy(f'{module_name}:dislike', kwargs=dict(pk=object.pk))
        remove_dislike_url = reverse_lazy(f'{module_name}:remove_dislike', kwargs=dict(pk=object.pk))

        # Ставим лайк
        response = self.client.post(like_url)
        self.assertEqual(response.status_code, 200, response.data)
        # Проверка количества лайков
        response = self.client.get(manage_url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['likes_count'])
        # Ставим дизлайк
        response = self.client.post(dislike_url)
        self.assertEqual(response.status_code, 200, response.data)
        # Проверка количества лайков и дизлайков
        response = self.client.get(manage_url)
        self.assertFalse(response.data['likes_count'])
        self.assertTrue(response.data['dislikes_count'])
        # Убираем дизлайк
        response = self.client.post(remove_dislike_url)
        self.assertEqual(response.status_code, 200, response.data)
        # Проверка количества лайков
        response = self.client.get(manage_url)
        self.assertFalse(response.data['dislikes_count'])

    def _generate_data(self):
        pass
