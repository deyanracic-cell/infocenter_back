import json
import logging
from abc import ABC, abstractmethod

import requests
from django.conf import settings
from django.utils import timezone
from requests.exceptions import ConnectTimeout
from rest_framework.exceptions import ValidationError
from rest_framework.settings import api_settings

from dictionaries.models import AsuzStatus, AsuzRole, AsuzDeviationTypes
from distributions.utils import proxy_adapter
from info_messages.models import InfoMessageTask, InfoMessageSubTask

logger = logging.getLogger(__name__)


class ASUZBase(ABC):
    PATH = ''
    HOST = settings.ASUZ_HOST

    BASIC_AUTH = None
    HEADERS = None
    METHOD = 'get'
    SUCCESS_CODE = 200

    @abstractmethod
    def run(self):
        ...

    def get_url(self):
        return f"{self.HOST}{self.PATH}"

    def get_params(self):
        return {}

    def get_data(self):
        return self.send_request(
            url=self.get_url(),
            params=self.get_params(),
            auth=self.BASIC_AUTH,
            headers=self.HEADERS,
        )

    def send_request(self, url, params, auth, headers=None, data=None):
        """
        Запрос в АСУЗ
        """
        logger.info(f'send_asuz_request:params:{params}')

        request_method = getattr(requests, self.METHOD)

        try:
            response = request_method(
                url=url,
                data=data,
                params=params,
                auth=auth,
                timeout=settings.STREAM_TIMEOUT,
                verify=False,
                headers=headers
            )
            logger.info(f'send_asuz_request:params:{params}:success')
        except ConnectTimeout:
            raise ValidationError({
                api_settings.NON_FIELD_ERRORS_KEY: f'Сервис не отвечает: {url}'
            }, code='invalid')
        if response.status_code != self.SUCCESS_CODE:
            raise ValidationError({
                api_settings.NON_FIELD_ERRORS_KEY: response.content,
                'params': params,
                'url': url,
            }, code='invalid')
        return response.json()

    def load_pages_stream(self, url, auth, params, headers=None, size=500, page=1):
        """
        Загрузка всех страниц
        """
        params['page'] = page
        params['page_size'] = size
        data = self.send_request(url=url, params=params, auth=auth, headers=headers)
        items = data['results']
        if data['tasks_count'] > (size * page):
            items.extend(
                self.load_pages_stream(
                    url=url, auth=auth, params=params, headers=headers,
                    size=size, page=page + 1)
            )
        return items


class ASUZAuth(ASUZBase):
    PATH = '/integrations/tasks/api/v1/auth/jwt/login'
    METHOD = 'post'
    SUCCESS_CODE = 200
    HEADERS = {
        'accept': 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded'
    }

    def prepare_data(self):
        data = dict(
            username=settings.ASUZ_LOGIN,
            password=settings.ASUZ_PASSWORD
        )
        return data

    def get_data(self):
        return self.send_request(
            url=self.get_url(),
            data=self.prepare_data(),
            params=[],
            auth=self.BASIC_AUTH,
            headers=self.HEADERS,
        )

    def run(self):
        data = self.get_data()
        return data


class ASUZBasedWithAuth(ASUZBase, ABC):

    def __init__(self) -> None:
        super().__init__()
        self.authorize()

    def set_header(self, data: dict):
        headers = self.HEADERS or {}
        headers.update(data)
        self.HEADERS = headers

    def authorize(self):
        auth_data = ASUZAuth().run()
        token = auth_data.get('access_token')
        token_type = auth_data.get('token_type')
        self.set_header({"Authorization": f"{token_type} {token}"})


class ASUZCatalog(ASUZBasedWithAuth):
    PATH = '/integrations/tasks/api/v1/perfect_store/catalog/'
    METHOD = 'get'

    def run(self):
        data = self.get_data()
        statuses = data['statuses']
        roles = data['roles']
        deviations = data['deviations']

        self.save(AsuzStatus, statuses, code='key', value='name')
        self.save(AsuzRole, roles, code='role', value='name')
        self.save(AsuzDeviationTypes, deviations, code='deviation_number', value='description')

    def save(self, model, data: list, code: str, value: str):
        existed = dict(model.objects.all().values_list('code', 'id'))

        for_update = []
        for_create = []
        codes = []

        for item in data:
            codes.append(item[code])
            if str(item[code]) in existed:
                for_update.append(
                    model(
                        id=existed[str(item[code])],
                        code=item[code],
                        value=item[value],
                        is_active=True
                    )
                )
            else:
                for_create.append(
                    model(code=item[code], value=item[value])
                )

        if for_update:
            model.objects.bulk_update(for_update, ['value', 'is_active'], batch_size=10000)
        if for_create:
            model.objects.bulk_create(for_create, ignore_conflicts=True, batch_size=10000)

        removed = model.objects.exclude(code__in=codes)
        removed.update(is_active=False)


