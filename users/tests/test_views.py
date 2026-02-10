import json

from django.urls import reverse_lazy

from articles.tests.factories import ArticleFactory
from dictionaries.choices import CategoryUserType
from dictionaries.models import FunctionUser
from dictionaries.tests.factories import FunctionFactory, get_create_category, CategoryUserFactory
from info_messages.choices import InfoMessageStatus
from info_messages.tests.factories import InfoMessageFactory
from sap_hr.choices import NodeTypeEnterprise, StoreTypeEnterprise
from sap_hr.tests.factories import LeaderFactory, EnterpriseStructureFactory
from users.choices import UserImStaff, UserRole, UserEnterpriseStructType
from users.models import User, UserEnterpriseStruct
from users.tests.factories import UserFactory, UserEnterpriseStructFactory
from utils.authentications import AuthData
from utils.permissions import RolePermissions
from utils.tests import CustomViewTestCase


class UserTest(CustomViewTestCase):

    def test_list(self):
        url = reverse_lazy('users:list')
        response = self.client.get(url, )
        self.assertEqual(response.status_code, 200)

    def test_autocomplete(self):
        url = reverse_lazy('users:autocomplete')
        response = self.client.get(url,)
        self.assertEqual(response.status_code, 200)

    def test_autocomplete_unauthorize(self):
        self.client.logout()
        url = reverse_lazy('users:autocomplete')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 401)

    def test_set_login(self):
        user = UserFactory()
        enterprise = EnterpriseStructureFactory()
        user.enterprise_structures.add(enterprise)
        url = reverse_lazy('users:set_login')
        self.auth_user(user)
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['is_first_login'], True, 'Первая отметка авторизация')
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['is_first_login'], False, 'Вторая отметка авторизация')

    def test_set_welcome_settings(self):
        # создадим функции сотрудника
        function_1 = FunctionFactory()
        function_2 = FunctionFactory()
        function_3 = FunctionFactory()
        function_4 = FunctionFactory()
        function_5 = FunctionFactory()

        #
        ent_struct_rc = EnterpriseStructureFactory(type=NodeTypeEnterprise.RETAIL_CHAIN)

        EnterpriseStructureFactory(path='1.1', type=NodeTypeEnterprise.REGION)  # type: EnterpriseStructure
        EnterpriseStructureFactory(path='1.2', type=NodeTypeEnterprise.REGION)  # type: EnterpriseStructure
        EnterpriseStructureFactory(path='1.3', type=NodeTypeEnterprise.REGION)  # type: EnterpriseStructure

        enterprise_structure_1_1_1 = EnterpriseStructureFactory(
            path='1.1.1.1.1',
            distribution_channel_code=StoreTypeEnterprise.Y1,
            type=NodeTypeEnterprise.MARKET,
            is_view=True
        )  # type: EnterpriseStructure

        enterprise_structure_1_1_2 = EnterpriseStructureFactory(
            path='1.1.1.1.2',
            distribution_channel_code=StoreTypeEnterprise.Y1,
            type=NodeTypeEnterprise.MARKET,
            is_view=True
        )  # type: EnterpriseStructure

        enterprise_structure_1_1_3 = EnterpriseStructureFactory(
            path='1.1.1.1.3',
            distribution_channel_code=StoreTypeEnterprise.Y1,
            type=NodeTypeEnterprise.MARKET,
            is_view=True
        )  # type: EnterpriseStructure

        # авторизируемся под обычным сотрудником
        user = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user)

        # 1. создание новых элементов
        data = {
            "subscribe_info_message": True,
            "subscribe_bz": False,
            "im_staff": "",
            "sub_users": [],
            "enterprise_struct": [
                enterprise_structure_1_1_1.pk
            ],
            "functions": [
                function_1.pk,
                function_2.pk,
                function_3.pk
            ]
        }
        url = reverse_lazy('users:set_welcome_settings')
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)

        # сравним код ответа
        self.assertEqual(response.status_code, 200, response.data)
        ids = [enterprise_structure_1_1_1.pk]
        count = UserEnterpriseStruct.objects.filter(enterprise_struct__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)
        ids = [function_1.pk, function_2.pk, function_3.pk]
        count = FunctionUser.objects.filter(function__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)

        # 2. Изменение и добавление к существующим
        data = {
            "subscribe_info_message": True,
            "subscribe_bz": False,
            "im_staff": "",
            "sub_users": [],
            "enterprise_struct": [
                enterprise_structure_1_1_2.pk,

            ],
            "functions": [
                function_1.pk,
                function_2.pk,
                function_4.pk,
                function_5.pk
            ]
        }
        url = reverse_lazy('users:set_welcome_settings')
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)

        # сравним код ответа
        self.assertEqual(response.status_code, 200, response.data)
        ids = [enterprise_structure_1_1_2.pk]
        count = UserEnterpriseStruct.objects.filter(enterprise_struct__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)
        ids = [function_1.pk, function_2.pk, function_4.pk, function_5.pk]
        count = FunctionUser.objects.filter(function__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)

        # 3. авторизируемся под сотрудником центрального офиса
        user = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user)

        data = {
            "subscribe_info_message": True,
            "subscribe_bz": False,
            "im_staff": "ts",
            "sub_users": [],
            "enterprise_struct": [
                enterprise_structure_1_1_3.pk
            ],
            "functions": [
                function_1.pk,
                function_2.pk,
                function_3.pk
            ]
        }
        url = reverse_lazy('users:set_welcome_settings')
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)

        # сравним код ответа
        self.assertEqual(response.status_code, 200, response.data)
        ids = [ent_struct_rc.pk]
        count = UserEnterpriseStruct.objects.filter(enterprise_struct__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)
        ids = [function_1.pk, function_2.pk, function_3.pk]
        count = FunctionUser.objects.filter(function__in=ids, user=user).count()
        self.assertEqual(count, len(ids), ids)


