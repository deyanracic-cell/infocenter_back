from django.conf import settings
from jose import jwt, ExpiredSignatureError
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated, APIException
from django.core.cache import cache
import requests


class AdfsValidateBase:
    CERT_KEY = settings.ADFS_CERT_KEY
    ALGORITMS = ['RS256']

    @classmethod
    def get_data(cls, url):
        if hasattr(settings, 'ADFS_CERT_KEY'):
            return settings.ADFS_CERT
        resp = requests.get(url)
        if resp.status_code != 200:
            raise APIException()
        return resp.json()

    @classmethod
    def get_public_keys(cls, is_local_environment):
        """ Get from api and save to cache for expired time."""
        if is_local_environment:
            adfs_cert_url = settings.ADFS_CERT_URL_IN
            cache_key = 'adfs_keys_in'
        else:
            adfs_cert_url = settings.ADFS_CERT_URL_OUT
            cache_key = 'adfs_keys_out'

        adfs_keys = cache.get(cache_key, None)
        if not adfs_keys:
            adfs_keys = cls.get_data(adfs_cert_url)
            cache.set(cache_key, adfs_keys, timeout=settings.CACHE_AVAILABLE_DATA_TTL)
        return adfs_keys

    @classmethod
    def get_valid_token(cls, token, is_local_environment):
        """
        Получение расшифрованного валидного токена
        """
        token_headers = jwt.get_unverified_header(token)
        public_keys = cls.get_public_keys(is_local_environment)
        rsa_key = cls.get_rsa_key(token_headers, public_keys)
        try:
            valid_token = jwt.decode(token, rsa_key, algorithms=cls.ALGORITMS, audience=settings.ADFS_AUDIENCE)
        except ExpiredSignatureError:
            raise NotAuthenticated('Срок действия подписи истек')
        except Exception:
            raise AuthenticationFailed()
        return valid_token

    @classmethod
    def get_rsa_key(cls, token_headers, public_keys):
        """
        Получение публичного ключа для валидации
        """

        for key in public_keys["keys"]:
            if key[cls.CERT_KEY] == token_headers[cls.CERT_KEY]:
                return {
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key["use"],
                    "n": key["n"],
                    "e": key["e"]
                }


class AdfsAccessTokenValidate(AdfsValidateBase):
    """
    Валидация Access токена
    """
    pass
