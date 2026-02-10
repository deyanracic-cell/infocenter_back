from unittest.mock import patch

from dictionaries.models import AsuzStatus, AsuzRole, AsuzDeviationTypes
from dictionaries.tests.factories import AsuzDeviationTypesFactory
from info_messages.asuz_integrations import (
    ASUZCatalog, ASUZCreateTasks, ASUZGetTasks, ASUZRevokeTasks, ASUZAuth
)
from info_messages.models import InfoMessageTask
from info_messages.tests.factories import InfoMessageTaskFactory
from utils.tests import CustomViewTestCase

MOCK_DICTIONARIES = {
    'statuses': [
        {'key': 'new', 'name': 'Новая'},
        {'key': 'in_progress', 'name': 'В работе'},
        {'key': 'done', 'name': 'Выполнена'},
        {'key': 'failed', 'name': 'Не выполнена'},
        {'key': 'expired', 'name': 'Просрочена'},
        {'key': 'revoke', 'name': 'Отозвана'}
    ],
    'roles': [
        {'role': 'CD', 'name': 'Директор кластера'},
        {'role': 'HRBP', 'name': 'Бизнес-партнёр по персоналу кластера'},
        {'role': 'SD', 'name': 'Директор'},
        {'role': 'SM', 'name': 'Менеджер по безопасности'}
    ],
    'deviations': [
        {'deviation_number': 296, 'description': 'Инфоцентр: Инфописьмо на ознакомление'},
        {'deviation_number': 300, 'description': 'Контроль выполнения задач подчиненными'},
        {'deviation_number': 299, 'description': 'Инфоцентр: Инфописьмо на исполнение'}
    ]
}

MOCK_TASKS = {
    "tasks_count": 1,
    "results": [
        {
            "id": 6730848,
            "external_id": "029d1cbd-7a17-46ae-ac3a-43baad74020b",
            "deviation_name": "Контроль выполнения задач подчиненными",
            "store_sap_code": "34IA",
            "performer_user_login": "evgeniya.sergeeva",
            "performer_role_display": "Директор кластера",
            "status": "revoked",
            "comments": None,
            "attachment_file": [],
            "creation_datetime": "2023-01-12T16:14:24.072404+00:00",
            "updated_at": "2023-01-12T16:44:58.790755+00:00"
        }
    ],
    "page": 1,
    "page_size": 100,
    "attachment_file": []
}

MOCK_AUTH = {
    'access_token': 'eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9',
    'token_type': 'bearer',
    'expires_in': 3600
}


class MockResponse:
    def __init__(self, success_code=200,  success_response=None):
        self.status_code = success_code
        self.success_response = success_response

    def get(self, *args,  **kwargs):
        return self

    def post(self, *args,  **kwargs):
        return self

    def patch(self, *args,  **kwargs):
        return self

    def json(self):
        return self.success_response

    @property
    def content(self):
        return ''


class TestASUZIntegrations(CustomViewTestCase):
    """Тест интеграции с АСУЗ"""
    @patch('info_messages.asuz_integrations.ASUZBasedWithAuth.authorize')
    def test_dictionaries_load(self, *args):
        """Тест загрузки справочников"""
        deviation = AsuzDeviationTypesFactory(code=300)
        with patch('info_messages.asuz_integrations.requests', MockResponse(200, MOCK_DICTIONARIES)):
            ASUZCatalog().run()

        asuz_status = AsuzStatus.objects.count()
        asuz_role = AsuzRole.objects.count()
        asuz_deviation_types = AsuzDeviationTypes.objects.count()
        self.assertEqual(asuz_status, 6)
        self.assertEqual(asuz_role, 4)
        self.assertEqual(asuz_deviation_types, 3)
        deviation.refresh_from_db()
        self.assertEqual(deviation.value, 'Контроль выполнения задач подчиненными')

    @patch('info_messages.asuz_integrations.ASUZBasedWithAuth.authorize')
    def test_create_task_in_asuz(self, *args):
        """Тест создания задач в АСУЗ"""
        with patch('info_messages.asuz_integrations.requests', MockResponse(200, MOCK_DICTIONARIES)):
            ASUZCatalog().run()
        asuz_role = AsuzRole.objects.first()
        asuz_deviation_type = AsuzDeviationTypes.objects.first()
        task = InfoMessageTaskFactory(
            asuz_role=asuz_role,
            asuz_deviation_type=asuz_deviation_type,
            is_create_asuz=False,
            distribution_channel_codes=['D1']
        )
        mock_response = MockResponse(201, {'external_id': str(task.guid)})
        with patch('info_messages.asuz_integrations.requests', mock_response):
            ASUZCreateTasks(task).run()
        task.refresh_from_db()
        self.assertTrue(task.is_create_asuz)

    @patch('info_messages.asuz_integrations.ASUZBasedWithAuth.authorize')
    def test_getting_of_tasks_list(self, *args):
        """Тест получения списка задач из АСУЗ"""
        task: InfoMessageTask = InfoMessageTaskFactory(
            is_create_asuz=True,
            distribution_channel_codes=['D1']
        )
        mock_response = MockResponse(200, MOCK_TASKS)
        with patch('info_messages.asuz_integrations.requests', mock_response):
            ASUZGetTasks(task).run()
        task.refresh_from_db()
        self.assertEqual(task.sub_tasks.count(), 1)

    @patch('info_messages.asuz_integrations.ASUZBasedWithAuth.authorize')
    def test_task_rejecting(self, *args):
        """Тест отмены задач в АСУЗ"""
        task = InfoMessageTaskFactory(
            is_create_asuz=True,
            distribution_channel_codes=['D1']
        )

        response_data = {
            "external_id": str(task.guid),
            "tasks_count": 76
        }

        mock_response = MockResponse(200, response_data)
        with patch('info_messages.asuz_integrations.requests', mock_response):
            ASUZRevokeTasks(task).run()

        self.assertTrue(task.is_rejected)
        self.assertIsNotNone(task.rejected_dt)

    def test_task_auth(self):
        """Тест авторизации в АСУЗ"""

        mock_response = MockResponse(200, MOCK_AUTH)
        with patch('info_messages.asuz_integrations.requests', mock_response):
            data = ASUZAuth().run()
        self.assertTrue(data)
