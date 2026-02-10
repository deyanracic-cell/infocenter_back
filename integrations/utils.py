import datetime
import json
import logging
from typing import Union, Tuple, Callable, List  # noqa

import requests
from django.conf import settings
from django.db import models
from django.db import transaction
from django.db.models import F, Q
from django.utils.timezone import now as tz_now
from requests.exceptions import ConnectTimeout
from rest_framework.exceptions import ValidationError
from rest_framework.settings import api_settings

from integrations.models import SecondaryStream
from sap_hr.choices import LeaderType, NodeTypeEnterprise
from sap_hr.models import Node, EnterpriseStructure, Leader, Store, Post, SaleChannel, PostGroup
from users.choices import UserEnterpriseStructType
from users.models import User, UserEnterpriseStruct
from utils.integrations import JWTAuth

stream_logger = logging.getLogger('streams')


def send_stream_request(url, params, auth, headers=None, method='get'):
    """
    Запрос на поток
    """
    stream_logger.info(f'send_stream_request:params:{params}')
    request_method = getattr(requests, method)
    try:
        response = request_method(
            url=url,
            params=params,
            auth=auth,
            timeout=settings.STREAM_TIMEOUT,
            verify=False,
            headers=headers
        )
        stream_logger.info(f'send_stream_request:params:{params}:success')
    except ConnectTimeout:
        raise ValidationError({
            api_settings.NON_FIELD_ERRORS_KEY: f'Сервис не отвечает: {url}'
        }, code='invalid')
    if response.status_code != 200:
        raise ValidationError({
            api_settings.NON_FIELD_ERRORS_KEY: response.content,
            'params': params,
            'url': url,
        }, code='invalid')
    return json.loads(response.text)


def load_pages_stream(url, auth, filter_data, headers=None, size=500, page=1):
    """
    Загрузка потока всех страниц
    """
    filter_data['page'] = page
    filter_data['size'] = size
    data = send_stream_request(url=url, params=filter_data, auth=auth, headers=headers)
    items = data['items']
    if data['total'] > (size * page):
        items.extend(
            load_pages_stream(
                url=url, auth=auth, filter_data=filter_data, headers=headers,
                size=size, page=page + 1)
        )
    return items


class StreamSimpleBase:
    URL = None  # endpoint источника
    BASIC_AUTH = None  # авторизация источника
    SERVER = None  # сервер источника (задается в настройках)
    HEADERS = None  # заголовки
    model = None  # Модель таблицы (которую обновляем)
    uniq_field_name = None  # Название уникального поля в таблице
    uniq_json_name = None  # Название уникального поля в поступающем json
    fields = (  # Маппинг полей или можно самому переопределить get_data_dict
        ('', ''),
        ('', lambda x: x),
    )  # type: Union[str, Tuple[str, Callable]]

    def run(self):
        """
        Запуск алгоритма стягивания данных
        """
        stream_logger.info('StreamSimpleBase:run')
        if not self.SERVER and self.URL:
            stream_logger.info('not_found:SERVER')
            return

        items = self.get_items()
        qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
        objects = (x for x in list(qs))
        exists_codes = qs.values_list(self.uniq_field_name, flat=True)
        create_count = self.create(exists_codes, items.values())
        update_count = self.update(objects, items)

        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
        )

    def get_items(self) -> dict:
        stream_data = self.get_stream_data()
        return {item[self.uniq_json_name]: item for item in stream_data}

    def get_stream_data(self) -> list:
        return []

    def create(self, exists_codes, data_list):
        for_create = [
            self.model(**self.get_data_dict(item))
            for item in data_list if item[self.uniq_json_name] not in exists_codes
        ]
        if for_create:
            self.model.objects.bulk_create(for_create, ignore_conflicts=True, batch_size=10000)
        return len(for_create)

    def update(self, objects, items):
        for_update = []
        for object_ in objects:
            item = items[getattr(object_, self.uniq_field_name)]
            change = self.change_by_params(object_, self.get_data_dict(item))
            if change:
                for_update.append(object_)
        if for_update:
            names = self.get_data_dict(item).keys()
            self.model.objects.bulk_update(for_update, names, batch_size=10000)
        return len(for_update)

    def get_data_dict(self, item):
        try:
            return {
                field_name: str_or_callable(item) if callable(str_or_callable) else item[str_or_callable]
                for field_name, str_or_callable in self.fields
            }
        except Exception as ex:
            stream_logger.info(f'item:{item}:{ex}')
            raise ex

    def change_by_params(self, object_, item):
        change = False
        for name, value in item.items():
            if getattr(object_, name) != value:
                stream_logger.info(f'change_by_params:name:{name}:{getattr(object_, name)}:{value}')
                setattr(object_, name, value)
                change = True
        return change


