import time

from django.middleware.common import MiddlewareMixin
from django.db import reset_queries, connection
from django.conf import settings
from django.utils.functional import SimpleLazyObject


class DebugQuerysetsWare(MiddlewareMixin):
    EXCLUDE_URL = [
        '/admin/jsi18n/',
    ]

    def process_request(self, request):
        if settings.SQL_DEBUG:
            reset_queries()
            self.run_time = time.time()

    def process_response(self, request, response):
        if settings.SQL_DEBUG:
            url = request.path
            if url in self.EXCLUDE_URL:
                return response

            times = round(sum([float(x.get('time')) for x in connection.queries]), 3)

            strs = [
                f'sql_count: {len(connection.queries)}',
                f'sql_time: {times}',
                f'url: {url}',
            ]
            if hasattr(self, 'run_time'):
                strs.append(f'run_time: {round(time.time() - self.run_time, 3)}')
            view = getattr(response, 'renderer_context', {}).get('view')
            if view:
                strs.append(f'{view.__module__}.{view.__class__.__name__}')
            strs.append(request.method)
            print(' | '.join(strs))
        return response


def get_privacy_level(request):
    BOOLEAN_TRUE_STRINGS = ('true', 'on', 'ok', 'y', 'yes', '1')
    if not hasattr(request, 'cached_environment_level'):
        value = request.headers.get('Is-Local-Environment', '')
        try:
            value = int(value) != 0
        except ValueError:
            value = value.lower() in BOOLEAN_TRUE_STRINGS
        request.cached_environment_level = value
    return request.cached_environment_level


class PrivacyLevelMiddleware(MiddlewareMixin):
    """
    Определение уровня конфиденциальности в зависимости от типа окружения
    - локальная сеть предприятия или сеть интернет.
    Определение выполняется по признаку добавляемому в заголовок каждого
     запроса после прохождения внешнего или внутреннего шлюза(Gravitee).
    """

    def process_request(self, request):
        assert hasattr(request, 'session'), (
            "The Django authentication middleware requires session middleware "
            "to be installed. Edit your MIDDLEWARE setting to insert "
            "'django.contrib.sessions.middleware.AuthenticationMiddleware' before "
            "'django.contrib.auth.middleware.PrivacyLevelMiddleware'."
        )
        request.is_local_environment = SimpleLazyObject(lambda: get_privacy_level(request))
