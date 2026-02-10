import json
import unittest

from django.urls import reverse_lazy

from integrations.models import Stream, StreamType
from integrations.serializers import MDMNodesType, MDMNodesRetailChain
from integrations.utils import (
    StreamMDMNodes, StreamMDMWerks, StreamGetPersData, StreamMDMBranches,
    StreamDistributionChannels, SetEnterpriseToUser,
    StreamLeaders, CreateX5Users, CreateNewPost, SetPostsAndLeaders
)
from sap_hr.choices import LeaderType, NodeTypeEnterprise
from sap_hr.models import Node, Store, Leader, SaleChannel, EnterpriseStructure
from sap_hr.tests.factories import (
    LeaderFactory, StoreFactory, NodeFactory, EnterpriseStructureFactory,
    PostGroupFactory, PostFactory
)
from users.choices import UserEnterpriseStructType
from users.models import UserEnterpriseStruct
from users.tests.factories import UserFactory, UserEnterpriseStructFactory
from utils.tests import CustomViewTestCase


def get_mdm_werks_data_mock(*args, **kwargs):
    return [
        {
            "sap_id": "G99999999999",  # store_code
            "title": "799999999999-Пятерочка",  # store_name
            "mvp": "13SZG999999",  # mvp_code
            "email": ["SZ-99999999999-Dir@x5.ru"],  # store_email
            "is_archive": False,  # ??
            "status": "Планируется",  # store_status
            "fact_open_date": "None",  # open_date_fact
            "fact_close_date": "None",  # close_date_fact
            "meta_data": {
                "CFO": {"MDM_ID": "E99999999999"},  # cfo_code
                "MVZ": "None",  # mvz_code
                "NETWORK": {"MDM_ID": "C"},  # network_code
                "NEW_CONCEPT": "Нет",  # is_new_concept
                "SALES_CHANNEL": {"MDM_ID": "Y1"},  # distribution_channel_code
                "PLAN_OPEN_DATE": "None",  # open_date_plan
                "PLAN_CLOSE_DATE": "None",  # close_date_plan
                "DARKSTORE": "Да",  # Darkstore flag
            },
            "parent_node": None,
            "cfo": {
                "meta_data": {
                    "FILIAL": "LA",
                },
                "employees": [
                    {
                        "FIO": "Коробский Сергей Сергеевич",
                        "SEX": "мужской",
                        "ROLE": "Директор по продажам",
                        "TYPE": None,
                        "EMAIL": "SERGEY.KOROBSKIY@X5.RU",
                        "HPERN": None,
                        "PERNR": "563249",
                        "PROZT": "100.00",
                        "USRID": "SERGEY.KOROBSKIY",
                        "SEX_ID": "1",
                        "ROLE_ID": "ДПП",
                        "STELL_ID": "52949780",
                        "STELL_TXT": "Директор по продажам МР ТС5",
                        "MOBILE_PHONE": "+79112403477"
                    }
                ]
            }
        }
    ]


def channel_mock(*args, **kwargs):
    return [
        {
            'mdm_id': 'A1',
            'name': 'Розница Алкомаркет',
            'profile': 'XXXX',
            'is_archive': False,
        }
    ]


def mdm_auth_mock(*args, **kwargs):
    ...


def get_mdm_data_mock(*args, **kwargs):
    return [
        {
            "node_id": 849,
            "node_type": "cluster",
            "title": "Кластер Волга 19 Ульяновск Запад",
            "mdm_id": "4862",
            "sap_id": "D_YO08",
            "path": "4.7.112.849",
            "close_date": None,
            "meta_data": {
                "employees": [
                    {
                        "FIO": "Коробский Сергей Сергеевич",
                        "SEX": "мужской",
                        "ROLE": "Директор по продажам",
                        "TYPE": None,
                        "EMAIL": "SERGEY.KOROBSKIY@X5.RU",
                        "HPERN": None,
                        "PERNR": "563249",
                        "PROZT": "100.00",
                        "USRID": "SERGEY.KOROBSKIY",
                        "SEX_ID": "1",
                        "ROLE_ID": "ДПП",
                        "STELL_ID": "52949780",
                        "STELL_TXT": "Директор по продажам МР ТС5",
                        "MOBILE_PHONE": "+79112403477"
                    }
                ]
            }
        }
    ]


