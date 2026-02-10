import logging

from celery import shared_task

from articles.models import Article
from project.celery import CeleryQueues
from users.models import User

logger = logging.getLogger(__name__)


@shared_task(queue=CeleryQueues.CELERY)
def send_event_notification(article_id, event, user_id=None, request_user_id=None):
    try:
        user = User.objects.filter(id=user_id).first()
        request_user = User.objects.filter(id=request_user_id).first()
        article = Article.objects.get(id=article_id)
        article.send_event_notification(event, user, request_user)
    except Article.DoesNotExist:
        logger.error("Не верный идентификатор задачи")