class StreamGetPersData(StreamSimpleBase):
    SERVER = settings.MS_SERVER
    URL = f'{SERVER}/api/get_pers_data_ideal_store'
    BASIC_AUTH = requests.auth.HTTPBasicAuth(settings.MS_USER, settings.MS_PASSWORD)
    FILTER_DATE_FORMAT = "%d.%m.%Y %H:%M:%S"
    model = Leader
    uniq_field_name = 'tn'
    uniq_json_name = 'tabnumber'
    fields = (
        ('tn', 'tabnumber'),
        ('main_tn', 'tabnumbermain'),
        ('fio', 'empl_fullname'),
        ('stell_code', 'type_staff_code'),
        ('stell_text', 'type_staff_name'),
        ('email', 'empl_email'),
        ('phone', 'empl_phone'),
        ('gender', 'empl_gender'),
        ('user_login', lambda x: x['adlogin'].lower() if x['adlogin'] else None),
        ('from_ad', lambda x: False),
    )  # type: Union[str, Tuple[str, Callable]]

    def __init__(self, reg_dt, batch_size=10000) -> None:
        self.reg_dt = reg_dt
        self.batch_size = batch_size

    def run(self):
        stream_logger.info('StreamGetPersData:run:reg_dt:{self.reg_dt}')
        if not self.SERVER:
            stream_logger.info('not_found:SERVER')
            return
        try:
            items = self.get_items()
            self.save_stream_data(items)  # сохраняем ответ для анализа
            items = self.only_office(items)  # оставляем только офисных работников
            qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
            exists_codes = set(qs.values_list(self.uniq_field_name, flat=True))
            create_count = self.create(exists_codes, items.values())
            qs_list = list(qs)
            update_count = 0
            batches = (qs_list[i:i + self.batch_size] for i in range(0, len(qs_list), self.batch_size))
            for batch in batches:
                update_count += self.update(batch, items)
            # обновляем данные у пользователей
            qs.update_users_personal_data()
            result = dict(
                all_count=len(items),
                create_count=create_count,
                update_count=update_count,
            )
            # помечаем данные потока как обработанные
            self.stream_data_mark_done()
            stream_logger.info(f'StreamGetPersData:run:result:{result}')
        except Exception as ex:
            stream_logger.info(f'StreamGetPersData:run:error:reg_dt:{self.reg_dt}:ex:{ex}')
            raise ex
        return result

    def get_items(self) -> dict:
        stream_data = self.get_stream_data()
        return {item[self.uniq_json_name]: item for item in stream_data}

    def stream_data_mark_done(self):
        request_dt = datetime.datetime.strptime(self.reg_dt, self.FILTER_DATE_FORMAT).astimezone()
        stream_data = SecondaryStream.objects.filter(request_dt=request_dt)
        stream_data.update(is_done=True)

    def only_office(self, items: dict) -> dict:
        office_post_codes = list(Post.objects.get_office_positions().values_list('code', flat=True))
        filtered_items = dict()
        for key, item in items.items():
            if 'type_staff_code' not in item or not item.get('adlogin'):
                continue
            if item['type_staff_code'] not in office_post_codes:
                # пропускаем если должность не офисная
                continue
            if item['tabnumber'] != item.get('tabnumbermain'):
                # пропускаем если должность не основная
                continue
            filtered_items.update({key: item})
        return filtered_items

    def get_stream_data(self) -> list:
        return send_stream_request(url=self.URL, params=dict(reg_dt=self.reg_dt), auth=self.BASIC_AUTH)

    def save_stream_data(self, data):
        SecondaryStream.objects.all().delete()
        SecondaryStream.objects.bulk_create(
            [
                SecondaryStream(
                    request_dt=datetime.datetime.strptime(self.reg_dt, self.FILTER_DATE_FORMAT).astimezone(),
                    json=row,
                    is_done=False
                ) for row in data.values()
            ],
            batch_size=10000
        )

    def create(self, exists_codes, data_list):
        for_create = [
            self.model(**self.get_data_dict(item))
            for item in data_list if item[self.uniq_json_name] not in exists_codes
        ]
        if for_create:
            self.model.objects.bulk_create(for_create, ignore_conflicts=True, batch_size=10000)
        return len(for_create)