def get_mdm_region_mock(*args, **kwargs):
    return [
        {
            "node_id": 2451,
            "node_type": "region",
            "title": "Москва",
            "mdm_id": "TRDMS",
            "sap_id": "TRDMS",
            "path": "991",
            "close_date": None,
            "is_archive": False,
            "portal_id": None,
            "meta_data": {
                "NETWORKS": {
                    "DATE_TO": None,
                    "DATE_FROM": "2020-01-01T13:16:00+03:00",
                    "NETWORK_ID": {
                        "MDM_ID": "C"
                    }
                },
                "NETWORK_ID": {
                    "MDM_ID": "C"
                },
                "IS_ARCHIVE_ID": "0"
            }
        },
    ]


def get_ms_data_mock(*args, **kwargs):
    return [
        {
            "tabnumber": "0111",
            "adlogin": "ilon.musk",
            "tabnumbermain": "0111",
            "empl_email": "ilon.musk@x5.ru",
            "empl_phone": "+79998887766",
            "empl_fullname": "Иванов Илон Маск",
            "empl_gender": "1",
            "type_staff_code": "50000566",
            "type_staff_name": "Директор"
        },
        {
            "tabnumber": "0222",
            "adlogin": None,
            "tabnumbermain": "0555",
            "empl_email": None,
            "empl_phone": None,
            "empl_fullname": "Иванова Лариса Маск",
            "empl_gender": "2",
            "type_staff_code": "50000500",
            "type_staff_name": "Кассир"

        },
        {
            'adlogin': 'ALEKSAZAYTSEV',
            'tabnumber': '01989091',
            'empl_email': 'ALEKSAZAYTSEV@X5.RU',
            'empl_phone': '+79830000000',
            'empl_gender': '1',
            'empl_fullname': 'Зайцев Александр Андреевич',
            'tabnumbermain': '01989091',
            'type_staff_code': '50443131',  # Офисная должность
            'type_staff_name': 'Разработчик-программист'
        },
        {
            'adlogin': None,
            'tabnumber': '01989092',
            'empl_email': None,
            'empl_phone': None,
            'empl_gender': '1',
            'empl_fullname': 'Серафимович Серафим Ануфриевич',
            'tabnumbermain': '01989092',
            'type_staff_code': '50443131',  # Офисная должность
            'type_staff_name': 'Разработчик-программист'
        }

    ]


class MDMNodeViewTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.nodes_url = reverse_lazy('integrations:mdm-nodes')
        self.werks_url = reverse_lazy('integrations:mdm-werks')

    def test_region_nodes(self):
        data = {
            'retail_chain': MDMNodesRetailChain.HARD_DISCOUNTER,
            'node_type': MDMNodesType.RETAIL_CHAIN,
            'active_only': 'true',
        }
        StreamMDMNodes.get_stream_data = get_mdm_region_mock
        StreamMDMNodes.make_auth = mdm_auth_mock

        response = self.client.post(self.nodes_url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(Node.objects.count(), 1)

        response = self.client.post(self.nodes_url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(Node.objects.count(), 1)

    def test_werks(self):
        data = {
            'date_from': '2021-11-29 00:00:00',
            'date_to': '2021-11-30 00:00:00',
        }

        StreamMDMWerks.get_stream_data = get_mdm_werks_data_mock
        StreamMDMWerks.make_auth = mdm_auth_mock

        response = self.client.post(self.werks_url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(Store.objects.count(), 1)
        self.assertEqual(EnterpriseStructure.objects.count(), 1)
        self.assertEqual(
            Store.objects.first().distribution_channel_code,
            EnterpriseStructure.objects.first().distribution_channel_code
        )

        response = self.client.post(self.werks_url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(Store.objects.count(), 1)
        self.assertEqual(EnterpriseStructure.objects.count(), 1)
        self.assertEqual(
            Store.objects.first().distribution_channel_code,
            EnterpriseStructure.objects.first().distribution_channel_code
        )

    def test_channels(self):
        url = reverse_lazy('integrations:mdm-channels')
        data = {
            'date_from': '2021-11-29 00:00:00',
            'date_to': '2021-11-30 00:00:00',
        }
        StreamDistributionChannels.get_stream_data = channel_mock
        StreamDistributionChannels.make_auth = mdm_auth_mock

        for _ in range(2):
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
            self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
            self.assertEqual(SaleChannel.objects.count(), 1)


class LeaderViewTest(CustomViewTestCase):

    def test_office_leaders(self):
        self._test_leader(
            reverse_lazy('integrations:office_leaders'),
            self._division_leader_data(),
            LeaderType.OFFICE
        )

    def test_region_leaders(self):
        self._test_leader(
            reverse_lazy('integrations:region_leaders'),
            self._cluster_leader_data(),
            LeaderType.REGION
        )

    def test_werk_leaders(self):
        self._test_leader(
            reverse_lazy('integrations:werk_leaders'),
            self._werk_leader_data(),
            LeaderType.WERK
        )

    def _test_leader(self, url, data, leader_type):
        qs = Stream.objects.filter(stream_type=StreamType.LEADER)
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(qs.count(), 1)
        response = self.client.post(url, data=json.dumps([data]), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(qs.count(), 2)

    # region jsons

    def _ts_leader_data(self):
        return {
            "ts_code": "100",
            "ts_portal_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "user_login": "test@x5.ru",
            "hr_code": "465133",
            "operation_type": "U",
            "send_code": "100"
        }

    def _macro_leader_data(self):
        return {
            "macro_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "user_login": "test@x5.ru",
            "hr_code": "465133",
            "operation_type": "U",
            "send_code": "100"
        }

    def _territory_leader_data(self):
        return {
            "territory_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "user_login": "test@x5.ru",
            "operation_type": "U",
            "send_code": "100"
        }

    def _division_leader_data(self):
        return {
            "div_code": "100",
            "div_portal_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "user_login": "test@x5.ru",
            "hr_code": "465133",
            "operation_type": "U",
            "send_code": "100"
        }

    def _cluster_leader_data(self):
        return {
            "cl_code": "100",
            "cl_portal_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "user_login": "test@x5.ru",
            "hr_code": "465133",
            "operation_type": "U",
            "send_code": "100"
        }

    def _werk_leader_data(self):
        return {
            "cfo_code": "100",
            "cfo_portal_code": "100",
            "tn": "100",
            "fio": "Иванов Иван Иванович",
            "role": "Ген. директор",
            "stell_code": "100",
            "stell_text": "stell_text",
            "employ_percent": "15",
            "main_tn": "0001",
            "email": "test@x5.ru",
            "phone": "899900000",
            "gender": "male",
            "spv_type": "1",
            "user_login": "test@x5.ru",
            "hr_code": "465133",
            "operation_type": "U",
            "send_code": "100"
        }

    # endregion


class MSGetPersDataTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.url = reverse_lazy('integrations:ms-get_pers_data')

    def test_get_pers_data(self):
        data = {
            'reg_dt': '2021-11-24T15:31',
        }
        staff_group = PostGroupFactory(is_office=True)
        PostFactory(code='50443131', name='Разработчик-программист', staff_group=staff_group)
        StreamGetPersData.get_stream_data = get_ms_data_mock
        response = self.client.post(self.url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, dict(status_code=response.status_code, data=response.data))
        self.assertEqual(Leader.objects.count(), 1, 'Должен сохраниться только 1 программист')


class SetEnterpriseToUserTest(CustomViewTestCase):

    @unittest.skip('Старый функционал')
    def test_set_target_enterprise(self):
        """
        Тест на автоматическое назначение таргетинга
        """
        sap_code = self.generate_uniq_code()[:15]
        cfo_code = self.generate_uniq_code()
        StoreFactory(store_code=sap_code, cfo_code=cfo_code)
        NodeFactory(sap_code=sap_code)
        leader_macro = LeaderFactory(leader_type=LeaderType.MACRO, macro_code=sap_code)
        leader_werk = LeaderFactory(leader_type=LeaderType.WERK, cfo_code=cfo_code)
        e_macro = EnterpriseStructureFactory(type=NodeTypeEnterprise.MACRO, sap_code=sap_code)
        e_werk = EnterpriseStructureFactory(type=NodeTypeEnterprise.MARKET, sap_code=sap_code)
        user_macro = UserFactory(leader=leader_macro)
        user_werk = UserFactory(leader=leader_werk)
        UserEnterpriseStructFactory(user=user_macro, type=UserEnterpriseStructType.TARGET, enterprise_struct=e_werk)
        UserEnterpriseStructFactory(
            user=user_werk, type=UserEnterpriseStructType.SUBSCRIPTION,
            enterprise_struct=e_werk
        )

        tns = [leader_macro.tn, leader_werk.tn]
        result = SetEnterpriseToUser().run(tns=tns)
        # Создана связка которой небыло
        self.assertEqual(result['create_count'], 2, result)
        # Связка по таргетингу удалена, потому что её нету в новых связках по руководителям
        self.assertEqual(result['delete_count'], 1, result)
        # Проверяем что руководителю магазина привязался узел магазина
        self.assertTrue(
            UserEnterpriseStruct.objects.filter(
                user_id=user_werk.id,
                enterprise_struct_id=e_werk.id,
                type=UserEnterpriseStructType.TARGET,
            ).exists()
        )
        # Проверяем что руководителю макро привязался узел макро
        self.assertTrue(
            UserEnterpriseStruct.objects.filter(
                user_id=user_macro.id,
                enterprise_struct_id=e_macro.id,
                type=UserEnterpriseStructType.TARGET,
            ).exists()
        )

    @unittest.skip('Старый функционал')
    def test_not_node(self):
        """
        Попытка создания связки когда нету данных по макрорегиону руководителя
        """
        sap_code = self.generate_uniq_code()[:15]
        leader = LeaderFactory(leader_type=LeaderType.MACRO, macro_code=sap_code)
        UserFactory(leader=leader)
        tns = [leader.tn, ]
        result = SetEnterpriseToUser().run(tns=tns)
        # Никаких изменений
        self.assertEqual(list(result.values()), [0, 0, 0], result)


class TestStreamLeaders(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.store_1 = StoreFactory()
        self.store_1.employees_json = self._get_staff_data_1()
        self.store_1.save()
        self.store_2 = StoreFactory()
        self.store_2.employees_json = self._get_staff_data_2()
        self.store_2.save()

    def _get_staff_data_1(self):
        return [
            {
                "FIO": "Трегубов Александр Сергеевич",
                "SEX": "мужской",
                "ROLE": "Управляющий магазином",
                "TYPE": "временно",
                "EMAIL": "ALEKSAN.TREGUBOV@X5.RU",
                "HPERN": None,
                "PERNR": "2206762",
                "PROZT": "100.00",
                "USRID": "ALEKSAN.TREGUBOV",
                "SEX_ID": None,
                "ROLE_ID": "ТМ",
                "TYPE_ID": None,
                "STELL_ID": "50437508",
                "STELL_TXT": "Управляющий магазина",
                "MOBILE_PHONE": "+79268704559"
            },
            {
                "FIO": "Колбасин Александр Родионович",
                "SEX": "мужской",
                "ROLE": "Старший работник торгового зала",
                "TYPE": "временно",
                "EMAIL": None,
                "HPERN": None,
                "PERNR": "2211513",
                "PROZT": "100.00",
                "USRID": "ALEXANDER.KOLBASIN",
                "SEX_ID": None,
                "ROLE_ID": "СРТЗ",
                "TYPE_ID": None,
                "STELL_ID": "53247916",
                "STELL_TXT": "Старший работник торгового зала",
                "MOBILE_PHONE": "+79775058766"
            },
            {
                "FIO": "Тележенко Алёна Андреевна",
                "SEX": "женский",
                "ROLE": "Работник торгового зала",
                "TYPE": "временно",
                "EMAIL": None,
                "HPERN": None,
                "PERNR": "2214452",
                "PROZT": "50.00",
                "USRID": "ALENA.TELEZHENKO",
                "SEX_ID": None,
                "ROLE_ID": "РТЗ",
                "TYPE_ID": None,
                "STELL_ID": "52454140",
                "STELL_TXT": "Работник торгового зала",
                "MOBILE_PHONE": "+79255677765"
            }
        ]

    def _get_staff_data_2(self):
        return [
            {
                "FIO": "Трегубов Александр Сергеевич",
                "SEX": "мужской",
                "ROLE": "Консультант",
                "TYPE": "временно",
                "EMAIL": "ALEKSAN.TREGUBOV@X5.RU",
                "HPERN": "2206762",
                "PERNR": "2206777",
                "PROZT": "100.00",
                "USRID": "ALEKSAN.TREGUBOV",
                "SEX_ID": None,
                "ROLE_ID": "УМ",
                "TYPE_ID": None,
                "STELL_ID": "50437508",
                "STELL_TXT": "Консультант",
                "MOBILE_PHONE": "+79268704559"
            }
        ]

    def test_create_staff(self):
        StreamLeaders([self.store_1.id, self.store_2.id]).run()
        CreateNewPost().run()
        SetPostsAndLeaders().run()
        CreateX5Users().run()
        leader_count = Leader.objects.all().count()
        self.assertEqual(leader_count, 3)


class ImportBranchesTest(CustomViewTestCase):
    """Тест получения списка филиалов сохранения их в БД."""

    def get_branch_data_mock(self):
        return [
                {
                    "mdm_id": "DV",
                    "name": "Дивизион Нижняя Волга",
                    "is_archive": False
                }
            ]

    def test_import_branches(self):
        StreamMDMBranches.get_stream_data = self.get_branch_data_mock
        StreamMDMBranches.make_auth = mdm_auth_mock
        StreamMDMBranches().run()
        branches_count = Node.objects.all().count()
        self.assertEqual(branches_count, 1)
