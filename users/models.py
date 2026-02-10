import logging
import re
from typing import List

from django.contrib.auth.models import AbstractUser, UserManager
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db import transaction
from django.db.models.functions import Coalesce
from django.utils.timezone import now as tz_now

from dictionaries.models import CategoryUserType
from sap_hr.models import EnterpriseStructure
from sap_hr.models import Leader
from sap_hr.models import SaleChannel
from sap_hr.models import Store
from storage.models import FileStorage
from users.choices import UserRole, UserImStaff, UserEnterpriseStructType

logger = logging.getLogger(__name__)


class UserQuerySet(models.QuerySet):

    def annotate_search_fields(self):
        qs = self.annotate(
            _fio=Coalesce('leader__fio', 'fio'),
            _phone=Coalesce('leader__phone', 'phone'),
            _email=Coalesce('leader__email', 'email', output_field=models.CharField()),
            _post_name=models.F('leader__post__name'),
            _post_group_name=models.F('leader__post__staff_group__name')
        ).order_by('fio')
        return qs

    def update_personal_data_from_leader(self):
        leader = Leader.objects.filter(id=models.OuterRef('leader_id'))
        return self.update(
            fio=models.Subquery(leader.values_list('fio')[:1]),
            email=models.Subquery(leader.values_list('email')[:1]),
            phone=models.Subquery(leader.values_list('phone')[:1])
        )

    def update_from_leaders(self):
        for user in self:
            if not user.leader:
                continue
            if user.username == user.leader.user_login:
                user.fio = user.leader.fio
                user.email = user.leader.email
                user.phone = user.leader.phone
                user.save()
            else:
                leader = user.leader
                user.leader = None
                user.save()
                if isinstance(leader, Leader):
                    leader.fix_user_relation()

    def fix_login_by_leader(self):
        users = self.filter(
            models.Q(leader__isnull=False) &
            ~models.Q(username=models.F('leader__user_login'))
        )
        users.update_from_leaders()

    def annotate_group_edit_subscribe(self):
        return models.Subquery(self.filter(id=models.OuterRef('id')).annotate(
            group_edit_subscribe=models.Case(
                models.When(
                    email__icontains='-dir@x5.ru',
                    then=False,
                ),
                models.When(
                    leader__post__staff_group__isnull=True,
                    then=False,
                ),
                default=models.F('leader__post__staff_group__edit_subscribe_info_message'),
                output_field=models.BooleanField(default=False)
            )
        ).values('group_edit_subscribe')[:1])

    def annotate_group_subscribe(self):
        return models.Subquery(self.filter(id=models.OuterRef('id')).annotate(
            group_subscribe=models.Case(
                models.When(
                    email__icontains='-dir@x5.ru',
                    then=False,
                ),
                models.When(
                    leader__post__staff_group__isnull=True,
                    then=False,
                ),
                default=models.F('leader__post__staff_group__default_subscribe_info_message'),
                output_field=models.BooleanField(default=False)
            )
        ).values('group_subscribe')[:1])

    def set_subscribe_from_postgroup(self):
        self.update(
            edit_subscribe_info_message=self.annotate_group_edit_subscribe(),
            subscribe_info_message=self.annotate_group_subscribe()
        )

    def update_from_leader(self):
        users = self.filter(
            leader__isnull=False,
            last_login__isnull=False
        ).filter(
            models.Q(email__isnull=True) |
            models.Q(email='') |
            models.Q(fio__isnull=True) |
            models.Q(fio='')
        )
        for_update = []
        for user in users:
            user.fio = user.leader.fio
            user.email = user.leader.email
            user.phone = user.leader.phone
            for_update.append(user)
        User.objects.bulk_update(for_update, ['fio', 'email', 'phone'])

    def update_targets(self):
        qs = self.exclude(leader__sap_codes_list=[])
        count = 0
        for user in qs:
            leader = user.leader
            count += user.update_targets(leader.sap_codes_list, leader.role)
        return count

    def get_super_admins(self):
        return self.filter(role=UserRole.SUPER_ADMIN)


class CustomUserManager(UserManager.from_queryset(UserQuerySet)):
    use_in_migrations = True