class ORGAuth(JWTAuth):
    AUTH_URL = settings.ORG_AUTH_URL
    JWT_CLIENT_ID = settings.ORG_JWT_CLIENT_ID
    JWT_CLIENT_SECRET = settings.ORG_JWT_CLIENT_SECRET


class MDMBase(StreamSimpleBase):
    HEADERS = {}

    def make_auth(self):
        auth_data = ORGAuth().run()
        token = auth_data['access_token']
        self.HEADERS.update({'Authorization': f'Bearer {token}'})


class StreamMDMNodes(MDMBase):
    SERVER = settings.MDM_NODES_SERVER
    URL = f'{SERVER}/api/v1/nodes'
    HEADERS = {}
    model = Node
    uniq_field_name = 'sap_code'
    uniq_json_name = 'sap_id'

    def __init__(self, sap_id, node_type, active_only) -> None:
        self.sap_id = sap_id
        self.node_type = node_type
        self.active_only = active_only
        self.make_auth()

    def run(self):
        stream_logger.info('StreamMDMNodes:run')
        if not self.SERVER and self.URL:
            stream_logger.info('not_found:SERVER')
            return

        items = self.get_items()
        qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
        objects = (x for x in list(qs))
        exists_codes = qs.values_list(self.uniq_field_name, flat=True)
        create_count = self.create(exists_codes, items.values())
        update_count = self.update(objects, items)

        UpdateEnterprise(type_=self.node_type, ids=qs.values_list('pk', flat=True)).run()

        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
        )

    def get_stream_data(self):
        filter_data = {
            'sap_id': self.sap_id,
            'node_type': self.node_type,
            'active_only': self.active_only,
            'meta': 'false',
        }
        return load_pages_stream(
            url=self.URL,
            auth=self.BASIC_AUTH,
            filter_data=filter_data,
            headers=self.HEADERS
        )

    def get_data_dict(self, item):
        try:
            return dict(
                mdm_code=item['mdm_id'],
                sap_code=item['sap_id'],
                name=item['title'],
                node_type=item['node_type'],
                path=item['path'],
                is_active=not item['close_date'],
            )
        except Exception as ex:
            stream_logger.info(f'item:{item}:{ex}')
            raise ex


class StreamDistributionChannels(MDMBase):
    """Каналы дистрибуции Раз в неделю"""
    SERVER = settings.MDM_NODES_SERVER
    URL = f'{SERVER}/api/v1/catalogs/distribution_channels'
    FILTER_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
    model = SaleChannel
    uniq_field_name = 'code'
    uniq_json_name = 'mdm_id'
    fields = (
        ('code', 'mdm_id'),
        ('name', 'name'),
        ('profile', 'profile'),
        ('is_active', lambda x: not x['is_archive']),
    )

    def __init__(self, date_from=None, date_to=None):
        self.date_from = date_from
        self.date_to = date_to
        self.make_auth()

    def run(self):
        stream_logger.info('StreamMDMNodes:run')
        if not self.SERVER:
            stream_logger.info('not_found:SERVER')
            return
        items = self.get_items()
        qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
        objects = (x for x in list(qs))
        exists_codes = qs.values_list(self.uniq_field_name, flat=True)
        create_count = self.create(exists_codes, items.values())
        update_count = self.update(objects, items)
        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
        )

    def get_stream_data(self):
        # without params
        filter_data = {
            'date_from': self.date_from,
            'date_to': self.date_to,
        }
        return load_pages_stream(
            url=self.URL, auth=self.BASIC_AUTH, filter_data=filter_data,
            headers=self.HEADERS
        )


