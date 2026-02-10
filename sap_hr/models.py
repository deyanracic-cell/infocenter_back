import logging
import re
from typing import List, AnyStr

from django.contrib.postgres.fields import ArrayField
from django.db import models, IntegrityError
from django.db.models import F, OuterRef, Exists
from django.utils.timezone import now as tz_now

from sap_hr.choices import NodeType, LeaderType, NodeTypeEnterprise, StoreTypeEnterprise, StoreStatus
from utils.models import DateModelMixin

stream_logger = logging.getLogger('streams')

logger = logging.getLogger(__name__)


class PostGroupQuerySet(models.QuerySet):

    def get_default_postgroup(self):
        return self.filter(is_default_postgroup_for_post=True).first()

    def get_office_posts(self):
        return self.filter(is_office=True)


class PostGroup(models.Model):
    """
    Модель группы должностей
    """
    name = models.CharField('Название группы', max_length=255)
    parent = models.ForeignKey('self', verbose_name='Родительская группа', related_name='children',
                               on_delete=models.SET_NULL, blank=True, null=True)
    sort_order = models.IntegerField('Сортировка', default=0)

    edit_subscribe_info_message = models.BooleanField(
        'Доступ к редактированию согласия',
        blank=True, default=False,
        help_text=(
            'Доступность изменения флага согласия на рассылку инфописем по'
            ' умолчанию для пользователя данной группы'
        )
    )
    default_subscribe_info_message = models.BooleanField(
        'Согласие на рассылку по умолчанию',
        blank=True, default=False,
        help_text=(
            'Согласие на рассылку инфописем по умолчанию для пользователя данной группы'
        )
    )
    is_default_postgroup_for_post = models.BooleanField(
        'Базовая группа должностей', blank=True, default=False
    )
    is_office = models.BooleanField('В офисе', default=False, help_text='Признак офисной группы должностей')

    objects = PostGroupQuerySet.as_manager()

    class Meta:
        verbose_name = 'Группа должности'
        verbose_name_plural = 'Группы должностей'
        ordering = ('sort_order',)

    def __str__(self):
        return self.name


class PostQuerySet(models.QuerySet):

    def get_regional_director_post(self):
        qs = self.filter(name__iexact='управляющий магазина')
        return qs.first()

    def get_default(self, username=None):
        staff_group = PostGroup.objects.get_default_postgroup()
        post, _ = self.get_or_create(
            is_default_post=True,
            defaults={
                "code": "0000000000",
                "name": "Не определена",
                "staff_group": staff_group,
                "is_default_post": True,
            }
        )
        return post

    def get_office_positions(self):
        return self.filter(staff_group__is_office=True).distinct()

    def get_or_create_by_ad_title(self, title):
        """
        Поиск или создание новой должности на основании
        данных полученных из ActiveDirectory.
        """
        existed = self.filter(name__iexact=title).first()
        if existed:
            return existed
        staff_group = PostGroup.objects.get_default_postgroup()
        code = f'AD_{tz_now().microsecond}'
        new = Post.objects.create(name=title, code=code, staff_group=staff_group)
        return new


class Post(DateModelMixin):
    """
    Модель: Должность
    """
    code = models.CharField('Код должности в SAP', max_length=10, unique=True)
    name = models.CharField('Название должности', max_length=100)
    staff_group = models.ForeignKey(PostGroup, verbose_name='Название группы', on_delete=models.SET_NULL, blank=True, null=True)
    is_default_post = models.BooleanField('Должность по умолчанию', default=False)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = 'Должность'
        verbose_name_plural = 'Должности'

    def __str__(self):
        return self.name

    def is_office(self):
        return self.staff_group.is_office

    @property
    def post_not_defined(self):
        if self.code == "0000000000":
            return True
        return False


class StoreQuerySet(models.QuerySet):
    def active(self, flag=True):
        if flag:
            qs = self.filter(store_status__in=StoreStatus.active_values)
        else:
            qs = self.exclude(store_status__in=StoreStatus.active_values)
        return qs


