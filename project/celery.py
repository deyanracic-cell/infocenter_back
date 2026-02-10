import os

from celery import Celery
from celery.schedules import crontab
from kombu import Queue


class CeleryQueues:

    HIGH = 'high'  # Срочные к выполнению (под ней выделен отдельный воркер)
    CELERY = 'celery'  # Общая очередь (после неё выполняется LOW)
    LOW = 'low'  # Можно обработать c опозданием

    ITEMS = (
        Queue(CELERY),
        Queue(HIGH),
        Queue(LOW),
    )


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project.settings")
app = Celery("project")
app.config_from_object("django.conf:settings", namespace="CELERY")

beat_schedule = {
    'stream_mdm_nodes_periodic_task': dict(
        # Загрузка торговых сетей, каждую субботу в 6:00
        task='integrations.tasks.stream_mdm_nodes_periodic_task',
        schedule=crontab(hour=6, minute=0, day_of_week='sat')
    ),
    'stream_org_region_periodic_task': dict(
        # Загрузка филиалов, ежедневно в 03:00
        task='integrations.tasks.stream_org_region_periodic_task',
        schedule=crontab(hour='3', minute='00')
    ),
    'stream_mdm_werks_periodic_task': dict(
        task='integrations.tasks.stream_mdm_werks_periodic_task',
        schedule=crontab(hour='4', minute='30')
    ),
    'rework_leaders_periodic_task': dict(
        task='integrations.tasks.rework_leaders_periodic_task',
        schedule=crontab(hour='4', minute='50')
    ),
    'periodic_im_publish_task': dict(
        # каждые 5 минут проверяет и публикует запланированные к публикации
        # информационные письма
        task='info_messages.tasks.periodic_im_publish_task',
        schedule=crontab(minute='*/5'),
    ),
    'periodic_update_personal_data_from_leader': dict(
        # каждые час проверяет на отсутствие данных и обновляет при необходимости
        task='users.tasks.update_personal_data_from_leader',
        schedule=crontab(hour='2', minute='30'),
    ),
    'periodic_update_flat_list_enterprise_nodes_all_active_users': dict(
        # Каждую ночь обновляет плоский список оргструктур для каждого активного пользователя
        task='users.tasks.periodic_update_flat_list_enterprise_nodes_all_active_users',
        schedule=crontab(hour='2', minute='40'),
    ),
    'periodic_resending_failed_messages': dict(
        # каждый час проверяет и в случае обнаружения не отправленных сообщений,
        # отправляет их повторно и информирует на почту отчетом
        task='info_messages.tasks.resending_failed_messages',
        schedule=crontab(minute=0, hour='*/1'),
        options={
            'expires': 60 * 30
        }
    ),
    'periodic_load_channels_periodic_task': dict(
        # Загрузка каналов сбыта, каждую субботу в 5:00
        task='users.tasks.load_channels_periodic_task',
        schedule=crontab(hour=5, minute=0, day_of_week='sat'),
    ),

}
# stream_org_region_periodic_task
app.conf.update(
    result_expires=3600,
    beat_schedule=beat_schedule,
    enable_utc=True,
    task_queues=CeleryQueues.ITEMS,
)

app.autodiscover_tasks()