class StreamMDMWerks(MDMBase):
    SERVER = settings.MDM_NODES_SERVER
    URL = f'{SERVER}/api/v1/werks'
    FILTER_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
    model = Store
    uniq_field_name = 'store_code'
    uniq_json_name = 'sap_id'

    def __init__(self, date_from, date_to=None) -> None:
        self.date_from = date_from
        self.date_to = date_to
        self.make_auth()

    def run(self):
        stream_logger.info('StreamMDMWerks:run')
        if not self.SERVER and self.URL:
            stream_logger.info('not_found:SERVER')
            return

        items = self.get_items()
        qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
        objects = (x for x in list(qs))
        exists_codes = qs.values_list(self.uniq_field_name, flat=True)
        create_count = self.create(exists_codes, items.values())
        update_count = self.update(objects, items)

        UpdateEnterprise(type_=NodeTypeEnterprise.MARKET, ids=qs.values_list('pk', flat=True)).run()

        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
        )

    def get_stream_data(self):
        filter_data = {
            'date_from': self.date_from,
            'date_to': self.date_to,
            'meta': 'true',
            'network_id': 'C'
        }
        if self.date_to:
            filter_data['date_to'] = self.date_to
        return load_pages_stream(
            url=self.URL, auth=self.BASIC_AUTH, filter_data=filter_data,
            headers=self.HEADERS, size=100
        )

    def get_data_dict(self, item):
        try:
            meta_data = item['meta_data']
            channel = meta_data.get('SALES_CHANNEL')
            mvz = meta_data.get('MVZ')
            channel_code = channel['MDM_ID'] if channel else None
            distribution_channel_code = channel_code
            cfo_data = item['cfo']
            filial = cfo_data['meta_data']['FILIAL']
            return dict(
                change_dt=tz_now(),
                store_code=item['sap_id'],
                store_name=item['title'],
                store_status=item['status'],
                store_email=item['email'],
                network_code=meta_data['NETWORK']['MDM_ID'] if meta_data.get('NETWORK') else None,
                cfo_code=meta_data['CFO']['MDM_ID'] if meta_data.get('CFO') else None,
                mvz_code=mvz['MDM_ID'] if mvz and mvz != 'None' else None,
                mvp_code=item['mvp'],
                distribution_channel_code=distribution_channel_code,
                node_path=f'991.{filial}' if filial else None,
                open_date_plan=self.to_date(meta_data.get('PLAN_OPEN_DATE')),
                close_date_plan=self.to_date(meta_data.get('PLAN_CLOSE_DATE')),
                open_date_fact=self.to_date(item['fact_open_date']),
                close_date_fact=self.to_date(item['fact_close_date']),
                is_new_concept=bool(meta_data['NEW_CONCEPT'] == 'Да') if 'NEW_CONCEPT' in meta_data else None,
                employees_json=cfo_data['employees'],
            )
        except Exception as ex:
            stream_logger.error(f'item:{item}:{ex}')
            raise ex

    def to_date(self, value):
        if not value or value == 'None':
            return None
        try:
            return datetime.datetime.strptime(value, '%Y-%M-%d').date()
        except ValueError as ex:
            stream_logger.error(f'date_from:{self.date_from}:date_to:{self.date_to}:value:{value}:ex:{ex}')
            return None


