from users.models import User
from utils.ldap_utils import CheckEmail
from django.conf import settings


def check_user_emails(emails: list) -> list:
    if settings.AD_SERVER:
        exists_emails = CheckEmail(emails).run()
    else:
        exists_emails = User.objects.filter(
            email__in=emails
        ).values_list('email', flat=True)
    return list(exists_emails)
