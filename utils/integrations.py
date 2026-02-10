from abc import ABC, abstractmethod

import requests
from django.conf import settings
from requests.exceptions import ConnectTimeout
from rest_framework.exceptions import ValidationError
from rest_framework.settings import api_settings


class IntegrationBase(ABC):
    PATH = None
    HOST = None

    BASIC_AUTH = None
    HEADERS = None
    METHOD = 'get'
    SUCCESS_CODE = 200

    @abstractmethod
    def run(self):
        ...

    def get_url(self):
        return f"{self.HOST}{self.PATH}"

    def get_params(self):
        return {}

    def get_data(self):
        return self.send_request(
            url=self.get_url(),
            params=self.get_params(),
            auth=self.BASIC_AUTH,
            headers=self.HEADERS,
        )

    def send_request(self, url, params, auth, headers=None, data=None):

        request_method = getattr(requests, self.METHOD)

        try:
            response = request_method(
                url=url,
                data=data,
                params=params,
                auth=auth,
                timeout=settings.STREAM_TIMEOUT,
                verify=False,
                headers=headers
            )
        except ConnectTimeout:
            raise ValidationError({
                api_settings.NON_FIELD_ERRORS_KEY: f'Сервис не отвечает: {url}'
            }, code='invalid')
        if response.status_code != self.SUCCESS_CODE:
            raise ValidationError({
                api_settings.NON_FIELD_ERRORS_KEY: response.content,
                'params': params,
                'url': url,
            }, code='invalid')
        return response.json()

    def load_pages_stream(self, url, auth, params, headers=None, size=500, page=1):
        """
        Загрузка всех страниц
        """
        params['page'] = page
        params['page_size'] = size
        data = self.send_request(url=url, params=params, auth=auth, headers=headers)
        items = data['results']
        if data['tasks_count'] > (size * page):
            items.extend(
                self.load_pages_stream(
                    url=url, auth=auth, params=params, headers=headers,
                    size=size, page=page + 1)
            )
        return items


class JWTAuth(IntegrationBase):
    """Авторизация по JWT."""
    AUTH_URL = None
    HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}
    JWT_CLIENT_ID = None
    JWT_CLIENT_SECRET = None
    GRANT_TYPE = "client_credentials"
    METHOD = 'post'

    def get_url(self):
        assert self.AUTH_URL
        return self.AUTH_URL

    def prepare_data(self):
        data = {
            "client_id": self.JWT_CLIENT_ID,
            "client_secret": self.JWT_CLIENT_SECRET,
            "grant_type": self.GRANT_TYPE,
        }
        return data

    def get_data(self):
        return self.send_request(
            url=self.get_url(),
            data=self.prepare_data(),
            params=[],
            auth=self.BASIC_AUTH,
            headers=self.HEADERS,
        )

    def run(self):
        data = self.get_data()
        return data
