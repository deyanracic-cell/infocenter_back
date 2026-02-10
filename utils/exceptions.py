from django.utils.translation import gettext_lazy as _
from rest_framework import exceptions as rest_exceptions

HTTP_432_HAS_PRIVACY_RESTRICTIONS = 432


class PermissionPrivacyRestrictions(rest_exceptions.APIException):
    """Исключение в случае ограничения конфиденциальности."""
    status_code = HTTP_432_HAS_PRIVACY_RESTRICTIONS
    default_detail = _('You have privacy restrictions.')
    default_code = 'privacy_restrictions'


class PageNotFoundOrHasNotPermission(rest_exceptions.NotFound):
    """Исключение если страница не найдена или не доступна по критериям
     безопасности."""
    default_detail = (
        'Страница не найдена или нет доступа к просмотру.'
        ' Проверьте настройки профиля и подписки на орг. структуры.'
    )