class ASUZCreateTasks(ASUZBasedWithAuth):
    """Создание задач из АСУЗ"""
    PATH = '/integrations/tasks/api/v1/perfect_store/tasks/'
    METHOD = 'post'
    SUCCESS_CODE = 201

    def __init__(self, task: InfoMessageTask) -> None:
        super().__init__()
        self.task = task

    def prepare_attachments(self):
        attachments = []
        for attach in self.task.info_message.attachments.all():

            attach_filename = attach.get_filename_for_asyz()
            attachments.append(
                {
                    "filename": attach_filename,
                    "content_type": attach.format,
                    "url": proxy_adapter(attach.url)
                }
            )
        if self.task.attach_pdf_info_message and self.task.info_message.pdf_file:
            filename = f"{self.task.info_message.get_email_subject()}.pdf"
            attachments.append(
                {
                    "filename": filename,
                    "content_type": 'pdf',
                    "url": proxy_adapter(self.task.info_message.pdf_file.url)
                }
            )
        return attachments

    def get_roles_for_control(self):
        roles = list(self.task.asuz_role_control.values_list('code', flat=True))
        return roles

    def prepare_data(self):

        data = {
            "external_id": str(self.task.guid),
            "deviation_number": self.task.asuz_deviation_type.code,
            "title": self.task.title,
            "message": self.task.description,
            "role": self.task.asuz_role.code,
            "lead_time": self.task.lead_time_in_minutes,
            "creation_datetime": self.task.staging_dt.isoformat(),
            "deadline": self.task.deadline_dt.isoformat(),
            "store_sap_code": self.task.get_sap_codes(),
            "roles_for_control": self.get_roles_for_control(),
            "result_attachments_required": self.task.need_photo,
            "attachment_file": self.prepare_attachments()
        }
        return json.dumps(data)

    def get_data(self):
        return self.send_request(
            url=self.get_url(),
            data=self.prepare_data(),
            params=[],
            auth=self.BASIC_AUTH,
            headers=self.HEADERS,
        )

    def run(self):
        data = self.get_data()
        external_id = data.get('external_id', None)
        if external_id == str(self.task.guid):
            self.task.mark_as_sent_to_asuz()


class ASUZGetTasks(ASUZBasedWithAuth):
    """Получение списка задач из АСУЗ"""
    model = InfoMessageSubTask
    PATH = '/integrations/tasks/api/v1/perfect_store/tasks/'
    METHOD = 'get'

    def __init__(self, task: InfoMessageTask) -> None:
        super().__init__()
        self.task = task

    def get_url(self):
        url = super().get_url()
        return f'{url}{self.task.guid}'

    def get_params(self):
        tomorrow = (timezone.now() + timezone.timedelta(days=1)).date().isoformat()
        return {
            "date_gte": self.task.create_dt.date().isoformat(),
            "date_lte": tomorrow,
        }

    def get_data(self):
        return self.load_pages_stream(
            url=self.get_url(),
            auth=self.BASIC_AUTH,
            params=self.get_params(),
            headers=self.HEADERS,
        )

    def run(self):
        items = self.get_data()
        # сохраняем ответ в подзадачи
        self.save(items)

    def save(self, items):
        for_create = []
        for_update = []
        existed = dict(self.task.sub_tasks.all().values_list('task_number_asuz', 'id'))
        for task in items:
            sub_task = self.model(
                task=self.task,
                task_number_asuz=task.get("id"),
                store_sap_code=task.get("store_sap_code") or "NO SAP_CODE",
                performer_user_login=task.get("performer_user_login") or "NO NAME",
                performer_role_display=task.get("performer_role_display") or "NO ROLE",
                status=AsuzStatus.objects.filter(code=task.get("status")).first(),
                comment=task.get("comments") or '',
                photo_url=[attach["url"] for attach in task.get("attachment_file", [])]
            )
            sub_task.bind_performer_user()
            if task.get("id") in existed:
                sub_task.id = existed[task["id"]]
                for_update.append(sub_task)
            else:
                for_create.append(sub_task)
        self.model.objects.bulk_create(for_create)
        self.model.objects.bulk_update(for_update, fields=['status', 'photo_url', 'comment'])


class ASUZRevokeTasks(ASUZBasedWithAuth):
    """Отмена задачи в АСУЗ"""
    model = InfoMessageTask
    PATH = '/integrations/tasks/api/v1/perfect_store/revoke/'
    METHOD = 'patch'

    def get_url(self):
        url = super().get_url()
        return f'{url}{self.task.guid}/'

    def __init__(self, task: InfoMessageTask) -> None:
        super().__init__()
        self.task = task

    def run(self):
        data = self.get_data()
        external_id = data.get('external_id', None)
        if external_id == str(self.task.guid):
            self.task.mark_as_rejected()
            self.task.delete()