class ProfileTest(CustomViewTestCase):

    def setUp(self) -> None:
        super().setUp()
        self.function = FunctionFactory()

    def test_profile_without_leader(self):
        url = reverse_lazy('users:profile')
        jwt_token_data = {
            "upn": "SV-285-Dir@x5.ru",
            # "ExtensionAttribute1": "Doe",
            # "ExtensionAttribute2": "John",
            # "middleName": "",
            "ExtensionAttribute3": "7687",
            "Title": "",
            "msExchExtensionAttribute21": "",
            "thumbnailPhoto": "",
        }
        extra = AuthData(jwt_token_data).run()
        user, _ = User.create_x5_user(username=extra.username, email=extra.x5_email, extra=extra)
        self.auth_user(user)
        # Редактирование профиля
        json_data = self._generate_data()
        response = self.client.put(url, data=json.dumps(json_data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        # Чтение профиля
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        # Проверка параметров
        user = User.objects.filter(pk=user.pk).first()
        self.assertEqual(response.data['id'], user.id, response.data)
        self.assertEqual(response.data['post_name'], 'Не определена', response.data)
        self.assertEqual(response.data['subscribe_info_message'], json_data['subscribe_info_message'], response.data)
        self.assertEqual(response.data['subscribe_bz'], user.subscribe_bz, response.data)
        self.assertEqual(response.data['im_staff'], user.im_staff, response.data)
        self.assertEqual(response.data['functions'][0]['name'], self.function.name, response.data)
        self.assertEqual(response.data['fio'], 'ФИО не определено', response.data)
        user.refresh_from_db()
        self.assertEqual(user.fio, 'ФИО не определено', response.data)

    def test_profile(self):
        url = reverse_lazy('users:profile')
        leader = LeaderFactory()
        user, _ = User.create_x5_user(username=leader.user_login, email=leader.email)
        self.auth_user(user)
        # Редактирование профиля
        json_data = self._generate_data()
        response = self.client.put(url, data=json.dumps(json_data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        # Чтение профиля
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        # Проверка параметров
        user = User.objects.filter(pk=user.pk).first()
        self.assertEqual(response.data['id'], user.id, response.data)
        self.assertEqual(response.data['post_name'], leader.post.name, response.data)
        self.assertEqual(response.data['staff_group_name'], leader.post.staff_group.name, response.data)
        self.assertEqual(response.data['subscribe_info_message'], json_data['subscribe_info_message'], response.data)
        self.assertEqual(response.data['subscribe_bz'], user.subscribe_bz, response.data)
        self.assertEqual(response.data['im_staff'], user.im_staff, response.data)
        self.assertEqual(response.data['functions'][0]['name'], self.function.name, response.data)

    def test_edit_enterprise(self):
        url = reverse_lazy('users:profile')
        user = UserFactory()
        self.auth_user(user)

        EnterpriseStructureFactory(type=NodeTypeEnterprise.RETAIL_CHAIN)
        enterprise_structure_region_1 = EnterpriseStructureFactory(
            path='1.1',
            type=NodeTypeEnterprise.REGION)  # type: EnterpriseStructure
        enterprise_structure_region_2 = EnterpriseStructureFactory(
            path='1.2',
            type=NodeTypeEnterprise.REGION)  # type: EnterpriseStructure

        UserEnterpriseStructFactory(
            user=user, enterprise_struct=enterprise_structure_region_1,
            type=UserEnterpriseStructType.SUBSCRIPTION
        )
        UserEnterpriseStructFactory(
            user=user, enterprise_struct=enterprise_structure_region_2,
            type=UserEnterpriseStructType.TARGET
        )
        self.assertEqual(UserEnterpriseStruct.objects.filter(user=user).count(), 2)
        json_data = {
            'enterprise_struct': [
                enterprise_structure_region_1.pk
            ],
        }
        response = self.client.patch(url, data=json.dumps(json_data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        qs = UserEnterpriseStruct.objects.filter(user=user)
        # должно быть 2 привязки:
        self.assertEqual(qs.count(), 2)
        # 2 привязки с типом SUBSCRIPTION
        self.assertEqual(qs.filter(type=UserEnterpriseStructType.SUBSCRIPTION).count(), 1)
        # 1 привязка с типом TARGET
        self.assertEqual(qs.filter(type=UserEnterpriseStructType.TARGET).count(), 1)

    def _generate_data(self):
        return {
            "subscribe_info_message": True,
            "subscribe_bz": False,
            "im_staff": UserImStaff.CLUSTER,
            "functions": [self.function.pk],
            "sub_users": [],
        }


class PermissionsTest(CustomViewTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_super_admin = UserFactory(role=UserRole.SUPER_ADMIN)
        cls.user_admin = UserFactory(role=UserRole.ADMIN)
        cls.user_staff = UserFactory(role=UserRole.STAFF)

    def test_global_permissions(self):
        url = reverse_lazy('users:profile')
        admin_permissions = [
            RolePermissions.CAN_NEW_CREATE,
            RolePermissions.CAN_NEW_EDIT,
            RolePermissions.CAN_NEW_DELETE,
            RolePermissions.CAN_NEW_RECOVER,
            RolePermissions.CAN_APPROVAL_PAGE_VIEW,
            RolePermissions.CAN_USER_PAGE_VIEW,
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_TASK_PAGE_VIEW,
            RolePermissions.CAN_REPORT_PAGE_VIEW,
            RolePermissions.CAN_FUNCTION_PAGE_VIEW,
            RolePermissions.CAN_TRASH_PAGE_VIEW,
            RolePermissions.CAN_BAG_REPORT_PAGE_VIEW,
        ]
        super_admin_permissions = [
            RolePermissions.CAN_NEW_CREATE,
            RolePermissions.CAN_NEW_EDIT,
            RolePermissions.CAN_NEW_DELETE,
            RolePermissions.CAN_NEW_RECOVER,
            RolePermissions.CAN_NEW_CATEGORY_CREATE,
            RolePermissions.CAN_APPROVAL_PAGE_VIEW,
            RolePermissions.CAN_USER_PAGE_VIEW,
            RolePermissions.CAN_USER_PAGE_EDIT,
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_TASK_PAGE_VIEW,
            RolePermissions.CAN_REPORT_PAGE_VIEW,
            RolePermissions.CAN_FUNCTION_PAGE_VIEW,
            RolePermissions.CAN_TRASH_PAGE_VIEW,
            RolePermissions.CAN_BAG_REPORT_PAGE_VIEW,
        ]
        check_params = (
            (self.user_staff, []),
            (self.user_admin, admin_permissions),
            (self.user_super_admin, super_admin_permissions),
        )

        for user, permissions in check_params:
            self.auth_user(user)
            response = self.client.get(url)
            self.assertEqual(
                set(response.data['permissions']), set(permissions),
                f'{response.data} : {user.role}'
            )

    def test_article_permission(self):
        article_1 = ArticleFactory(author=self.user_admin)
        article_2 = ArticleFactory(author=self.user)
        staff_permissions = [
        ]
        admin_permissions = [
            RolePermissions.CAN_ARTICLE_CREATE,
            RolePermissions.CAN_ARTICLE_EDIT,
            RolePermissions.CAN_ARTICLE_DELETE,
            RolePermissions.CAN_ARTICLE_ON_APPROVAL,
            RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
            RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
            RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
        ]
        admin_permissions_2 = [
            RolePermissions.CAN_ARTICLE_CREATE,
            RolePermissions.CAN_ARTICLE_EDIT,
            RolePermissions.CAN_ARTICLE_DELETE,
            RolePermissions.CAN_ARTICLE_ON_APPROVAL,
            RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
            RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
            RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
        ]
        super_permissions = [
            RolePermissions.CAN_ARTICLE_CREATE,
            RolePermissions.CAN_ARTICLE_EDIT,
            RolePermissions.CAN_ARTICLE_DELETE,
            RolePermissions.CAN_ARTICLE_ON_APPROVAL,
            RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
            RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
            RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
        ]
        check_params = (
            (self.user_staff, (staff_permissions, staff_permissions)),
            (self.user_admin, (admin_permissions, admin_permissions_2)),
            (self.user_super_admin, (super_permissions, super_permissions)),
        )

        self._check_permission(
            url=reverse_lazy('articles:permissions'),
            ids=[article_1.id, article_2.id],
            check_params=check_params,
        )

    def test_info_message_permission(self):
        info_message_1 = InfoMessageFactory(status=InfoMessageStatus.DRAFT)
        info_message_2 = InfoMessageFactory(status=InfoMessageStatus.PUBLISHED)
        staff_permissions = [
            RolePermissions.CAN_COMMENT_REPLY,
        ]
        admin_permissions_1 = [
            # Updated requirements permissions
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_INFO_MESSAGE_EDIT,  # ИП в статусе != "Опубликовано"
            RolePermissions.CAN_INFO_MESSAGE_DELETE,
            RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
            RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

            # legacy permissions
            RolePermissions.CAN_ADMIN_COMMENT_CREATE,
            RolePermissions.CAN_COMMENT_REPLY,
            RolePermissions.CAN_ADMIN_COMMENT_REPLY,
            RolePermissions.CAN_INFO_MESSAGE_RECOVER
        ]
        admin_permissions_2 = [
            # Updated requirements permissions
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_INFO_MESSAGE_DELETE,
            RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
            RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

            # legacy permissions
            RolePermissions.CAN_ADMIN_COMMENT_CREATE,
            RolePermissions.CAN_COMMENT_REPLY,
            RolePermissions.CAN_ADMIN_COMMENT_REPLY,
            RolePermissions.CAN_INFO_MESSAGE_RECOVER
        ]
        super_permissions_1 = [
            # Updated requirements permissions
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_INFO_MESSAGE_EDIT,  # ИП в статусе != "Опубликовано"
            RolePermissions.CAN_INFO_MESSAGE_DELETE,
            RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
            RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

            # legacy permissions
            RolePermissions.CAN_INFO_MESSAGE_COPY,
            RolePermissions.CAN_INFO_MESSAGE_ON_REVISION,
            RolePermissions.CAN_INFO_MESSAGE_REJECTED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_RECOVER,
            RolePermissions.CAN_ADMIN_COMMENT_CREATE,
            RolePermissions.CAN_COMMENT_REPLY,
            RolePermissions.CAN_ADMIN_COMMENT_REPLY,
        ]
        super_permissions_2 = [
            # Updated requirements permissions
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_INFO_MESSAGE_DELETE,
            RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
            RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

            # legacy permissions
            RolePermissions.CAN_INFO_MESSAGE_COPY,
            RolePermissions.CAN_INFO_MESSAGE_ON_REVISION,
            RolePermissions.CAN_INFO_MESSAGE_REJECTED_BY_USER,
            RolePermissions.CAN_INFO_MESSAGE_RECOVER,
            RolePermissions.CAN_ADMIN_COMMENT_CREATE,
            RolePermissions.CAN_COMMENT_REPLY,
            RolePermissions.CAN_ADMIN_COMMENT_REPLY,
        ]
        check_params = (
            (self.user_staff, (staff_permissions, staff_permissions)),
            (self.user_admin, (admin_permissions_1, admin_permissions_2)),
            (self.user_super_admin, (super_permissions_1, super_permissions_2)),
        )

        self._check_permission(
            url=reverse_lazy('info_messages:permissions'),
            ids=[info_message_1.id, info_message_2.id],
            check_params=check_params,
        )

    def test_category_permission(self):
        category_1 = get_create_category(author=self.user_admin)
        category_2 = get_create_category(author=self.user)
        CategoryUserFactory(user=self.user_admin, category=category_1, type=CategoryUserType.ADMIN)
        # Права админа
        admin_permissions = [
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_ARTICLE_CREATE,
            RolePermissions.CAN_CATEGORY_CREATE,

            RolePermissions.CAN_CATEGORY_EDIT,
            RolePermissions.CAN_CATEGORY_DELETE,
        ]
        super_permissions = [
            RolePermissions.CAN_INFO_MESSAGE_CREATE,
            RolePermissions.CAN_ARTICLE_CREATE,
            RolePermissions.CAN_CATEGORY_CREATE,
            RolePermissions.CAN_CATEGORY_EDIT,
            RolePermissions.CAN_CATEGORY_DELETE,
        ]
        check_params = (
            (self.user_staff, ([], [])),
            (self.user_admin, (
                admin_permissions,
                [RolePermissions.CAN_INFO_MESSAGE_CREATE, RolePermissions.CAN_ARTICLE_CREATE,]
            )),
            (self.user_super_admin, (super_permissions, super_permissions)),
        )

        self._check_permission(
            url=reverse_lazy('dictionaries:categories-permissions'),
            ids=[category_1.id, category_2.id],
            check_params=check_params,
        )

    def _check_permission(self, url, ids, check_params):
        json_ = json.dumps(dict(ids=ids))
        for user, permissions_list in check_params:
            self.auth_user(user)
            response = self.client.post(url, data=json_, content_type=self.CONTENT_TYPE_JSON)
            self.assertEqual(
                tuple(set(response.data[id_]) for id_ in ids),
                tuple(set(permissions) for permissions in permissions_list),
                f'{response.data} : {user.role}'
            )