class Store(DateModelMixin):
    store_code = models.CharField('Код магазина SAP', max_length=30, unique=True)
    store_name = models.CharField('Название магазина', max_length=255)
    store_status = models.CharField('Статус завода', max_length=100, blank=True, null=True)
    store_email = ArrayField(verbose_name='Адреса электронной почты', base_field=models.CharField(max_length=50),
                             blank=True, null=True)
    network_code = models.CharField('Код торговой сети', max_length=5, blank=True, null=True)
    cfo_code = models.CharField('ЦФО', max_length=31)
    mvz_code = models.CharField('МВЗ', max_length=32, blank=True, null=True)
    mvp_code = models.CharField('МВП', max_length=33, blank=True, null=True)
    distribution_channel_code = models.CharField('Канал сбыта', max_length=5, blank=True, null=True)
    node_path = models.CharField('Путь до узла', max_length=50, blank=True, null=True)
    open_date_plan = models.DateField('Плановая дата открытия магазина', blank=True, null=True)
    close_date_plan = models.DateField('Плановая дата закрытия магазина', blank=True, null=True)
    open_date_fact = models.DateField('Фактическая дата открытия магазина', blank=True, null=True)
    close_date_fact = models.DateField('Фактическая дата закрытия магазина', blank=True, null=True)
    is_new_concept = models.BooleanField('Новый концепт', blank=True, null=True)
    dark_store = models.BooleanField('Dark store', blank=True, null=True)
    employees_json = models.JSONField('Не обработанные данные по сотрудникам', blank=True, null=True)

    objects = StoreQuerySet.as_manager()

    class Meta:
        verbose_name = 'Магазин'
        verbose_name_plural = 'Магазины'

    def __str__(self):
        return self.store_name

    def change_by_params(self, **kwargs):
        change = False
        for name, value in kwargs.items():
            if getattr(self, name) != value:
                stream_logger.info(f'Store:change_by_params:name:{name}:{getattr(self, name)}:{value}')
                setattr(self, name, value)
                change = True
        return change

    @property
    def is_active(self):
        return self.store_status in StoreStatus.active_values


class Node(DateModelMixin):
    mdm_code = models.CharField('Код MDM', max_length=15)
    sap_code = models.CharField('Код SAP', max_length=15, unique=True)
    name = models.CharField('Наименование', max_length=255)
    node_type = models.CharField('Тип', max_length=30, choices=NodeType.CHOICES)
    path = models.CharField('Путь', max_length=100, unique=True)
    is_active = models.BooleanField('Активна')

    class Meta:
        verbose_name = 'Структура единица'
        verbose_name_plural = 'Структуры единицы'

    def __str__(self):
        return self.name

    def change_by_params(self, mdm_code, name, path, is_active):
        if self.mdm_code != mdm_code or self.name != name or self.path != path or self.is_active != is_active:
            self.mdm_code = mdm_code
            self.name = name
            self.path = path
            self.is_active = is_active
            return True
        return False


class LeaderQuerySet(models.QuerySet):

    def get_sort_order(self, leader_id):
        sort_order_field = models.F('post__staff_group__sort_order')
        group_data = Leader.objects.filter(pk=leader_id).values(sort_order=sort_order_field).first()
        if group_data:
            return group_data['sort_order']

    def order_by_main_first(self):
        return self.order_by(F('main_tn').desc(nulls_first=True))

    def not_leaders(self):
        return self.filter(leader_type=LeaderType.OFFICE, tn__startswith='non_tn_')

    @staticmethod
    def generate_non_tn():
        tn_num = tz_now().timestamp()
        return f'non_tn_{tn_num}'

    def get_store_name(self, email):
        store = Store.objects.extra(
            where=["%s ILIKE concat(store_code,'%%')"],
            params=[email]).first()
        if store:
            return store.store_name

    def create_not_leader(self, username='', extra=None):
        fio = 'ФИО не определено'
        if extra and extra.fio:
            fio = extra.fio
        leader_type = LeaderType.OFFICE
        post = Post.objects.get_default()
        email = ''
        if '-dir' in username.lower():
            email = f'{username}@x5.ru'
            post = Post.objects.get_regional_director_post() or post
            fio = self.get_store_name(email) or fio
            leader_type = LeaderType.WERK
        return self.create(
            leader_type=leader_type,
            tn=self.generate_non_tn(),
            fio=fio,
            stell_code=post.code,
            stell_text=post.name,
            email=extra.x5_email if extra else email,
            user_login=username,
            post=post,
        )

    def update_users_personal_data(self):
        from users.models import User
        ids = list(self.values_list('id', flat=True))
        users = User.objects.filter(leader_id__in=ids)
        users.update_from_leaders()


