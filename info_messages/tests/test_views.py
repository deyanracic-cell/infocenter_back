import json
from datetime import timedelta
from unittest.mock import patch

from django.urls import reverse_lazy
from django.utils import timezone

from approvals.choices import ApprovalRole, ApprovalStatus
from approvals.tests.factories import ApprovalFactory
from articles.choices import AccessType
from articles.models import New
from articles.tests.factories import ArticleFactory
from articles.tests.factories import NewFactory
from config.models import DistributionConfiguration
from dictionaries.tests.factories import (
    FunctionFactory, AsuzDeviationTypesFactory,
    AsuzRoleFactory, GeographyFactory
)
from info_messages.choices import InfoMessageStatus, RequestInfoMessageStatus
from info_messages.models import (
    InfoMessage,
    InfoMessageTask,
    InfoMessageComment,
    RequestInfoMessage
)
from info_messages.tests.factories import (
    InfoMessageFactory, InfoMessageTaskFactory, InfoMessageCommentFactory,
    InfoMessageRecipientFactory, RequestInfoMessageFactory
)
from sap_hr.choices import NodeTypeEnterprise
from sap_hr.tests.factories import EnterpriseStructureFactory, PostGroupFactory, LeaderFactory
from users.choices import UserRole
from users.models import User
from users.tests.factories import UserFactory, UserEnterpriseStructFactory
from utils.permissions import RolePermissions
from utils.tests import CustomViewTestCase