class StreamLeaders(StreamSimpleBase):
    model = Leader
    uniq_field_name = 'tn'
    uniq_json_name = 'PERNR'

    def __init__(self, stores_ids) -> None:
        self.stores_ids = stores_ids
        self.sap_codes_mapper = {}

    def run(self):
        qs = Store.objects.filter(id__in=self.stores_ids)
        items = {}
        for store in qs:
            items.update(self.get_items(store))
        return self.save(items)

    def extract_sap_codes(self, qs):
        existed_codes = qs.values_list('user_login', 'sap_codes_list')
        for username, sap_codes in existed_codes:
            sap_codes = self.sap_codes_mapper.get(username) or set()
            sap_codes.update(sap_codes)
            self.sap_codes_mapper[username] = sap_codes

    def save(self, items: dict):
        # получаем все json
        ts = list(items.keys())
        qs = self.model.objects.filter(tn__in=ts)
        objects = (x for x in list(qs))
        exists_codes = set(qs.values_list('tn', flat=True))
        self.extract_sap_codes(qs)
        with transaction.atomic(durable=True):
            create_count = self.create(exists_codes, items.values())
            update_count = self.update(objects, items)

        # обновляем данные у пользователей
        with transaction.atomic(durable=True):
            qs.update_users_personal_data()
        update_targets = self.update_targets()
        # Обновляем статус выполнения выгрузки
        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
            update_targets=update_targets,
        )

    def update_sap_codes(self, username, sap_code):
        sap_codes: set = self.sap_codes_mapper.get(username) or set()
        sap_codes.add(sap_code)
        self.sap_codes_mapper[username] = sap_codes

    def is_main_post(self, item):
        tn = item[self.uniq_json_name]
        main_tn = item.get('HPERN')
        if tn and not main_tn:
            return True
        if tn and (main_tn == tn):
            return True
        return False

    def get_items(self, store) -> dict:
        # извлекаем все ТН
        json_list = store.employees_json
        store_code = store.store_code
        json_dict = {}
        if not isinstance(json_list, list):
            return json_dict

        for item in json_list:
            tn = item[self.uniq_json_name]
            username = item.get('USRID').lower() if item.get('USRID') else None
            self.update_sap_codes(username, store_code)
            if self.is_main_post(item):
                json_dict[tn] = item
        return json_dict

    def update_targets(self):
        return SetTargetsToUser(
            user_list=list(self.sap_codes_mapper.keys())
        ).run()

    def get_data_dict(self, data):
        username = data.get('USRID').lower() if data.get('USRID') else None
        sap_codes = self.sap_codes_mapper.get(username) or set()
        return dict(
            main_tn=data.get('HPERN'),
            tn=data[self.uniq_json_name],
            fio=data.get('FIO', ''),
            role=data['ROLE_ID'],
            stell_code=data['STELL_ID'],
            stell_text=data['STELL_TXT'],
            employ_percent=data['PROZT'],
            email=data.get('EMAIL'),
            phone=data.get('MOBILE_PHONE'),
            gender=data.get('SEX', ''),
            user_login=username,
            leader_type=self.get_leader_type(data['ROLE_ID']),
            from_ad=False,
            sap_codes_list=list(sap_codes)
        )

    def get_leader_type(self, role):
        if role in ["РНП", "РД", "TM"]:
            return LeaderType.REGION
        return LeaderType.WERK


class CreateNewPost:
    """
    Создание новых должностей
    """
    def run(self):
        # Получить все новые должности
        items = Leader.objects.exclude(
            stell_code__in=Post.objects.values_list('code', flat=True)
        ).values('stell_code', 'stell_text').distinct()
        default_post_group = PostGroup.objects.get_default_postgroup()
        for_create = [
            Post(
                code=item['stell_code'],
                name=item['stell_text'],
                staff_group=default_post_group
            )
            for item in items
        ]
        if for_create:
            Post.objects.bulk_create(for_create)
        return dict(
            posts_count=len(for_create)
        )


class SetPostsAndLeaders:
    """
    Связывание пользователей/руководителей/должностей
    """

    def run(self):
        return dict(
            users_count=self.update_users(),
            leaders_count=self.update_leaders(),
        )

    def update_users(self):
        """На тот случай если имело место переименование пользователя или лидера,
        осуществляем проверку и удаление таких связей.
        Так как они нарушают уникальность в случае совпадения с другими логинами."""
        users_with_stranger_leaders = User.objects.filter(
            ~Q(username=F('leader__user_login')),
            leader__user_login__isnull=False
        )
        users_with_stranger_leaders.update(leader_id=None)
        # Выполняем новую привязку
        sub_leader = Leader.objects.filter(user_login=models.OuterRef('username'))
        qs = User.objects.filter(leader__isnull=True).filter(models.Exists(sub_leader))
        users_update_count = qs.update(leader=sub_leader.order_by_main_first().values('pk')[:1])
        return users_update_count

    def update_leaders(self):
        sub_post = Post.objects.filter(code=models.OuterRef('stell_code'))
        qs = Leader.objects.filter(
            Q(post__isnull=True) |
            ~Q(stell_code=F('post__code'))
        ).filter(models.Exists(sub_post))
        leaders_ids = list(qs.values_list('id', flat=True))
        users_ids = list(qs.values_list('user__id', flat=True))
        with transaction.atomic(durable=True):
            count = qs.update(post=sub_post.values('pk')[:1])
        self.action_for_office_leaders(leaders_ids)
        # Принудительно устанавливаем первоначальные настройки для новых должностей
        users = User.objects.filter(id__in=users_ids)
        for user in users:
            user.set_subscribe_from_postgroup(save=True)
        return count

    def action_for_office_leaders(self, ids):
        leaders = Leader.objects.filter(
            id__in=ids,
            post__staff_group__is_office=True
        )
        users_id = list(User.objects.filter(leader__in=leaders).values_list('id', flat=True))
        # Выставляем дефолтные значения
        fields = {
            "leader_type": LeaderType.OFFICE,
            "ts_code": None,
            "ts_portal_code": None,
            "territory_code": None,
            "macro_code": None,
            "div_code": None,
            "div_portal_code": None,
            "cl_code": None,
            "cl_portal_code": None,
            "cfo_code": None,
            "cfo_portal_code": None,
            "role": None,
            "employ_percent": None,
            "hr_code": None,
            "spv_type": None
        }
        for_update = []
        for leader in leaders:
            for field_name, value in fields.items():
                setattr(leader, field_name, value)
            for_update.append(leader)
        Leader.objects.bulk_update(for_update, list(fields.keys()))
        # Удаляем старые подписки
        UserEnterpriseStruct.objects.filter(
            user_id__in=users_id,
            type=UserEnterpriseStructType.TARGET
        ).delete()