class Leader(DateModelMixin):
    leader_type = models.CharField('Тип руководителя', max_length=30, choices=LeaderType.CHOICES, default=LeaderType.OFFICE)

    ts_code = models.CharField('Код ТС', max_length=30, blank=True, null=True)
    ts_portal_code = models.CharField('Код ТС (портал)', max_length=30, blank=True, null=True)
    territory_code = models.CharField('Код территории', max_length=30, blank=True, null=True)
    macro_code = models.CharField('Код макрорегиона', max_length=30, blank=True, null=True)
    div_code = models.CharField('Код дивизиона', max_length=30, blank=True, null=True)
    div_portal_code = models.CharField('Код дивизиона (портал)', max_length=30, blank=True, null=True)
    cl_code = models.CharField('Код кластера', max_length=30, blank=True, null=True)
    cl_portal_code = models.CharField('Код кластера (портал)', max_length=30, blank=True, null=True)
    cfo_code = models.CharField('Код ЦФО', max_length=30, blank=True, null=True)
    cfo_portal_code = models.CharField('Код ЦФО (портал)', max_length=30, blank=True, null=True)

    main_tn = models.CharField('Основной табельный номер', max_length=30, blank=True, null=True)
    tn = models.CharField('Табельный номер', max_length=30, unique=True)
    fio = models.CharField('ФИО', max_length=255, db_index=True)
    role = models.CharField('Роль SAP HR', max_length=255, blank=True, null=True)
    stell_code = models.CharField('Код должности', max_length=30)
    stell_text = models.CharField('Наименование должности', max_length=200)
    employ_percent = models.CharField('Процент занятости', max_length=20, blank=True, null=True)
    email = models.CharField('Электронная почта', max_length=200, blank=True, null=True, db_index=True)
    phone = models.CharField('Мобильный телефон', max_length=50, blank=True, null=True)
    gender = models.CharField('Пол', max_length=50, blank='')
    user_login = models.CharField('Логин в AD', max_length=30, blank=True, null=True)
    hr_code = models.CharField('Код HR', max_length=30, blank=True, null=True)
    spv_type = models.CharField('Признак привязки супервайзера', max_length=5, blank=True, null=True)
    from_ad = models.BooleanField(
        'Информация из AD', help_text="Информация получена из ActiveDirectory", default=False, blank=True)

    post = models.ForeignKey(Post, verbose_name='Должность', related_name='leaders', on_delete=models.PROTECT,
                             blank=True, null=True)
    sap_codes_list = ArrayField(
        verbose_name='SAP codes list', base_field=models.CharField(max_length=10), default=list, blank=True, null=True)

    objects = LeaderQuerySet.as_manager()

    class Meta:
        verbose_name = 'Руководитель'
        verbose_name_plural = 'Руководители'

    def __str__(self):
        return f'{self.get_leader_type_display()}: {self.fio}({self.tn})'

    def get_sap_code(self):
        ...

    def get_target_type(self):
        return {
            LeaderType.REGION: NodeTypeEnterprise.REGION,
            LeaderType.WERK: NodeTypeEnterprise.MARKET,
        }.get(self.leader_type)

    def change_by_params(self, **kwargs):
        change = False
        for name, value in kwargs.items():
            if getattr(self, name) != value:
                setattr(self, name, value)
                change = True
        return change

    @property
    def edit_subscribe_info_message(self):
        value = True
        if self.post and self.post.staff_group:
            value = self.post.staff_group.edit_subscribe_info_message
        return value

    @property
    def default_subscribe_info_message(self):
        value = True
        if self.post and self.post.staff_group:
            value = self.post.staff_group.default_subscribe_info_message
        return value

    def fix_user_relation(self):
        from users.models import User
        user = User.objects.filter(username=self.user_login).first()
        if user:
            user.leader = self
            try:
                user.save()
            except IntegrityError:
                logger.error(f'Обновление персональных данных пользователя id:{user.id} не удалось.')

    def get_real_leader_type(self):
        return LeaderType.OFFICE

    def fix_leader_type(self):
        self.leader_type = self.get_real_leader_type()
        self.save()

    def update_targets(self):
        # return count of created targets
        count = 0
        if hasattr(self, 'user') and self.user:
            count = self.user.update_targets(self.sap_codes_list, self.role)
        return count

    def get_valide_tn(self, tn):
        developer_list = [
            '99999999'
        ]
        if len(tn) != 8:
            tn = tn.zfill(8)
        if tn in developer_list:
            # Для внешнего персонала такого как разработчики из АД
            # приходят одинаковые табельные номера, чтобы не ломать функционал
            # генерируем синтетический табельный номер
            m_sec = tz_now().timestamp().as_integer_ratio()[1]
            tn = f'developer_{tn}_{m_sec}'
        return tn

    def update_from_ad(self):
        if not hasattr(self, 'user'):
            return self
        data = self.user.get_info_from_ad()
        if not data:
            return self
        first_name = data.get('first_name')
        middle_name = data.get('middle_name')
        last_name = data.get('last_name')
        fio = ' '.join([n for n in [last_name, first_name, middle_name] if n])
        phone = data.get('phone')
        tn = data.get('tn')  # без лидирующих нулей
        post_title = data.get('post_title')
        photo = data.get('photo')  # байт-код

        if fio:
            self.fio = fio
        if phone:
            self.phone = phone
        if tn:
            self.tn = self.get_valide_tn(tn)
        if post_title:
            self.post = Post.objects.get_or_create_by_ad_title(post_title)
            self.stell_code = self.post.code
            self.stell_text = self.post.name
        if photo and not self.user.photo:
            self.user.update_photo(photo)
        self.from_ad = True
        self.save()
        return self


