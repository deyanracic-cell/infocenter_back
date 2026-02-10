import logging

from celery import shared_task

from project.celery import CeleryQueues
from users.models import User

logger = logging.getLogger(__name__)


@shared_task(queue=CeleryQueues.CELERY)
def send_report_to_email(item_id, user_id):
    """
    Задача выполняет отправление отчета об ошибке.
    """
    from bug_reports.models import PageBugReport
    try:
        logger.info(f'Задача выполняет отправление отчета об ошибке:\n PageBugReport:{item_id}')
        item = PageBugReport.objects.get(id=item_id)
        user = User.objects.get(id=user_id)
        item._send_mail(user)
    except PageBugReport.DoesNotExist:
        logger.error("Не верный идентификатор отчета об ошибке", extra={
            "item_id": item_id
        })
    except User.DoesNotExist:
        logger.error("Не верный идентификатор пользователя", extra={
            "user_id": user_id
        })