class InfoMessageViewTest(CustomViewTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_super_admin = UserFactory(role=UserRole.SUPER_ADMIN)
        cls.user_admin = UserFactory(role=UserRole.ADMIN)
        cls.user_staff = UserFactory(role=UserRole.STAFF)

    def setUp(self) -> None:
        super().setUp()
        self.info_message = InfoMessageFactory()
        self.function = FunctionFactory()
        self.enterprise_structure = EnterpriseStructureFactory(type=NodeTypeEnterprise.RETAIL_CHAIN)
        self.article = ArticleFactory(author=self.user)
        self.postgroup = PostGroupFactory()
        self.asuz_deviation_type = AsuzDeviationTypesFactory()
        self.asuz_role = AsuzRoleFactory()

    def test_list(self):
        self._test_list('info_messages:list', self.info_message)

    def test_trash_list(self):
        info_message = InfoMessageFactory(author=self.user, status=InfoMessageStatus.ON_APPROVAL, is_delete=True)
        self._test_list('info_messages:trash', info_message)

    def test_favourites_list(self):
        info_message = InfoMessageFactory(author=self.user, status=InfoMessageStatus.ON_APPROVAL)
        info_message.favourites.set([self.user])

        url = reverse_lazy('info_messages:favourites_list')
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == info_message.pk], [info_message.pk])
        self.assertEqual(response.status_code, 200)

    def test_list_filters(self):
        # outgoing
        info_message = InfoMessageFactory(
            author=self.user,
            status=InfoMessageStatus.PUBLISHED,
            access_type=AccessType.FEDERAL
        )
        url = reverse_lazy('info_messages:list') + '?msg_type=outgoing'
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == info_message.pk], [info_message.pk])
        self.assertEqual(response.status_code, 200)

        # incoming
        distribution_channel_codes = ['Z1']
        leader = LeaderFactory()
        user_with_leader: User = UserFactory(
            role=UserRole.ADMIN,
            leader=leader,
            distribution_channel_codes=distribution_channel_codes
        )
        # subscription
        user_enterprise = UserEnterpriseStructFactory(user=user_with_leader)

        info_message = InfoMessageFactory(
            author=user_with_leader,
            status=InfoMessageStatus.PUBLISHED,
            distribution_channel_codes=distribution_channel_codes,
            access_type=AccessType.FEDERAL
        )
        info_message.enterprise_structures.add(user_enterprise.enterprise_struct)
        info_message.post_groups.add(leader.post.staff_group)
        url = reverse_lazy('info_messages:list') + '?msg_type=incoming'
        self.auth_user(user_with_leader)
        user_with_leader.make_flat_enterprise_tree(save=True)
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == info_message.pk], [info_message.pk])
        self.assertEqual(response.status_code, 200)

        # outgoing_not_published
        info_message = InfoMessageFactory(author=self.user, status=InfoMessageStatus.ON_APPROVAL)
        url = reverse_lazy('info_messages:list') + '?msg_type=outgoing_not_published'
        self.auth_user(self.user)
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual([row['id'] for row in rows if row['id'] == info_message.pk], [info_message.pk])
        self.assertEqual(response.status_code, 200)

    def test_create(self):
        info_message = self._test_create('info_messages:list', InfoMessage, 'about',)  # type: InfoMessage
        self.assertEqual(info_message.infomessageenterprisestruct_set.count(), 1)
        self.assertEqual(info_message.approvals.count(), 1)
        self.assertEqual(info_message.infomessagepostgroup_set.count(), 1)

        # проверка валидации полей в случае включенной отправки на email
        data = self._generate_data(is_email=True)
        self._test_response_create('info_messages:list', status_code=400, data=data)

        # проверка создания в случае включенной отправки на email
        extra_fields = {
            'is_email': True,
            'notification_distribution_channel_codes': ['T1'],
            'notification_enterprise_structures': [self.enterprise_structure.pk],
            'notification_post_groups': [self.postgroup.pk]
        }
        data = self._generate_data(**extra_fields)
        self._test_response_create('info_messages:list', status_code=201, data=data)

    def test_detail(self):
        info_message = InfoMessageFactory()  # type: InfoMessage
        info_message.functions.set([FunctionFactory(), FunctionFactory()])
        self._test_detail('info_messages:manage', info_message)

    def test_edit(self):
        data = self._generate_data()
        data['access'] = 'all'
        info_message = self._test_edit('info_messages:manage', InfoMessageFactory(), 'about', data)
        self.assertEqual(InfoMessageTask.objects.filter(info_message=info_message).count(), 1)
        self.assertEqual(info_message.infomessageenterprisestruct_set.count(), 1)
        self.assertEqual(info_message.infomessagepostgroup_set.count(), 1)

        # тест ошибки должности
        url = reverse_lazy('info_messages:manage', kwargs=dict(pk=info_message.pk))
        data = {
            'content_html': 'content_html 111',
            'geography': 'tc5',
            "postgroup": [],
        }
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 400)

        # тест
        data = {
            'content_html': 'content_html 222',
            'geography': 'tc5',
            "postgroup": [1],
        }
        response = self.client.patch(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['id'], info_message.pk)
        info_message = InfoMessage.objects.filter(pk=response.data['id']).first()
        self.assertEqual(info_message.content_html, data['content_html'])

    def test_delete(self):
        self._test_delete('info_messages:manage', InfoMessageFactory())

    def test_many_delete(self):
        ids = [
            InfoMessageFactory().pk,
            InfoMessageFactory().pk,
            InfoMessageFactory().pk,
        ]
        response = self.client.delete(reverse_lazy('info_messages:list'), data={'ids': ids})
        self.assertEqual(response.status_code, 204)
        delete_count = InfoMessage.objects.filter(pk__in=ids, is_delete=True).count()
        self.assertEqual(delete_count, 3, ids)

    def _generate_data(self, **kwargs):
        data = {
            'about': 'about',
            'recipient': 'recipient',
            'geography_id': GeographyFactory(is_active=True).id,
            'copy_emails': ['qwe@x5.ru', 'qwe2@x5.ru'],
            'title_img': None,
            'content_html': 'content_html',
            'access_type': AccessType.REGIONAL,
            'plan_public_date': '2021-09-06T11:26:32+03:00',
            'need_send_my_work': False,
            'is_email': False,
            'is_secret': False,
            'initiator': self.user.pk,
            'articles': [self.article.pk],
            'functions': [self.function.pk],
            'init_function_id': self.function.pk,
            'enterprise_struct': [self.enterprise_structure.pk],
            'postgroup': [self.postgroup.pk],
            'recipients': [{'user': self.user.pk, 'role': 'copy'}],
            'approvals': [
                {
                    'user': self.user.pk,
                    'role': ApprovalRole.APPROVAL_IM,
                },
            ],
            'attachments': [
                {
                    'order_num': 2,
                    'url': 'url',
                    'name': 'attachment',
                    'format': 'format',
                    'size': 10,
                    'about': 'about',
                    'type': 'attachment'
                },
                {
                    'order_num': 2,
                    'url': 'url',
                    'name': 'media',
                    'format': 'format',
                    'size': 10,
                    'about': 'about',
                    'type': 'media'
                }
            ],
            'tasks': [
                {
                    "order_num": 1,
                    "asuz_deviation_type_id": self.asuz_deviation_type.id,
                    "title": "Пересвет",
                    "description": "это текст описания задачи",
                    "asuz_role_id": self.asuz_role.id,
                    "lead_time_in_minutes": 60,
                    "staging_dt": "2022-10-04T12:35:26.262424+03:00",
                    "deadline_dt": "2022-10-15T12:35:26.262424+03:00",
                    "days_to_dedline": 5,
                    "enterprise_struct_id": [self.enterprise_structure.pk],
                    "distribution_channel_codes": [],
                    "need_control": True,
                    "asuz_role_control_id": [
                        self.asuz_role.id
                    ],
                    "need_photo": True,
                    "task_access": "filter"
                }
            ],
            "is_stock": True,
            "is_pos": False,
            "stock_valid_from_date": "2022-12-14T12:35:26.262424+03:00",
            "stock_valid_to_date": "2022-12-23T12:35:26.262424+03:00"

        }
        data.update(kwargs)
        return data

    def test_date_list(self):
        """
        Тест списка дат
        """
        days_count = 5
        for days in range(days_count):
            InfoMessageFactory(plan_public_date=timezone.now() - timedelta(days=days))
        url = reverse_lazy('info_messages:date_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['results']), days_count, response.data)

    def test_titles(self):
        url = reverse_lazy('info_messages:titles')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['results']), 1, response.data)

    def test_chain(self):
        info_message1 = InfoMessageFactory()
        info_message2 = InfoMessageFactory(parent=info_message1)
        InfoMessageFactory(parent=info_message1)
        InfoMessageFactory(parent=info_message1)
        url = reverse_lazy('info_messages:chain', kwargs=dict(pk=info_message2.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['results']), 4, response.data)

    def test_copy(self):

        # создадим и авторизуемся под согласующим
        user_approval = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user_approval)

        # создадим инфописьмо и согласования к нему
        info_message = InfoMessageFactory(author=user_approval, about=self.generate_uniq_code())
        ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        info_message.functions.add(FunctionFactory(), FunctionFactory())

        # отправим запрос на копирование инфописьма и объектов к нему
        data = {
            "chain_type": "addition",
            "is_copy_attachments": True,
        }
        url = reverse_lazy('info_messages:copy', kwargs=dict(pk=info_message.pk))
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        copy = InfoMessage.objects.filter(pk=response.data['id']).first()
        # сравним код ответа
        self.assertEqual(response.status_code, 200, response.data)

        # в БД найдем исходное инфописьмо и копию
        ids = [info_message.id, copy.id]
        count = InfoMessage.objects.filter(pk__in=ids, about=info_message.about).count()
        self.assertEqual(count, 2, ids)
        self.assertEqual(copy.functions.count(), 2)
        self.assertEqual(copy.approvals.count(), 1)

    def test_like(self):
        self._test_like('info_messages', InfoMessageFactory())

    def test_approvals_list(self):
        ApprovalFactory(
            info_message=self.info_message, user=self.user, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        url = reverse_lazy('info_messages:approvals', kwargs=dict(pk=self.info_message.pk))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['results'][0]['user']['username'], self.user.username, response.data)

    def test_statuses(self):

        user_approval = UserFactory(role=UserRole.ADMIN, is_staff=True)
        self.auth_user(user_approval)
        tomorrow = timezone.now() + timedelta(days=1)
        info_message = InfoMessageFactory(author=user_approval, plan_public_date=tomorrow)
        approval = ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        url = reverse_lazy('info_messages:on_approval', kwargs=dict(pk=info_message.pk))
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)

        url = reverse_lazy('info_messages:agreed', kwargs=dict(pk=info_message.pk))
        data = dict(approval_id=approval.pk)
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        url = reverse_lazy('info_messages:published', kwargs=dict(pk=info_message.pk))
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)

        # Запрос под автором
        user_author = UserFactory(role=UserRole.STAFF, is_staff=True)
        self.auth_user(user_author)
        info_message = InfoMessageFactory(
            author=user_author,
            author_id=user_author.id,
            status=InfoMessageStatus.PUBLISHED
        )
        data = {
            "chain_type": "addition",
            "is_copy_attachments": True,
        }
        url = reverse_lazy('info_messages:on_revision', kwargs=dict(pk=info_message.pk))
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 400, response.data)

        # Запрос под пользователем у которого есть все права (админ) - доступа быть должен
        user_admin = UserFactory(role=UserRole.ADMIN)
        self.auth_user(user_admin)
        url = reverse_lazy('info_messages:on_revision', kwargs=dict(pk=info_message.pk))
        data = {
            "chain_type": "addition",
            "is_copy_attachments": True,
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)

        # тест списка согласований за
        url = reverse_lazy('info_messages:agreed_for', kwargs=dict(pk=self.info_message.pk))

        # проверка пользователя
        response = self.client.get(url)
        self.assertEqual(response.status_code, 400, response.data)

        # проверка статуса <> ON_APPROVAL
        response = self.client.get(url)
        self.assertEqual(response.status_code, 400, response.data)

        # проверка статуса = ON_APPROVAL - должен вернуться пустой список
        self.info_message.status = InfoMessageStatus.ON_APPROVAL
        self.info_message.save()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, [], response.data)

        # проверка заполненного списка
        ApprovalFactory(
            info_message=self.info_message, user=self.user, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data[0]['get_status_display'], 'Черновик', response.data)

    def test_approval_validation(self):
        user_approval = UserFactory(role=UserRole.ADMIN, is_staff=True)
        self.auth_user(user_approval)
        tomorrow = timezone.now() + timedelta(days=1)
        info_message = InfoMessageFactory(author=user_approval, plan_public_date=tomorrow)
        InfoMessageTaskFactory(info_message=info_message, staging_dt=timezone.now() - timedelta(days=2))
        ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        url = reverse_lazy('info_messages:on_approval', kwargs=dict(pk=info_message.pk))
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url)
        self.assertEqual(response.status_code, 400, response.data)

    def test_change_status_to_draft(self):
        user_approval = UserFactory(role=UserRole.ADMIN, is_staff=True)
        self.auth_user(user_approval)
        tomorrow = timezone.now() + timedelta(days=1)
        info_message = InfoMessageFactory(
            author=user_approval, plan_public_date=tomorrow, status=InfoMessageStatus.ON_APPROVAL)
        InfoMessageTaskFactory(info_message=info_message, staging_dt=tomorrow)
        ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        url = reverse_lazy('info_messages:on_draft', kwargs=dict(pk=info_message.pk))
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)
        info_message.refresh_from_db()
        self.assertEqual(info_message.status, InfoMessageStatus.DRAFT, info_message.status)

    def test_publish_after_fin_approved(self):
        """
        Проверка автоматической публикации статьи после последнего
        согласования Финальным согласующим при условии "немедленной публикации"
        """
        user_approval = UserFactory(role=UserRole.ADMIN, is_staff=True)
        self.auth_user(user_approval)
        info_message = InfoMessageFactory(author=user_approval, plan_public_date=None, is_publish_immediately=True)
        approval = ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.APPROVAL_IM, need_approval=True
        )
        fin_approval = ApprovalFactory(
            info_message=info_message, user=user_approval, role=ApprovalRole.FIN_APPROVAL_IM, need_approval=True
        )
        url = reverse_lazy('info_messages:on_approval', kwargs=dict(pk=info_message.pk))
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url)
        self.assertEqual(response.status_code, 200, response.data)

        # Согласуем обычным согласующим
        url = reverse_lazy('info_messages:agreed', kwargs=dict(pk=info_message.pk))
        data = dict(approval_id=approval.pk)
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        info_message.refresh_from_db()
        fin_approval.refresh_from_db()
        # Проверяем что статус у Фин согласующего изменился
        # и теперь он доступен для согласования
        self.assertEqual(fin_approval.status, ApprovalStatus.ON_APPROVAL)
        self.assertEqual(info_message.status, InfoMessageStatus.ON_APPROVAL)

        # Согласуем от лица финального согласующего
        url = reverse_lazy('info_messages:agreed', kwargs=dict(pk=info_message.pk))
        data = dict(approval_id=fin_approval.pk)
        with patch("celery.app.task.Task.delay", return_value=1):
            response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        info_message.refresh_from_db()
        fin_approval.refresh_from_db()
        self.assertEqual(fin_approval.status, ApprovalStatus.AGREED)
        self.assertEqual(info_message.status, InfoMessageStatus.PUBLISHED)

    def test_restore_from_trash(self):
        info_message = InfoMessageFactory(is_delete=True)
        # InfoMessageTaskFactory(info_message=info_message, is_delete=True)
        NewFactory(info_message=info_message, is_delete=True)

        # отправим запрос на восстановление из корзины
        url = reverse_lazy('info_messages:restore_from_trash', kwargs=dict(pk=info_message.pk))
        response = self.client.put(url)
        self.assertEqual(response.status_code, 200, response.data)

        # в БД найдем инфописьмо
        info_message = InfoMessage.objects.filter(pk=info_message.pk).first()
        self.assertEqual(info_message.is_delete, False)

        # в БД найдем задачи
        tasks = InfoMessageTask.objects.filter(info_message_id=info_message.id).all()
        for item in tasks:
            self.assertEqual(item.is_delete, False)

        # в БД найдем новости
        news = New.objects.filter(info_message_id=info_message.id).all()
        for item in news:
            self.assertEqual(item.is_delete, False)

    def test_permissions(self):
        # Роль = суперадмин
        super_admin_permissions = [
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
        # Роль = администратор
        admin_permissions = [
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
        # Пользователь = инициатор ИП
        # Пользователь = согласующий
        # Пользователь = финальный согласующий

        stuff_permissions = [
            # Updated requirements permissions
            RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

            # legacy permissions
            RolePermissions.CAN_COMMENT_REPLY,
            ]

        im_initiator_stuff = InfoMessageFactory(initiator=self.user_staff, status=InfoMessageStatus.DRAFT)
        im_approval_stuff = InfoMessageFactory(initiator=self.user_admin, status=InfoMessageStatus.DRAFT)
        ApprovalFactory(
            info_message=im_approval_stuff,
            user=self.user_staff,
            role=ApprovalRole.APPROVAL_IM,
            need_approval=True
        )

        im_fin_approval_stuff = InfoMessageFactory(initiator=self.user_admin, status=InfoMessageStatus.DRAFT)
        ApprovalFactory(
            info_message=im_fin_approval_stuff,
            user=self.user_staff,
            role=ApprovalRole.FIN_APPROVAL_IM,
            need_approval=True
        )

        check_params = (
            # Пользователь = инициатор ИП
            (self.user_staff, stuff_permissions, im_initiator_stuff.pk),
            # Пользователь = согласующий
            (self.user_staff, stuff_permissions, im_approval_stuff.pk),
            # Пользователь = финальный согласующий
            (self.user_staff, stuff_permissions, im_fin_approval_stuff.pk),
            # Пользователь = админ
            (self.user_admin, admin_permissions, im_initiator_stuff.pk),
            # Пользователь = суперадмин
            (self.user_super_admin, super_admin_permissions, im_initiator_stuff.pk),
        )
        for user, permissions, im_pk in check_params:
            self.auth_user(user)
            url = reverse_lazy('info_messages:manage', kwargs=dict(pk=im_pk))
            response = self.client.get(url)
            self.assertEqual(set(response.data['permissions']), set(permissions), f'{response.data} : {user.role}')

    def test_autocomplete(self):
        url = reverse_lazy('info_messages:autocomplete')
        response = self.client.get(url)
        rows = response.data['results']
        self.assertEqual(rows[0]['id'], self.info_message.pk)
        self.assertEqual(response.status_code, 200)

    def test_getting_emails_for_distribution(self):
        # check debug mode
        expected_emails_1 = ['test@debug.local']
        expected_emails_2 = ['test@copy.local']
        config = DistributionConfiguration.get_solo()
        config.debug_emails = expected_emails_1
        config.save()
        user_approval = UserFactory(role=UserRole.ADMIN, is_staff=True)
        self.auth_user(user_approval)
        info_message = InfoMessageFactory(
            author=user_approval,
            plan_public_date=None,
            is_publish_immediately=True,
            copy_emails=expected_emails_2,
            copy_participant=False
        )

        emails = info_message.get_emails_for_distribution()
        self.assertListEqual(expected_emails_1, emails)

        # check production mode from copy_emails
        config.debug = False
        config.save()
        emails = info_message.get_emails_for_distribution()
        self.assertListEqual(expected_emails_2, emails)


class InfoMessageTaskViewTest(CustomViewTestCase):

    def test_list(self):
        info_message = InfoMessageFactory(status=InfoMessageStatus.PUBLISHED)
        # Видна только эта задача
        InfoMessageTaskFactory(info_message=info_message)
        InfoMessageTaskFactory(info_message=info_message)
        InfoMessageTaskFactory(info_message=info_message)

        url = reverse_lazy('info_messages:tasks_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['results']), 3, response.data)


class InfoMessageCommentTest(CustomViewTestCase):
    def test_list(self):
        comment = InfoMessageCommentFactory()
        child_comment = InfoMessageCommentFactory(parent=comment)
        child_child_comment = InfoMessageCommentFactory(parent=child_comment)
        url = reverse_lazy('info_messages:comments', kwargs=dict(pk=comment.info_message_id))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        result_comment = response.data['results'][0]
        result_child_comment = result_comment['comments'][0]
        result_child_child_comment = result_child_comment['comments'][0]
        self.assertEqual(result_comment['comment'], comment.comment, response.data)
        self.assertEqual(result_child_comment['comment'], child_comment.comment, response.data)
        self.assertEqual(result_child_child_comment['comment'], child_child_comment.comment, response.data)

    def test_create(self):
        info_message = InfoMessageFactory()
        url = reverse_lazy('info_messages:comments', kwargs=dict(pk=info_message.pk))
        data = {
            'comment': 'comment',
            'parent': None,
        }
        response = self.client.post(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue('permissions' in response.data, response.data)

    def test_edit(self):
        comment = InfoMessageCommentFactory()
        url = reverse_lazy(
            'info_messages:comments_manage',
            kwargs=dict(pk=comment.pk, info_message_id=comment.info_message_id)
        )
        data = {
            'comment': 'comment',
        }
        response = self.client.put(url, data=json.dumps(data), content_type=self.CONTENT_TYPE_JSON)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(InfoMessageComment.objects.filter(id=comment.pk, comment=data['comment']).exists())

    def test_delete(self):
        comment = InfoMessageCommentFactory()
        url = reverse_lazy(
            'info_messages:comments_manage',
            kwargs=dict(pk=comment.pk, info_message_id=comment.info_message_id)
        )
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204, response.data)
        self.assertFalse(InfoMessageComment.objects.filter(id=comment.pk).exists())


class InfoMessageRecipientsTest(CustomViewTestCase):
    def test_list(self):
        recipient = InfoMessageRecipientFactory()
        url = reverse_lazy('info_messages:recipients', kwargs=dict(pk=recipient.info_message_id))
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        result_recipient = response.data['results']
        self.assertEqual(len(result_recipient), 1, response.data)


class RequestInfoMessagesTest(CustomViewTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_super_admin = UserFactory(role=UserRole.SUPER_ADMIN)
        cls.user_admin = UserFactory(role=UserRole.ADMIN)
        cls.user_staff = UserFactory(role=UserRole.STAFF)

    def setUp(self) -> None:
        super().setUp()
        self.info_message = InfoMessageFactory()
        self.request_info_message = RequestInfoMessageFactory()
        self.function = FunctionFactory()

    def _generate_data(self, **kwargs):
        data = {
            "about": "Название темы будущего инфописьма",
            "recipient": "от ДК и выше",
            "plan_public_date": "2023-05-28T10:18:37+03:00",
            "geography": "тут текст до 150 символов",
            "content_html": "текст описание",
            "user_comment": "Комментарий пользователя к запросу",
            "init_function_id": self.function.pk,
            "attachments": [
                {
                    'order_num': 2,
                    'url': 'url',
                    'name': 'attachment',
                    'format': 'format',
                    'size': 10,
                    'about': 'about',
                    'type': 'attachment'
                },
                {
                    'order_num': 2,
                    'url': 'url',
                    'name': 'media',
                    'format': 'format',
                    'size': 10,
                    'about': 'about',
                    'type': 'media'
                }
            ],
        }
        data.update(kwargs)
        return data

    def test_create(self):
        request_info_message = self._test_create(
            'info_messages:request_info_messages', RequestInfoMessage, 'about',
        )  # type: RequestInfoMessage
        self.assertEqual(request_info_message.attachments.count(), 2)

        # проверка валидации обязательных полей
        data = self._generate_data(geography=None)
        self._test_response_create('info_messages:request_info_messages', status_code=400, data=data)

    def test_edit(self):
        data = self._generate_data()
        data['status'] = RequestInfoMessageStatus.ACCEPTED
        info_message = self._test_edit(
            'info_messages:request_info_messages_edit', RequestInfoMessageFactory(),
            'about', data)
        self.assertEqual(info_message.attachments.count(), 2)
        self.assertEqual(info_message.status, RequestInfoMessageStatus.ACCEPTED)

    def test_list(self):
        self._test_list('info_messages:request_info_messages', self.request_info_message)

    def test_detail(self):
        request_info_message = RequestInfoMessageFactory()  # type: RequestInfoMessage
        self._test_detail('info_messages:request_info_messages_edit', request_info_message)

    def test_delete(self):
        """
        Проверяем работу исключений в случаях:
        1. Если статус не New
        2. Пользователь не имеет право на удаление
        :return:
        """
        self._test_full_delete('info_messages:request_info_messages_edit', RequestInfoMessageFactory())
        request_im: RequestInfoMessage = RequestInfoMessageFactory()
        request_im.set_status_done()
        self._test_full_delete('info_messages:request_info_messages_edit', request_im, status_code=403)