class CreateX5Users:
    """
    Создание пользователей по руководителям
    """
    def run(self):
        leaders_qs = Leader.objects.filter(
            Q(user__isnull=True,  user_login__isnull=False,) &
            Q(
                Q(main_tn=F('tn'),) |
                Q(main_tn__isnull=True)
            )
        )
        for_update = User.objects.filter(username__in=leaders_qs.values_list('user_login'))
        user_by_username = {user.username: user for user in for_update}
        for_create = []
        leaders_ids = []
        for leader in leaders_qs:
            leaders_ids.append(leader.id)
            user = user_by_username.get(leader.user_login)
            if user:
                user.leader_id = leader.id
            else:
                for_create.append(
                    User(
                        username=leader.user_login,
                        email=leader.email,
                        leader_id=leader.id,
                        edit_subscribe_info_message=leader.edit_subscribe_info_message,
                        subscribe_info_message=leader.default_subscribe_info_message,
                        fio=leader.fio,
                        phone=leader.phone
                    )
                )

        if for_create:
            User.objects.bulk_create(for_create, ignore_conflicts=True, batch_size=10000)
        if for_update:
            User.objects.bulk_update(for_update, ['leader_id'])
        users = User.objects.filter(leader_id__in=leaders_ids)
        users.update_targets()
        return dict(for_create=len(for_create), for_update=len(for_update))


class UpdateEnterprise:
    """
    Обновление дерева оргструктур
    """
    def __init__(self, type_: str, ids: list) -> None:
        self.type = type_
        self.ids = ids

    def run(self):
        if self.type == NodeTypeEnterprise.MARKET:
            self.update_enterprise_werks()
        elif self.type in NodeTypeEnterprise.NODE_ITEMS:
            self.update_enterprise_nodes()

    def update_enterprise_werks(self):
        qs = Store.objects.filter(
            pk__in=self.ids,
            # Есть родитель
            node_path__isnull=False,
            # В дерево будут попадать только выбранные каналы сбыта
            distribution_channel_code__in=['Y1']
        )
        werks = (x for x in qs)
        enterprises_qs = EnterpriseStructure.objects.filter(type=NodeTypeEnterprise.MARKET)
        enterprises = {enterprise.sap_code: enterprise for enterprise in enterprises_qs}
        for_create = []
        for_update = []
        for werk in werks:  # type: Store
            enterprise = enterprises.get(werk.store_code)  # type: EnterpriseStructure
            werk_path = EnterpriseStructure.get_path(node_path=werk.node_path, werk_code=werk.store_code)
            if not enterprise:
                for_create.append(
                    EnterpriseStructure(
                        name=werk.store_name,
                        path=werk_path,
                        type=NodeTypeEnterprise.MARKET,
                        sap_code=werk.store_code,
                        distribution_channel_code=werk.distribution_channel_code,
                        is_view=werk.is_active
                    )
                )
            elif (
                    enterprise.name != werk.store_name or
                    enterprise.path != werk_path or
                    enterprise.is_view != werk.is_active
            ):
                enterprise.name = werk.store_name
                enterprise.path = werk_path
                enterprise.is_view = werk.is_active
                for_update.append(enterprise)

        self.create_update(for_create, for_update)

    def update_enterprise_nodes(self):
        node_qs = Node.objects.filter(pk__in=self.ids)
        nodes = (x for x in node_qs)
        enterprises_qs = EnterpriseStructure.objects.filter(
            type__in=NodeTypeEnterprise.NODE_ITEMS,
            sap_code__in=node_qs.values_list('sap_code', flat=True)
        )
        enterprises = {enterprise.sap_code: enterprise for enterprise in enterprises_qs}

        for_create = []
        for_update = []

        for node in nodes:  # type: Node
            enterprise = enterprises.get(node.sap_code)  # type: EnterpriseStructure
            if not enterprise:
                for_create.append(
                    EnterpriseStructure(
                        name=node.name,
                        path=node.path,
                        type=node.node_type,
                        sap_code=node.sap_code,
                        is_view=node.is_active,
                    )
                )
            elif enterprise.name != node.name or enterprise.path != node.path or enterprise.is_view != node.is_active:
                enterprise.name = node.name
                enterprise.path = node.path
                enterprise.is_view = node.is_active
                for_update.append(enterprise)

        self.create_update(for_create, for_update)

    def create_update(self, for_create, for_update):
        if for_create:
            EnterpriseStructure.objects.bulk_create(for_create, batch_size=1000, ignore_conflicts=True)

        if for_update:
            EnterpriseStructure.objects.bulk_update(for_update, fields=['name', 'path', 'is_view'])