class SaleChannel(models.Model):
    code = models.CharField('Код МДМ', max_length=20, unique=True)
    name = models.CharField('Наименование', max_length=100)
    profile = models.CharField('Профиль', max_length=10, blank=True, null=True)
    is_active = models.BooleanField('Активен')

    class Meta:
        verbose_name = 'Канал сбыта'
        verbose_name_plural = 'Каналы сбыта'

    def __str__(self):
        return f'{self.name}({self.code})'


class EnterpriseStructureQuerySet(models.QuerySet):

    def for_view(self):
        return self.filter(is_view=True)

    def ts5_only(self):
        retail_chain = self.model.objects.retail_chain()
        return self.filter(path__startswith=models.Subquery(retail_chain.values('path')[:1]))

    def retail_chain(self):
        return self.filter(type=NodeTypeEnterprise.RETAIL_CHAIN, sap_code='C')

    def markets(self):
        return self.filter(type=NodeTypeEnterprise.MARKET)

    def exclude_markets(self):
        return self.exclude(type=NodeTypeEnterprise.MARKET)

    def is_view(self):
        return self.filter(is_view=True)

    def with_child_elements(self):
        batch_size = 1000
        path_list = self.distinct().values_list('path', flat=True)
        qs = self.none()
        if path_list:
            batches = (path_list[i:i + batch_size] for i in range(0, len(path_list), batch_size))
            q_filter = models.Q()
            for batch in batches:
                q_filter |= models.Q(path__regex='^({})'.format('|'.join(map(re.escape, batch))))
            qs = EnterpriseStructure.objects.filter(q_filter)
        return qs

    def parents(self):
        path_list = []
        for item in self:
            path_list.extend(item.parents_path_list())
        return EnterpriseStructure.objects.filter(path__in=path_list)

    def by_codes(self, codes: List[AnyStr]):
        market = EnterpriseStructure.objects.filter(
            path__startswith=OuterRef('path'),
            is_view=True,
            distribution_channel_code__in=codes,
            type=NodeTypeEnterprise.MARKET
        )
        return self.filter(Exists(market))

    def by_type(self, node_type):
        codes = StoreTypeEnterprise.ITEMS
        if node_type != NodeTypeEnterprise.MARKET:
            qs = self.by_codes(codes)
        else:
            qs = self.filter(
                is_view=True,
                distribution_channel_code__in=codes,
                type=NodeTypeEnterprise.MARKET
            )
        return qs

    def branch_id(self):
        child_ids = self.with_child_elements().for_view().only('id')
        parents_ids = self.parents().for_view().only('id')
        return parents_ids.union(child_ids).values_list('id', flat=True)

    def not_active_enterprise_structure(self):
        stores_non_active = Store.objects.active(False).filter(
            store_code=OuterRef('sap_code')
        )
        return self.for_view().filter(models.Exists(stores_non_active))

    def deactivate_by_store_status(self):
        qs = self.not_active_enterprise_structure()
        count = qs.count()
        qs.update(is_view=False)
        return {'count': count}

    def update_from_store(self):
        from integrations.utils import UpdateEnterprise
        stores_ids = list(Store.objects.all().values_list('id', flat=True))
        UpdateEnterprise(type_=NodeTypeEnterprise.MARKET, ids=stores_ids).run()

    def exclude_region_exception(self):
        from config.models import DistributionConfiguration
        config = DistributionConfiguration.get_solo()
        exception_structs = config.exception_enterprise_structures.values_list('id', flat=True)
        return self.exclude(
            id__in=exception_structs
        )

    def extract_store_emails(self):
        enterprise_structures = self.markets()
        stores = Store.objects.filter(
            store_code__in=enterprise_structures.values_list(
                'sap_code',
                flat=True
            )
        )
        emails_list = stores.values_list('store_email', flat=True)
        # [['email']] to ['email']
        return [e for emails in emails_list for e in emails]