class User(AbstractUser):
    email = models.EmailField('Почта', blank=True, null=True, db_index=True)
    phone = models.CharField('Телефон', max_length=35, blank=True, null=True)
    fio = models.CharField('ФИО', max_length=150, blank=True, null=True, db_index=True)
    role = models.CharField('Роль', max_length=20, choices=UserRole.CHOICES, default=UserRole.STAFF)
    distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта', base_field=models.CharField(max_length=10), blank=True, null=True)
    subscribe_info_message = models.BooleanField('Подписаться на ИП', default=False)
    edit_subscribe_info_message = models.BooleanField('Доступность изменения согласия подписаться на ИП', default=False, blank=True)
    subscribe_bz = models.BooleanField('Подписаться на БЗ', default=False)
    im_staff = models.CharField('Я сотрудник', max_length=15, blank=True, null=True, choices=UserImStaff.CHOICES)
    enterprise_structures = models.ManyToManyField(
        EnterpriseStructure,
        related_name='users',
        through='UserEnterpriseStruct',
        through_fields=('user', 'enterprise_struct'),
    )

    leader = models.OneToOneField(Leader, verbose_name='Сотрудник', related_name='user', on_delete=models.SET_NULL, blank=True, null=True)
    first_name = None
    last_name = None
    photo = models.CharField('Фото', blank=True, null=True, default=None, max_length=200)

    # Поля для оптимизации работы с вложенными структурами, потенциально
    # содержат большие массивы id. Избегайте вывода данных в админ панель и апи.
    target_struct_branch_ids = ArrayField(verbose_name='Идентификаторы таргетинг', base_field=models.IntegerField(), blank=True, null=True)
    subscriber_struct_branch_ids = ArrayField(verbose_name='Идентификаторы подписок', base_field=models.IntegerField(), blank=True, null=True)
    available_im_ids = ArrayField(verbose_name='Доступный список идентификаторов ИП', base_field=models.IntegerField(), blank=True, null=True)
    available_article_ids = ArrayField(verbose_name='Доступный список идентификаторов Статей', base_field=models.IntegerField(), blank=True, null=True)
    available_news_ids = ArrayField(verbose_name='Доступный список идентификаторов Новостей', base_field=models.IntegerField(), blank=True, null=True)
    functions = models.ManyToManyField(
        'dictionaries.Function',
        related_name='users',
        through='dictionaries.FunctionUser',
        through_fields=('user', 'function'),
    )
    objects = CustomUserManager()

    class Meta(AbstractUser.Meta):
        ordering = ['-id']

    def save_subusers(self, subusers):
        subusers_new = []
        if subusers is None:
            return subusers_new  # если пустое значение, то вернём пустой список
        for subuser in subusers:
            instance, created = SubUser.objects.update_or_create(sub_id=subuser.id, user_id=self.pk)
            subusers_new.append(instance.sub_id)
        SubUser.objects.filter(user_id=self.pk).exclude(sub_id__in=subusers_new).delete()
        return subusers_new

    def get_field_name(self):
        return f'{self.fio} ({self.username})'

    def get_permissions(self):
        from utils.permission_objects import UserPermissions
        return UserPermissions(user=self).get_permissions()

    def get_fio(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        leader_fio = None
        if main_leader:
            leader_fio = main_leader.fio
        return leader_fio or self.fio

    def get_email(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        leader_email = None
        if main_leader:
            leader_email = main_leader.email
        return leader_email or self.email

    def get_phone(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        if main_leader:
            return main_leader.phone
        return self.phone

    def get_post_name(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        if main_leader and main_leader.post_id:
            return main_leader.post.name if main_leader.post else None

    def get_main_leader(self):
        if self.leader_id:
            return self.leader
        if not hasattr(self, '_main_leader'):
            self._main_leader = Leader.objects.filter(
                user_login=self.username
            ).order_by_main_first().select_related('post').first()
        return self._main_leader

    def get_staff_group_name(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        if main_leader and main_leader.post_id and main_leader.post.staff_group_id:
            return main_leader.post.staff_group.name

    def get_staff_group_id(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        if main_leader and main_leader.post_id and main_leader.post.staff_group_id:
            return main_leader.post.staff_group_id

    def get_staff_group(self):
        # todo: Требуется сделать через F
        main_leader = self.get_main_leader()
        if main_leader and main_leader.post_id and main_leader.post.staff_group_id:
            return main_leader.post.staff_group

    @classmethod
    def create_x5_user(cls, username: str, email=None, extra=None):
        username = username.lower()
        if email is None:
            email = f'{username.lower()}@x5.ru'

        with transaction.atomic(durable=True):
            user, is_create = User.objects.select_for_update().get_or_create(
                username=username,
                defaults=dict(email=email, subscribe_bz=True))
            if not user.leader_id:
                leader = user.get_main_leader()
                if not leader:
                    leader = Leader.objects.select_for_update().create_not_leader(username, extra)
                if not user.fio or not re.match(r'^\w+', user.fio):
                    user.fio = leader.fio
                user.leader = leader
                user.save()
                user.set_subscribe_from_postgroup(save=True)

        if '-dir' in username.lower():
            user.add_targets_by_store_code(username)

        return user, is_create

    def add_targets_by_store_code(self, username):
        email = f'{username.lower()}@x5.ru'
        store = Store.objects.extra(
            where=["%s ILIKE concat(store_code,'%%')"],
            params=[email]).first()
        if not store:
            return
        enterprise_structure = EnterpriseStructure.objects.filter(
            sap_code__iexact=store.store_code).first()
        if enterprise_structure:
            UserEnterpriseStruct.objects.bulk_create([
                UserEnterpriseStruct(
                    user_id=self.id,
                    enterprise_struct=enterprise_structure,
                    type=UserEnterpriseStructType.TARGET
                )
            ], ignore_conflicts=True)

    def is_role_admin_or_super_admin(self):
        """Администратор портала или суперадмин"""
        return self.role in [UserRole.ADMIN, UserRole.SUPER_ADMIN]

    def is_role_super_admin(self):
        """Суперадмин"""
        return self.role == UserRole.SUPER_ADMIN

    def is_role_staff(self):
        """Пользователь портала"""
        return self.role == UserRole.STAFF

    def is_role_admin(self):
        """Администратор портала"""
        return self.role == UserRole.ADMIN

    def get_admin_macro_paths(self):
        """
        Возвращает пути макрорегионов, где пользователь является администратором
        todo: Не реализованно пока
        """
        return []

    def save_enterprise_structs(self, enterprise_structs: List[int], type_: str):
        """
        Сохранение оргструктур пользователя
        """
        from users.tasks import update_available_data
        if enterprise_structs is None:
            return
        exists_ids = set(
            UserEnterpriseStruct.objects.filter(user=self).values_list('enterprise_struct_id', flat=True)
        )
        # Создаем что не нашли в БД
        for_create = [
            UserEnterpriseStruct(user=self, type=type_, enterprise_struct_id=enterprise_struct.id)
            for enterprise_struct in enterprise_structs
            if enterprise_struct.id not in exists_ids
        ]
        if for_create:
            UserEnterpriseStruct.objects.bulk_create(for_create, ignore_conflicts=True)
        # Удаляем что не пришло
        UserEnterpriseStruct.objects.filter(
            user=self,
            type=type_
        ).exclude(
            enterprise_struct_id__in=enterprise_structs
        ).delete()
        # Обновляем список доступных ИП, Статей
        transaction.on_commit(lambda: update_available_data.delay(self.id))

    @property
    def is_approvals(self):
        return self.approvals.need_approval().exists()

    @property
    def leader_type(self):
        if self.leader_id:
            return self.leader.leader_type

    @property
    def leader_type_display(self):
        if self.leader_id:
            return self.leader.get_leader_type_display()

    @property
    def subscribe_distribution_channels(self):
        sale_channels = SaleChannel.objects.none()
        if isinstance(self.distribution_channel_codes, list):
            sale_channels = SaleChannel.objects.filter(code__in=self.distribution_channel_codes)
        return sale_channels

    def set_subscribe_from_postgroup(self, save=False):
        postgroup = self.get_staff_group()
        self.last_login = None
        if postgroup:
            self.edit_subscribe_info_message = postgroup.edit_subscribe_info_message
            self.subscribe_info_message = postgroup.default_subscribe_info_message
        if save:
            self.save()
        return self

    def is_admin_any_categories(self):
        return self.user_categories.filter(
            type=CategoryUserType.ADMIN
        ).exists()

    def is_admin_article_categories(self, article):
        ids = self.user_categories.filter(
            type=CategoryUserType.ADMIN,
        ).values_list('category_id', flat=True)
        return article.categories.filter(id__in=ids).exists()

    def make_flat_enterprise_tree(self, save=False):
        """
        Делаем плоский список структур и сохраняем два списка.
        target_struct_branch_ids - Таргетинг
        subscriber_struct_branch_ids - Подписки
        """
        self.target_struct_branch_ids = self.get_target_struct_branch_ids()
        self.subscriber_struct_branch_ids = self.get_subscriber_struct_branch_ids()
        if save:
            self.save()
        return self

    def get_target_struct_branch_ids(self) -> list:
        target_struct = self.enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        target_struct_branch_ids = set(target_struct.branch_id())
        return list(target_struct_branch_ids)

    def get_subscriber_struct_branch_ids(self) -> list:
        subscriber_struct = self.enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
        )
        subscriber_struct_branch_ids = set(subscriber_struct.branch_id())
        return list(subscriber_struct_branch_ids)

    def update_available_im_list(self, save=False):
        self.make_flat_enterprise_tree()
        self.available_im_ids = list(self.get_available_im())
        if save:
            self.save()

    def update_available_article_list(self, save=False):
        self.available_article_ids = list(self.get_available_articles())
        if save:
            self.save()

    def update_available_news_list(self, save=False):
        self.available_news_ids = list(self.get_available_news())
        if save:
            self.save()

    def get_available_im(self) -> set:
        from info_messages.models import InfoMessage
        qs = InfoMessage.objects.get_subscriber_query(self).values_list('id', flat=True)
        im_ids = set(qs)
        return im_ids

    def get_available_articles(self) -> set:
        from articles.models import Article
        qs = Article.objects.get_available_articles(self).values_list('id', flat=True)
        im_ids = set(qs)
        return im_ids

    def get_available_news(self) -> set:
        from articles.models import New
        qs = New.objects.get_available_news(self).values_list('id', flat=True)
        im_ids = set(qs)
        return im_ids

    def update_last_login(self):
        self.last_login = tz_now()
        self.save()

    def get_from_info(self):
        info_list = [
            self.get_fio(),
            self.get_post_name(),
            self.get_email(),
        ]
        return ', '.join([i for i in info_list if i])

    @property
    def has_privacy_restrictions(self):
        email = self.get_email() or ''
        if '-dir@x5.ru' in email.lower():
            return True

    def update_targets(self, sap_codes, role):
        """

        Обновление привязки к оргструктуре
        :param sap_codes: [
        "E1007568",
        "E1007930",
        ]
        :leader_type:
        :return:
        """
        count = 0

        if role in ["ТМ", "РНП",  "РД"]:
            node_path_list = list(Store.objects.filter(store_code__in=sap_codes).values_list('node_path', flat=True))
            enterprise_structs = EnterpriseStructure.objects.filter(path__in=node_path_list)
        else:
            enterprise_structs = EnterpriseStructure.objects.filter(sap_code__in=sap_codes)
        exists_ids = set(
            UserEnterpriseStruct.objects.filter(user=self).values_list('enterprise_struct_id', flat=True)
        )
        # Создаем что не нашли в БД
        for_create = [
            UserEnterpriseStruct(user=self, type=UserEnterpriseStructType.TARGET, enterprise_struct_id=enterprise_struct.id)
            for enterprise_struct in enterprise_structs
            if enterprise_struct.id not in exists_ids
        ]
        if for_create:
            count = len(UserEnterpriseStruct.objects.bulk_create(for_create, ignore_conflicts=True))
        return count

    def get_info_from_ad(self):
        from utils.ldap_utils import GetPersonalInfo
        email = self.get_email()
        if not email:
            email = f'{self.username}@x5.ru'
        data = GetPersonalInfo(email=email).run()
        return data

    def update_photo(self, data):
        img = FileStorage.create_from_bytes(
            data,
            file_name=f'{self.username}_thumbnail.jpg',
            description=f'photo of user {self.username}')
        self.photo = img.proxy_url()
        self.save()


class SubUser(models.Model):
    sub = models.ForeignKey(User, verbose_name='Заместитель', related_name='subs', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='sub_users', on_delete=models.CASCADE)

    class Meta:
        unique_together = ('sub', 'user')
        verbose_name = 'Заместитель'
        verbose_name_plural = 'Заместители'


# region Enterprise tree
class UserEnterpriseStructQuerySet(models.QuerySet):
    def subscriptions(self):
        return self.filter(
            type=UserEnterpriseStructType.SUBSCRIPTION
        )

    def targets(self):
        return self.filter(
            type=UserEnterpriseStructType.TARGET
        )

    def has_im_subscribers(self):
        return self.filter(user__subscribe_info_message=True)

    def extract_emails(self) -> list:
        emails = []
        for item in self:
            email = item.user.get_email()
            if email:
                emails.append(email)
        return emails


class UserEnterpriseStruct(models.Model):
    """
    Модель: Привязка пользователя к оргструктуре
    """
    user = models.ForeignKey(User, verbose_name='Пользователь', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.SET_NULL)
    type = models.CharField('Тип привязки', max_length=20, choices=UserEnterpriseStructType.CHOICES, default=UserEnterpriseStructType.SUBSCRIPTION)

    objects = UserEnterpriseStructQuerySet.as_manager()

    class Meta:
        unique_together = ('user', 'enterprise_struct', 'type')
        verbose_name = 'Привязка пользователя к оргструктуре'
        verbose_name_plural = 'Привязка пользователя к оргструктуре'

    def is_target(self):
        return self.type == UserEnterpriseStructType.TARGET

# endregion