class StreamLeadersProcessing:
    """
    Обработка потока руководителей

    Он ищет невыполненные контрольные выгрузки. Затем поочередно их обрабатывает.
    """

    def run(self):
        users = User.objects.exclude(username__icontains='-dir').values_list('id', flat=True)
        UserEnterpriseStruct.objects.filter(user_id__in=users, type=UserEnterpriseStructType.TARGET).delete()
        stores_ids = Store.objects.all().values_list('id', flat=True)
        results = dict(
            leaders_data=StreamLeaders(stores_ids=stores_ids).run(),
            create_new_posts=CreateNewPost().run(),
            set_posts_leaders=SetPostsAndLeaders().run(),
            create_x5_users=CreateX5Users().run(),
        )
        return results


class SetEnterpriseToUser:
    """
    DEPRECATED!
    УСТАРЕЛ! Не использовать!
    Временно оставлен для примера.
    _______________________________
    Присваивает пользователю узлы дерева на основе данных из потока
    """
    STEP = 50000

    def run(self, tns: List[str]):
        if not tns:
            return
        result = {
            'create_count': 0,
            'update_count': 0,
            'delete_count': 0,
        }
        page = 1
        all_count = len(tns)
        while True:
            start = (page - 1) * self.STEP
            end = page * self.STEP
            new_bundles, target_bundles = self.create_bundles(tns[start:end])
            for_create, for_delete = self.processing_bundles(new_bundles, target_bundles)
            self.save(for_create, for_delete)
            self.update_result(result, for_create, for_delete)
            # Если обработали все номера, выходим
            if all_count <= page * self.STEP:
                break
            page += 1
        return result

    def create_bundles(self, tns):
        """
        Создание связок
        """
        node_types = [LeaderType.TS, LeaderType.MACRO, LeaderType.DIVISION, LeaderType.CLUSTER, LeaderType.TERRITORY]

        # Получение данных для формирования новых связок по структурам и магазинам
        leaders_qs = Leader.objects.filter(tn__in=tns, user__isnull=False).annotate(user_id=F('user__id'))
        node_leaders_qs = leaders_qs.filter(leader_type__in=node_types)
        werk_leaders_qs = leaders_qs.filter(leader_type=LeaderType.WERK)
        sap_code_by_cfo = {
            item.cfo_code: item.store_code
            for item in Store.objects.filter(cfo_code__in=werk_leaders_qs.values_list('cfo_code'))
        }
        # Существующие связки
        user_enterprise_qs = UserEnterpriseStruct.objects.filter(user_id__in=leaders_qs.values_list('user_id'))
        target_user_enterprise_qs = user_enterprise_qs.filter(type=UserEnterpriseStructType.TARGET)
        # Формируем временные связки
        temp_bundles = set()
        sap_codes = set()
        for leader in list(node_leaders_qs) + list(werk_leaders_qs):
            if leader.is_type_werk():
                sap_code = sap_code_by_cfo.get(leader.cfo_code)
            else:
                sap_code = leader.get_sap_code()

            if sap_code:
                temp_bundles.add((leader.user_id, sap_code, leader.get_target_type()))
                sap_codes.add(sap_code)
        # Подгружаем существующие узлы дерева
        enterprice_id_by_code = {
            (item.sap_code, item.type): item.id
            for item in EnterpriseStructure.objects.filter(sap_code__in=sap_codes)
        }
        # Получаем новые связки
        new_bundles = {
            (user_id, enterprice_id_by_code[(sap_code, target_type)])
            for user_id, sap_code, target_type in temp_bundles
            if (sap_code, target_type) in enterprice_id_by_code
        }
        # Получаем связки с типом таргетинга
        target_bundles = {
            (item.user_id, item.enterprise_struct_id): item
            for item in target_user_enterprise_qs
        }
        return new_bundles, target_bundles

    def processing_bundles(self, new_bundles, target_bundles):
        """
        Обработка связок
        """
        for_create = []
        for_delete = [item.id for target_bundle, item in target_bundles.items() if target_bundle not in new_bundles]
        for bundle in new_bundles:
            # Если связка существует, ничего не делаем
            if bundle in target_bundles:
                continue
            # Иначе связки нет и нужно её создать
            for_create.append(
                UserEnterpriseStruct(
                    user_id=bundle[0],
                    enterprise_struct_id=bundle[1],
                    type=UserEnterpriseStructType.TARGET
                )
            )
        return for_create, for_delete

    def save(self, for_create, for_delete):
        """
        Сохранение связок
        """
        if for_create:
            UserEnterpriseStruct.objects.bulk_create(for_create, batch_size=10000)
        if for_delete:
            UserEnterpriseStruct.objects.filter(id__in=for_delete).delete()

    def update_result(self, result, for_create, for_delete):
        result['create_count'] += len(for_create)
        result['delete_count'] += len(for_delete)


