import logging

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from project.celery import CeleryQueues
from users.choices import UserRole
from users.models import User

logger = logging.getLogger(__name__)


@shared_task(queue=CeleryQueues.CELERY)
def update_flat_list_of_enterprise_nodes(user_id):
    user = User.objects.get(id=user_id)
    user.make_flat_enterprise_tree(save=True)


@shared_task(queue=CeleryQueues.CELERY)
def update_available_data(user_id):
    key = f'{user_id}_last_update'
    last_update = timezone.now().isoformat()
    cache.set(key, last_update, timeout=settings.CACHE_AVAILABLE_DATA_TTL)
    user = User.objects.get(id=user_id)
    user.update_available_im_list()
    user.update_available_article_list()
    user.update_available_news_list()
    user.save()
    if user.leader and user.leader.post.post_not_defined:
        user.leader.update_from_ad()


def update_flat_list_of_enterprise_nodes_users(users_ids):
    for_update = []
    users = User.objects.filter(id__in=users_ids)
    for user in users:
        user.update_available_im_list()
        user.update_available_article_list()
        user.update_available_news_list()
        for_update.append(user)
    User.objects.bulk_update(for_update, [
        'target_struct_branch_ids',
        'subscriber_struct_branch_ids',
        'available_im_ids',
        'available_article_ids',
        'available_news_ids',
    ])


@shared_task(queue=CeleryQueues.CELERY)
def periodic_update_flat_list_enterprise_nodes_all_active_users():
    last_active_date = (timezone.now() - timezone.timedelta(days=3)).date()
    users = User.objects.filter(last_login__date__gte=last_active_date, role=UserRole.STAFF)
    users_list_id = list(users.values_list('id', flat=True))
    update_flat_list_of_enterprise_nodes_users(users_list_id)


@shared_task(queue=CeleryQueues.CELERY)
def update_personal_data_from_leader():
    User.objects.update_from_leader()
