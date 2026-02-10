import logging

from celery import shared_task
from django.template.loader import get_template
from django.utils import timezone

from config.models import AsuzConfiguration, DistributionConfiguration
from distributions import utils
from project.celery import CeleryQueues
from info_messages.asuz_integrations import ASUZCreateTasks, ASUZCatalog
from info_messages.choices import InfoMessageStatus
from info_messages.models import InfoMessage, InfoMessageTask
from users.models import User
from django.db.models import Q


logger = logging.getLogger(__name__)


def make_public_info_message(info_message_id, approval_user_id=None, request_user_id=None):
    approval_user = User.objects.filter(id=approval_user_id).first()
    request_user = User.objects.filter(id=request_user_id).first()

    try:
        info_message = InfoMessage.objects.get(id=info_message_id)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор письма")
    else:
        if not approval_user and info_message.approvals.exists():
            approval_user = info_message.approvals.last().user
        if approval_user:
            logger.info(
                f"Начало процесса публикации письма ИД: {info_message_id}"
            )
            info_message.publish(approval_user, request_user)
        else:
            logger.error("Не найден согласующий пользователь")


@shared_task(queue=CeleryQueues.CELERY)
def periodic_im_publish_task():
    """
    Задача запускаемая по расписанию раз в 5 минут
    Проверяет наличие готовых для публикаций информационных писем и публикует их.
    """
    info_messages = InfoMessage.objects.ready_to_publish()
    for im in info_messages:
        make_public_info_message(info_message_id=im.id)


@shared_task(queue=CeleryQueues.CELERY)
def create_task_to_asuz(task_id):
    try:
        info_task = InfoMessageTask.objects.get(id=task_id)
        if info_task.attach_pdf_info_message:
            # обновляем PDF
            info_task.info_message.save_pdf()
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор задачи")
    else:
        try:
            config = AsuzConfiguration.get_solo()
            if not config.is_active:
                raise Exception('Функционал отключен')
            ASUZCreateTasks(task=info_task).run()

        except Exception as ex:
            info_task.status_create_to_asuz = ex
            info_task.save()
            info_task.make_email_report()
        else:
            get_and_create_subtasks_from_asuz.apply_async([task_id], countdown=60)


@shared_task(queue=CeleryQueues.CELERY)
def create_tasks_to_asus(info_message_id):
    try:
        info_message = InfoMessage.objects.get(id=info_message_id)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор письма")
    else:
        for task in info_message.info_tasks.all():
            create_task_to_asuz.delay(task_id=task.id)


@shared_task(queue=CeleryQueues.CELERY)
def load_asuz_dictionaries():
    ASUZCatalog().run()


def load_sub_tasks(info_task):
    info_task.update_status_in_progress()
    info_task.load_sub_tasks()
    info_task.make_sub_task_list()


@shared_task(queue=CeleryQueues.CELERY)
def get_and_create_subtasks_from_asuz(task_id):
    try:
        info_task = InfoMessageTask.objects.get(id=task_id)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор задачи")
    else:
        load_sub_tasks(info_task)


@shared_task(queue=CeleryQueues.CELERY)
def get_subtasks_from_asuz_and_send_to_email(task_id, email):
    info_task = InfoMessageTask.objects.get(id=task_id)
    try:
        load_sub_tasks(info_task)
        info_task.refresh_from_db()
    except Exception as e:
        info_task.send_sub_tasks_to_email(email, error=e)
    else:
        info_task.send_sub_tasks_to_email(email)


@shared_task(queue=CeleryQueues.CELERY)
def send_event_notification(info_id, event, user_id=None, request_user_id=None):
    try:
        user = User.objects.filter(id=user_id).first()
        request_user = User.objects.filter(id=request_user_id).first()
        info = InfoMessage.objects.get(id=info_id)
        info.send_event_notification(event, user=user, request_user=request_user)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор задачи")