class SetTargetsToUser:
    """
    Присваивает пользователю узлы дерева на основе данных из потока.
    """

    def __init__(self, user_list: list):
        self.user_list = user_list

    def run(self):
        count = 0
        leaders = Leader.objects.filter(user_login__in=self.user_list).distinct()
        for leader in leaders:
            leader.update_targets()
            count += leader.update_targets()
        return count


class StreamMDMBranches(MDMBase):
    SERVER = settings.MDM_NODES_SERVER
    URL = f'{SERVER}/api/v1/catalogs/filials'
    HEADERS = {}
    model = Node
    uniq_field_name = 'sap_code'
    uniq_json_name = 'mdm_id'
    root_id = '991'
    node_type = 'region'

    def __init__(self) -> None:
        self.make_auth()

    def run(self):
        stream_logger.info('StreamMDMBranches:run')
        if not self.SERVER and self.URL:
            stream_logger.info('not_found:SERVER')
            return

        items = self.get_items()
        qs = self.model.objects.filter(**{f'{self.uniq_field_name}__in': items.keys()})
        objects = (x for x in list(qs))
        exists_codes = qs.values_list(self.uniq_field_name, flat=True)
        create_count = self.create(exists_codes, items.values())
        update_count = self.update(objects, items)

        UpdateEnterprise(type_=self.node_type, ids=qs.values_list('pk', flat=True)).run()

        return dict(
            all_count=len(items),
            create_count=create_count,
            update_count=update_count,
        )

    def get_stream_data(self):
        filter_data = {
        }
        return load_pages_stream(
            url=self.URL,
            auth=self.BASIC_AUTH,
            filter_data=filter_data,
            headers=self.HEADERS
        )

    def get_path(self, item):
        mdm_id = item['mdm_id']
        return f'{self.root_id}.{mdm_id.upper()}'

    def get_data_dict(self, item):
        try:
            return dict(
                mdm_code=item['mdm_id'],
                sap_code=item['mdm_id'],
                name=item['name'],
                node_type=self.node_type,
                path=self.get_path(item),
                is_active=not item['is_archive'],
            )
        except Exception as ex:
            stream_logger.info(f'item:{item}:{ex}')
            raise ex