class EnterpriseStructure(models.Model):
    """
    Модель: Описание дерева оргструктуры
    """
    name = models.CharField('Наименование', max_length=255)
    path = models.CharField('Путь до узла', max_length=255, unique=True, db_index=True)
    type = models.CharField('Тип', max_length=30, choices=NodeTypeEnterprise.CHOICES)
    sap_code = models.CharField('Код SAP', max_length=15, db_index=True)
    is_view = models.BooleanField('Отображать', default=True)
    distribution_channel_code = models.CharField('Канал сбыта', max_length=5, blank=True, null=True)

    objects = EnterpriseStructureQuerySet.as_manager()

    class Meta:
        verbose_name = 'Дерево оргструктуры'
        verbose_name_plural = 'Дерево оргструктуры'

    def __str__(self):
        return f'{self.name}({self.path} - {self.type})'

    def change_by_params(self, name, path, is_view):
        if self.name != name or self.path != path or self.is_view != is_view:
            self.name = name
            self.path = path
            self.is_view = is_view
            return True
        return False

    @classmethod
    def get_path(cls, node_path, werk_code=None, spv_code=None):
        if spv_code:
            return f'{node_path}:{spv_code}:{werk_code}'
        elif werk_code:
            return f'{node_path}:{werk_code}'
        return f'{node_path}'

    def parents_path_list(self, include_current=False):
        path = self.path.split(":")
        nodes = path[0].split(".")
        result = []
        if len(path) == 1:
            # Если формат пути для узла, т.е. не содержит элементов после ':'),
            # то отсекаем последний (текущий) элемент
            nodes.pop()
        for i, _ in enumerate(nodes, start=1):
            result.append('.'.join(nodes[:i]))
        if include_current:
            # включаем текущий элемент в список
            result.append(self.path)
        return result

    def parents(self, include_current=False):
        path = self.path.split(":")
        nodes = path[0].split(".")
        parent_paths = []
        if len(path) == 1:
            # Если формат пути для узла, т.е. не содержит элементов после ':'),
            # то отсекаем последний (текущий) элемент
            nodes.pop()
        for i, _ in enumerate(nodes, start=1):
            parent_paths.append('.'.join(nodes[:i]))
        if include_current:
            # включаем текущий элемент в список
            parent_paths.append(self.path)
        return EnterpriseStructure.objects.filter(path__in=parent_paths)

    def get_next_path_pattern(self):
        return rf'^{self.path}[\:|\.]\w+$'

    def get_next_child(self):
        search_pattern = self.get_next_path_pattern()
        return self.available_elements().filter(path__regex=search_pattern)

    def available_elements(self):
        return EnterpriseStructure.objects.by_codes(codes=StoreTypeEnterprise.ITEMS)
