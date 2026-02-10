import datetime

from celery import shared_task

from integrations.serializers import MDMNodesRetailChain, MDMNodesType
from integrations.utils import (
    StreamMDMNodes, StreamMDMWerks, StreamGetPersData, CreateNewPost,
    SetPostsAndLeaders, StreamLeaders, CreateX5Users, StreamLeadersProcessing,
    StreamDistributionChannels, StreamMDMBranches
)
from project.celery import CeleryQueues
from users.models import User, UserEnterpriseStruct, UserEnterpriseStructType


@shared_task(queue=CeleryQueues.HIGH)
def stream_mdm_nodes_periodic_task():
    """Автозабор потока структур"""
    stream_mdm_nodes_task.delay(MDMNodesRetailChain.HARD_DISCOUNTER, MDMNodesType.RETAIL_CHAIN, 'true')


@shared_task(queue=CeleryQueues.HIGH)
def stream_mdm_werks_periodic_task():
    """Автозабор потока магазинов"""
    date_from = (datetime.datetime.now() - datetime.timedelta(days=2)).strftime(StreamMDMWerks.FILTER_DATE_FORMAT)
    stream_mdm_werks_task.delay(date_from=date_from)


@shared_task(queue=CeleryQueues.HIGH)
def stream_get_pers_data_periodic_task():
    """Автозабор потока сотрудников (второстепенный. Есть ещё основной поток, но там вроде как не все сотрудники)"""
    reg_dt = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime(StreamGetPersData.FILTER_DATE_FORMAT)
    stream_get_pers_data_task.delay(reg_dt=reg_dt)


@shared_task(queue=CeleryQueues.HIGH)
def load_channels_periodic_task():
    """Задача загрузки каналов сбыта из сервиса МДМ"""
    date_from = (datetime.datetime.now() - datetime.timedelta(days=1)).strftime(StreamMDMWerks.FILTER_DATE_FORMAT)
    StreamDistributionChannels(date_from=date_from).run()


@shared_task(queue=CeleryQueues.HIGH)
def rework_leaders_periodic_task():
    """Автозапуск обработка потока руководителей"""
    return StreamLeadersProcessing().run()


@shared_task(queue=CeleryQueues.CELERY)
def stream_mdm_nodes_task(retail_chain, node_type, active_only):
    """
    Задача на забор потока структур
    """
    return StreamMDMNodes(sap_id=retail_chain, node_type=node_type, active_only=active_only).run()


@shared_task(queue=CeleryQueues.CELERY)
def stream_mdm_werks_task(date_from):
    """
    Задача на забор потока магазинов
    date_from: 2021-11-29 00:00:00 (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    """
    return StreamMDMWerks(date_from=date_from).run()


@shared_task(queue=CeleryQueues.CELERY)
def stream_get_pers_data_task(reg_dt):
    """
    date_from: 2021-11-29 00:00:00 (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    """
    return dict(
        get_pers_data=StreamGetPersData(reg_dt=reg_dt).run(),
        create_new_posts=CreateNewPost().run(),
        set_posts_leaders=SetPostsAndLeaders().run(),
        create_x5_users=CreateX5Users().run(),
    )


@shared_task(queue=CeleryQueues.CELERY)
def stream_leaders_task(stores_ids):
    """
    Обработка потока руководителей
    """
    users = User.objects.exclude(username__icontains='-dir').values_list('id', flat=True)
    UserEnterpriseStruct.objects.filter(user_id__in=users, type=UserEnterpriseStructType.TARGET).delete()
    return dict(
            leaders_data=StreamLeaders(stores_ids=stores_ids).run(),
            create_new_posts=CreateNewPost().run(),
            set_posts_leaders=SetPostsAndLeaders().run(),
            create_x5_users=CreateX5Users().run(),
        )


@shared_task(queue=CeleryQueues.CELERY)
def stream_org_region_periodic_task():
    """
    Загрузка и обработка списка филиалов
    """
    StreamMDMBranches().run()
