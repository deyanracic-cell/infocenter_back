from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from users.models import User


class IntegrationAuth(BaseAuthentication):
    """
    Авторизация по токену ADFS
    """
    def authenticate(self, request):
        token = request.headers.get('AUTHORIZATION', '')
        if token not in settings.INTEGRATION_TOKEN:
            raise AuthenticationFailed()
        login = token.split('.')[0]
        user, is_create = User.objects.get_or_create(username=login, defaults=dict(email=f'{login}@integrations.im'))
        return (user, None)