@shared_task(queue=CeleryQueues.CELERY)
def create_based_on_another_im(info_id, user_id):
    """create new IM based on another IM"""
    try:
        info = InfoMessage.objects.get(id=info_id)
        user = User.objects.get(id=user_id)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор инфо. письма")
    except User.DoesNotExist:
        logger.error("Не верный идентификатор пользователя")
    else:
        new_info: InfoMessage = info.make_copy(is_copy_attachments=True, request_user=user)
        new_info.on_approval(request_user=user)


@shared_task(queue=CeleryQueues.CELERY)
def check_approve(info_id):
    try:
        info = InfoMessage.objects.get(id=info_id)
    except InfoMessage.DoesNotExist:
        logger.error("Не верный идентификатор инфо. письма")
    else:
        if info.status not in (InfoMessageStatus.AGREED, InfoMessageStatus.PUBLISHED):
            info.status = InfoMessageStatus.AGREED
            info.save()
            logger.info("Письмо в недопустимом статусе, производится коррекция")


@shared_task(queue=CeleryQueues.CELERY)
def resending_failed_messages():
    today = timezone.now().date()
    infos = InfoMessage.objects.active().filter(
        status=InfoMessageStatus.PUBLISHED,
        is_email=True,
        recipient_count=0,
        plan_public_date__date=today
    )
    total: int = infos.count()
    if not total:
        return
    errors = []
    successfully_sent: int = 0
    for info in infos:
        error = {
            "im_id": info.id,
            "about": info.about,
            "subject": info.get_email_subject(),
        }
        try:
            info.make_distribution()
            error["status"] = "sent"

        except Exception as e:
            error["status"] = "error"
            error["error"] = e

        else:
            successfully_sent += 1
        errors.append(error)
    conf = DistributionConfiguration.get_solo()
    emails = conf.debug_emails
    message = (
        f"<p>Обнаружены информационные сообщения, которые не были отправлены. <br>"
        f"Всего: <strong>{total}</strong>.<br>"
        f"Повторно отправлено: <strong>{successfully_sent}</strong>. </p>"
        F"<p>Если в представленной таблице статус = <code>'sent'</code>,"
        F" значит повторная отправка письма прошла успешно, <br>"
        F"иначе письмо не удалось отправить по email. Необходимо обратиться в поддержку.</p>"
    )
    send_error_notification(
        emails=emails,
        subject='Ошибка рассылки информационных сообщений',
        message=message,
        errors=errors
    )


@shared_task(queue=CeleryQueues.CELERY)
def send_error_notification(emails: list, subject: str, message: str, errors: list = None):
    """
    Метод для отправки отчета об ошибках.
    :param emails:
    :param subject:
    :param message:
    :param errors: Детальная информация об ошибках в виде списка словарей
    Словарь может содержать любой набор информации, в письме он будет выводиться в виде таблицы.
    [{
     "id": 1,
     "title": "Example"
    }]
    :return:
    """

    html_template_email = get_template('emails/errors_report.html')
    rendered_html = html_template_email.render(
        {
            'title': subject,
            'message': message,
            'errors': errors,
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


@shared_task(queue=CeleryQueues.CELERY)
def task_check_expired_info_tasks():
    qs = InfoMessageTask.objects.expired_days_ago()
    for info_task in qs:
        info: InfoMessage = info_task.info_message
        email = info.initiator.get_email()
        try:
            load_sub_tasks(info_task)
            info_task.refresh_from_db()
        except Exception as e:
            info_task.expiration_report_to_email(email, error=e)
        else:
            info_task.expiration_report_to_email(email)


@shared_task(queue=CeleryQueues.CELERY)
def resending_task_to_asuz():
    """Повторная отправка задач в случае сбоя celery."""
    today = timezone.now().date()
    yesterday = (timezone.now() - timezone.timedelta(days=1)).date()

    info_tasks = InfoMessageTask.objects.not_rejected().filter(
        info_message__status=InfoMessageStatus.PUBLISHED,
        info_message__is_delete=False,
        is_create_asuz=False)
    info_tasks = info_tasks.filter(
        Q(info_message__plan_public_date__date=today) |
        Q(info_message__plan_public_date__date=yesterday)
    )
    for info_task in info_tasks:
        create_task_to_asuz(task_id=info_task.id)
