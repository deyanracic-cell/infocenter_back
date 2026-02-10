import logging

from celery import shared_task

from project.celery import CeleryQueues
from users.models import User

logger = logging.getLogger(__name__)


@shared_task(queue=CeleryQueues.CELERY)
def update_users_default_values_task():
    """
    Задача устанавливает значения флагов для пользователей на основе групп должностей.
    """
    User.objects.set_subscribe_from_postgroup()
