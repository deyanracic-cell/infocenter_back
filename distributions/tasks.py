import logging

from celery import shared_task
from django.template.loader import get_template

from distributions import utils
from project.celery import CeleryQueues

logger = logging.getLogger(__name__)


@shared_task(queue=CeleryQueues.CELERY)
def distribution_task(info_message_id):
    """
    Задача выполняет рассылку.
    """
    from info_messages.models import InfoMessage
    try:
        logger.info(f'Задача выполняет рассылку:\n IM_ID:{info_message_id}')
        info_message = InfoMessage.objects.get(id=info_message_id)
        info_message.make_distribution()
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор письма", extra={
            "info_message_id": info_message_id
        })


@shared_task(queue=CeleryQueues.CELERY)
def email_notification_approvals_task(approval_id):
    """
    Задача выполняет email уведомление участников согласования.
    """
    from approvals.models import Approval
    try:
        logger.info(f'Задача выполняет email уведомление:\n APL_ID:{approval_id}')
        approval = Approval.objects.get(id=approval_id)
        approval.make_email_notification()
    except Approval.DoesNotExist:
        logger.error("Не верный идентификатор согласования", extra={
            "approval_id": approval_id
        })


@shared_task(queue=CeleryQueues.CELERY)
def task_comment_email_notification(emails: list, message: str, comment: str):
    """
    Метод для отправки отчета о новых сообщениях в чат.
    :param emails: list of email addresses
    :param message: str
    :param comment: str
    :return: None
    """
    subject = 'Новый комментарий в чате администратора “ИнфоЦентр“'
    html_template_email = get_template('emails/new_comment_notification.html')
    rendered_html = html_template_email.render(
        {
            'title': subject,
            'message': message,
            'comment': comment,
        }
    )

    engine = utils.EmailSend(
        to=emails,
        subject=subject,
        content_text='',
        content_html=rendered_html,
        service_messages=True
    )
    try:
        engine.run()
    except Exception as ex:
        logger.exception(ex)
