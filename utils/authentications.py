from django.conf import settings
from django.utils.translation import gettext_lazy as _
from jose import JWTError
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.authtoken.models import Token

from users.adfs import AdfsAccessTokenValidate
from users.models import User


class AbstractAuthentication(BaseAuthentication):
    TOKEN_PREFIX = 'TOKEN'  # Префикс токена
    CAN_FROM_PARAMS = False  # Можно использовать токен из query параметров

    def authenticate(self, request):
        """
        Процесс аутентификации такой какой и должен быть
        """
        token = self.get_token(request)
        valid_token = self.validate_token(token)

        if not valid_token:
            return
        return self.authenticate_credentials(valid_token, is_local_environment=request.is_local_environment)

    def authenticate_credentials(self, valid_token, **kwargs):
        """
        Тут переопределяем логику и делаем всё что нужно
        """
        raise NotImplementedError(".authenticate() must be overridden.")

    def get_token(self, request):
        """
        Общая логика получения токена
        """
        token_from_header = request.META.get('HTTP_AUTHORIZATION', b'')
        if token_from_header and self.is_valid_token_prefix(token_from_header):
            return token_from_header

        token_from_params = request.query_params.get('token') if self.CAN_FROM_PARAMS else None
        if token_from_params and self.is_valid_token_prefix(token_from_params):
            return token_from_params

    def validate_token(self, token_string):
        """
        Общая логика валидации
        """
        if not token_string:
            return

        auth = token_string.split()
        if not auth or auth[0].lower() != self.TOKEN_PREFIX.lower():
            return

        if len(auth) == 1:
            msg = 'Недействительный токен. Учетные данные не предоставлены.'
            raise exceptions.AuthenticationFailed(msg)
        elif len(auth) > 2:
            msg = 'Недействительный токен. Строка токена не должна содержать пробелов.'
            raise exceptions.AuthenticationFailed(msg)

        return auth[1]

    def is_valid_token_prefix(self, token_string):
        auth = token_string.split()
        return auth[0].lower() == self.TOKEN_PREFIX.lower()


class TokenAuthentication(AbstractAuthentication):

    def authenticate_credentials(self, valid_token, **kwargs):
        try:
            token = Token.objects.select_related('user').get(key=valid_token)
        except Token.DoesNotExist:
            raise exceptions.AuthenticationFailed(_('Invalid token.'))
        if not token.user.is_active:
            raise exceptions.AuthenticationFailed(_('User inactive or deleted.'))
        return (token.user, token)

    def authenticate_header(self, request):
        return 'Token'


class AuthData:

    def __init__(self, token) -> None:
        super().__init__()
        self.token = token
        self.x5_email = ''
        self.x5_email = ''
        self.last_name = ''
        self.first_name = ''
        self.middle_name = ''
        self.tn = ''
        self.post = ''
        self.post_group = ''
        self.photo = ''
        self.extra_fields = settings.ADFS_EXTRA_FIELDS
        self.username = ''
        self.fio = None

    def run(self):
        for key, service_key in self.extra_fields.items():
            setattr(self, key, self.token.get(service_key, ''))
        if self.first_name or self.middle_name or self.last_name:
            self.fio = ' '.join([self.first_name, self.middle_name, self.last_name])
        return self


class AdfsAuth(AbstractAuthentication):
    """
    Авторизация по токену ADFS
    """
    TOKEN_PREFIX = 'Bearer'

    def authenticate_credentials(self, key, **kwargs):
        is_local_environment = kwargs.get('is_local_environment', False)
        try:
            valid_token = AdfsAccessTokenValidate.get_valid_token(key, is_local_environment)
        except JWTError:
            return None
        auth_data = AuthData(token=valid_token).run()
        # Получение/создание пользователя по данным из jwt токена
        user, _ = User.create_x5_user(
            username=auth_data.username,
            email=auth_data.x5_email,
            extra=auth_data
        )
        # Привязка к пользователю профиля
        if not user.is_active:
            raise exceptions.AuthenticationFailed('Пользователь не активен')

        return user, None

    def authenticate_header(self, request):
        return 'Bearer realm=AdfsAuth'


class TokenAuthSupportQueryString(TokenAuthentication):
    """
    Extend the TokenAuthentication class to support querystring authentication
    in the form of "http://www.example.com/?token=<Token token_key>"
    """
    CAN_FROM_PARAMS = True


class AdfsAuthSupportQueryString(AdfsAuth):
    """
    Extend the AdfsAuth class to support querystring authentication
    in the form of "http://www.example.com/?token=<JWT token_key>"
    """
    CAN_FROM_PARAMS = True
