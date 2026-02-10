import datetime
import logging
import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.contrib.postgres.search import TrigramWordSimilarity
from django.core.files.base import ContentFile
from django.db import models
from django.db import transaction
from django.db.models import IntegerField, F
from django.db.models import Q
from django.db.models.fields import Field
from django.db.models.functions import Cast, ExtractDay, TruncDate, Coalesce, Concat
from django.db.models.functions import Greatest
from django.template.loader import get_template
from django.utils import timezone
from django.utils.timezone import now as tz_now
from rest_framework.exceptions import ValidationError, PermissionDenied

from approvals.choices import ApprovalStatus
from approvals.models import Approval
from articles.choices import AccessType, LikeType
from config.models import DistributionConfiguration, AsuzConfiguration
from dictionaries.models import AsuzStatus, AsuzRole, AsuzDeviationTypes
from dictionaries.models import Function, Category
from distributions import utils
from distributions.tasks import task_comment_email_notification
from distributions.utils import EmailSend
from distributions.utils import FileLoader
from history.models import HistoryInfoMessageStatus
from info_messages.choices import (
    InfoMessageStatus, InfoMessageRecipientRole, InfoMessageAttachmentType,
    InfoMessageChainType, InfoMessageToType, InfoMessageAccess,
    SelectionType, NotificationAccess, UpdateStatus, RequestInfoMessageStatus
)
from info_messages.utils import EfficientInLookup
from notifications.choices import (
    NotificationType, NotificationCategory, NotificationChapter)
from sap_hr.models import EnterpriseStructure, Store
from sap_hr.models import Post, PostGroup, Leader
from temp_storage.choices import DraftType
from temp_storage.models import Draft
from temp_storage.models import S3File
from users.choices import UserEnterpriseStructType
from users.models import User, UserEnterpriseStruct
from utils.models import (
    DateModelMixin, CreateModelMixin, CounterQuerySetMixin,
    PermissionQuerySetMixin, file_path, NULLIFIED)
from utils.wkhtmltopdf_toc.views import render_pdf_from_template

logger = logging.getLogger(__name__)

Field.register_lookup(EfficientInLookup, lookup_name='ineff')


class InfoMessageQuerySet(PermissionQuerySetMixin, CounterQuerySetMixin):

    def get_field_weight(self, field_name):
        weights = {
            'about': 'A',
            'number': 'B',
            'content_html': 'C'
        }
        weight = weights.get(field_name, 'D')

        return weight

    def v_search(self,  fields, search_text):
        """Полнотекстовый поиск"""
        search_text = search_text.strip() if search_text else search_text
        vector = None
        search_method = 'icontains'
        q_filter = Q()
        for field in fields:
            weight = self.get_field_weight(field)
            if not vector:
                vector = SearchVector(field, weight=weight)
            else:
                vector += SearchVector(field, weight=weight)
            q_filter |= Q(**{f'{field}__{search_method}': search_text})
        query = SearchQuery(search_text, search_type='websearch')

        qs = self.annotate(
            search=vector,
            rank=SearchRank(vector, query),
        ).filter(Q(q_filter)).order_by('-rank', F('plan_public_date').desc(nulls_last=True))

        return qs

    def t_search(self, fields, search_text):
        search_text = search_text.strip() if search_text else search_text

        vector = None
        for field in fields:
            weight = self.get_field_weight(field)
            if not vector:
                vector = SearchVector(field, weight=weight)
            else:
                vector += SearchVector(field, weight=weight)
        query = SearchQuery(search_text, search_type='websearch')

        similarity_list = [TrigramWordSimilarity(search_text, field) for field in fields]
        if len(fields) > 1:
            qs = self.annotate(
                similarity=Greatest(*similarity_list),
            )
        else:
            qs = self.annotate(
                similarity=TrigramWordSimilarity(search_text, fields[0]),
            )
        qs = qs.annotate(
            rank=SearchRank(vector, query)
        )
        qs = qs.filter(
            similarity__gt=0.3
        ).order_by("-rank", "-similarity", F('plan_public_date').desc(nulls_last=True))
        return qs.distinct()

    def chain(self, parent_id):
        """
        Цепочка писем
        """
        return self.filter(Q(parent_id=parent_id) | Q(id=parent_id))

    def by_post_group_query(self, sort_order):
        """ИП по группам должностей"""
        return self.filter(post_groups__sort_order__lte=sort_order)

    def agreed(self):
        return self.filter(
            status=InfoMessageStatus.AGREED
        )

    def ready_to_publish(self):
        return self.active().agreed().filter(
            models.Q(plan_public_date__lte=tz_now()) |
            models.Q(is_publish_immediately=True)
        )

    def active(self, flag=True):
        return self.exclude(is_delete=flag)

    def published(self):
        return self.filter(status=InfoMessageStatus.PUBLISHED)

    def not_published(self):
        return self.exclude(status=InfoMessageStatus.PUBLISHED)

    def access_all(self):
        return self.filter(access=InfoMessageAccess.ALL)

    def filter_by_user_role(self, user):

        if user.is_role_admin_or_super_admin():
            qs = self
        else:
            qs = self.filter(
                Q(status=InfoMessageStatus.PUBLISHED, access=InfoMessageAccess.ALL) |
                self.members_query(user) |
                self.subscriber_query(user)  # Медленный сбор данных (+11 запросов)
            )

        return qs

    def filter_permission(self, user):
        """
        Для оптимизации вывода данных оставляем только самые необходимые поля.
        Так же можно использовать исключение тяжелых полей, на тот случай если
        будет не удобно.
        defer(
            "html_template",
            "enterprise_structures",
            "content_html",
            "change_last_user",
            "initiator",
            "copy_emails",
            "distribution_channel_codes",
            "cap",
            "post_groups",
            "functions",
            "categories",
            "favourites",
            "posts",
            "notification_access",
            "notification_distribution_channel_codes",
            "notification_post_groups",
            "notification_enterprise_structures",
            "pdf_file",
            "copy_participant"
        )
        """
        qs = self.filter_by_user_role(user)
        return qs.only(
            "id",
            "about",
            "plan_public_date",
            "geography",
            "recipient",
            "recipient_count",
            "stock_valid_from_date",
            "stock_valid_to_date",
            "pos_valid_from_date",
            "pos_valid_to_date",
            "parent_id",
            "number",
            "access_type",
            "status",
            "chain_type",
            "author"
        )

    def subscriber_filter(self, user):
        return self.filter(self.subscriber_query(user)).only(
            "id",
            "about",
            "create_dt",
            "plan_public_date",
            "is_publish_immediately",
            "need_send_my_work",
            "is_delete",
            "is_email",
            "is_secret",
            "number",
            "_from",
            "to",
            "geography",
            "control",
            "access_type",
            "recipient",
            "url",
            "recipient_count",
            "status",
            "chain_type",
            "stock_valid_from_date",
            "stock_valid_to_date",
            "pos_valid_from_date",
            "pos_valid_to_date",
            "author",
            "parent",
        )

    def subscriber_query(self, user: User):
        qs = Q(
           id__in=user.available_im_ids or []
        )
        return qs

    def get_subscriber_query(self, user):
        user_post_group = user.get_staff_group_id()
        target_struct_branch_ids = user.target_struct_branch_ids or []
        subscriber_struct_branch_ids = user.subscriber_struct_branch_ids or []
        functions = list(user.functions.all().values_list('id', flat=True))
        target_struct_branch = EnterpriseStructure.objects.filter(id__in=target_struct_branch_ids).values_list('id', flat=True)
        subscriber_struct_branch = EnterpriseStructure.objects.filter(id__in=subscriber_struct_branch_ids).values_list('id', flat=True)

        qs = Q(
            status=InfoMessageStatus.PUBLISHED,
            post_groups__id__exact=user_post_group,
        ) & Q(
            Q(
                enterprise_structures__id__ineff=target_struct_branch
            ) |
            Q(
                enterprise_structures__id__ineff=subscriber_struct_branch,
                functions__id__in=functions
            )
        )
        return self.filter(qs)

    def members_filter(self, user):
        return self.filter(self.members_query(user))

    def members_query(self, user):
        return Q(
            Q(approvals__user_id=user.id) |
            Q(initiator_id=user.id) |
            Q(author_id=user.id)
        )

    def annotate_category_id(self):
        category = Category.objects.filter(info_messages__id=models.OuterRef('id'))
        return self.annotate(
            category_id=models.Subquery(category.values('id')[:1])
        )

    def secret_filter(self, is_local_environment):
        qs = self
        if not is_local_environment:
            qs = qs.filter(is_secret=False)
        return qs

    def annotate_initiator_fio(self):
        qs = self.annotate(initiator_fio=Coalesce(F('initiator__leader__fio'), F('initiator__fio')))
        return qs

    def annotate_author_fio(self):
        qs = self.annotate(author_fio=Coalesce(F('author__leader__fio'), F('author__fio')))
        return qs

    def annotate_unpublished_changes(self):
        drafts = Draft.objects.filter(
            object_type=DraftType.INFO,
            object_id=models.OuterRef('id')
        )
        qs = self.annotate(
            unpublished_changes=models.Exists(drafts)
        )
        return qs

    def not_draft_number(self):
        return self.exclude(number='draft')

    def annotate_number(self):
        return self.annotate(
            _number=models.Case(
                models.When(
                    parent_id__isnull=True,
                    then=models.F('number')
                ),
                default=Concat(
                    F('parent__number'),
                    models.Value('/'),
                    F('number')
                )
            )
        )

    def annotate_combo_about_text(self):
        return self.annotate_number().annotate(
            _about=Concat(
                F('_number'),
                models.Value(' '),
                F('about'),
                models.Case(
                    models.When(
                        plan_public_date__isnull=True,
                        then=models.Value(''),
                    ),
                    default=Concat(
                        models.Value(' '),
                        models.Func(
                            F('plan_public_date'),
                            models.Value('DD.MM.YYYY'),
                            function='to_char',
                            output_field=models.CharField()
                        )
                    )
                ),
                output_field=models.CharField()
            )
        )


class InfoMessage(DateModelMixin, models.Model):
    need_send_my_work = models.BooleanField('Передать в Моя работа', default=False)
    is_delete = models.BooleanField('Удалена', default=False)
    is_relevant = models.BooleanField('Актуально', default=True)
    is_email = models.BooleanField('E-mail', default=False)
    is_secret = models.BooleanField('Коммерческая тайна', default=False)
    title_img = models.ImageField('Шапка письма', blank=True, null=True)
    number = models.CharField('Номер', max_length=30, blank=True, null=True)
    _from = models.CharField('От кого', max_length=150, blank=True, null=True)
    to = models.CharField('Кому', max_length=150, choices=InfoMessageToType.CHOICES, blank=True, default=None, null=True)
    geography = models.ForeignKey('dictionaries.Geography', verbose_name='География', default=None, null=True, on_delete=models.SET_NULL)
    copy_emails = ArrayField(verbose_name='Адреса копии', base_field=models.CharField(max_length=150), blank=True, null=True)
    distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта', base_field=models.CharField(max_length=10), blank=True, null=True)
    about = models.CharField('Тема', max_length=150, blank=True, null=True)
    control = models.CharField('Контроль', max_length=150, blank=True, null=True)
    access_type = models.CharField('Тип доступа', max_length=30, choices=AccessType.CHOICES, blank=True, null=True)
    recipient = models.CharField('Получатель', max_length=30, blank=True, null=True)
    status = models.CharField('Статус', max_length=30, choices=InfoMessageStatus.CHOICES, default=InfoMessageStatus.DRAFT)
    chain_type = models.CharField('Тип цепочки письма', max_length=30, choices=InfoMessageChainType.CHOICES, blank=True, null=True)
    access = models.CharField('Выбор доступа', max_length=30, choices=InfoMessageAccess.CHOICES, default=InfoMessageAccess.FILTER)
    url = models.CharField('URL', max_length=1000, blank=True, null=True)
    recipient_count = models.IntegerField('Количество получателей', default=0)
    content_html = models.TextField('Описание')
    plan_public_date = models.DateTimeField('Плановая дата публикации', blank=True, null=True, default=None)
    functions = models.ManyToManyField(Function, verbose_name='Функции', related_name='info_messages', blank=True)
    init_function = models.ForeignKey(Function, verbose_name='Функция инициатор', related_name='init_function_info_messages', null=True, default=None, on_delete=models.SET_NULL)
    articles = models.ManyToManyField('articles.Article', verbose_name='Статьи', related_name='info_messages', blank=True)
    favourites = models.ManyToManyField(User, verbose_name='В избранном', related_name='favourite_info_messages', blank=True)
    posts = models.ManyToManyField(Post, verbose_name='Должности', related_name='info_messages')
    author = models.ForeignKey(User, verbose_name='Автор', related_name='info_messages', on_delete=models.PROTECT)
    change_last_user = models.ForeignKey(User, verbose_name='Пользователь последнего изменения', related_name='change_info_messages', on_delete=models.PROTECT)
    parent = models.ForeignKey('self', verbose_name='Родительское письмо', related_name='children', on_delete=models.PROTECT, blank=True, null=True)
    initiator = models.ForeignKey(User, verbose_name='Инициатор', related_name='initiator_info_messages', on_delete=models.PROTECT)
    cap = models.ForeignKey('InfoMessageCap', verbose_name='Шапка', related_name='info_messages', on_delete=models.SET_NULL, blank=True, null=True)
    enterprise_structures = models.ManyToManyField(EnterpriseStructure, related_name='info_messages', through='InfoMessageEnterpriseStruct', through_fields=('info_message', 'enterprise_struct'),)
    post_groups = models.ManyToManyField(PostGroup, related_name='info_messages', through='InfoMessagePostGroup', through_fields=('info_message', 'postgroup'),)
    is_publish_immediately = models.BooleanField('Опубликовать немедленно', blank=True, default=False)
    notification_access = models.CharField(max_length=15, choices=NotificationAccess.CHOICES, blank=True, default=None, null=True)
    notification_distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта для рассылки', base_field=models.CharField(max_length=10), blank=True, null=True)
    notification_post_groups = models.ManyToManyField(PostGroup, related_name='info_messages_notification', through='InfoMessageNotificationPostGroup', through_fields=('info_message', 'postgroup'),)
    notification_enterprise_structures = models.ManyToManyField(EnterpriseStructure, related_name='info_messages_notification', through='InfoMessageNotificationEnterpriseStruct', through_fields=('info_message', 'enterprise_struct'),)
    pdf_file = models.FileField('PDF файл', blank=True, null=True, default=None, upload_to=file_path, max_length=200)
    html_template = models.TextField('HTML шаблон', blank=True, null=True, default=None, help_text='HTML шаблон инфо. письма для тела сообщения в почте')
    is_stock = models.BooleanField('По акции', default=False)
    is_pos = models.BooleanField('По POS материалам', default=False)
    stock_pos_valid_from_date = models.DateTimeField('Дата начала действия POS/Акции', blank=True, default=None, null=True)
    stock_pos_valid_to_date = models.DateTimeField('Дата окончания действия  POS/Акции', blank=True, default=None, null=True)
    copy_participant = models.BooleanField('Добавить в копию участников ИП', default=False)
    stock_valid_from_date = models.DateTimeField('Дата начала действия Акции', blank=True, null=True, default=None)
    stock_valid_to_date = models.DateTimeField('Дата окончания действия Акции', blank=True, null=True, default=None)
    pos_valid_from_date = models.DateTimeField('Дата начала действия POS', blank=True, null=True, default=None)
    pos_valid_to_date = models.DateTimeField('Дата окончания действия POS', blank=True, null=True, default=None)
    creation_request = models.OneToOneField('info_messages.RequestInfoMessage', verbose_name='Запрос на создание ИП', on_delete=models.CASCADE, **NULLIFIED, related_name='info_message')
    send_to_store = models.BooleanField('Включить в рассылку магазины', default=False)

    objects = InfoMessageQuerySet.as_manager()

    class Meta:
        verbose_name = 'Информационное письмо'
        verbose_name_plural = 'Информационные письма'
        ordering = ('-id', )

    def __str__(self):
        return f'Письмо: {self.number or self.pk}'

    def save(self, *args, **kwargs):
        self.set_number()
        super().save(*args, **kwargs)
        transaction.on_commit(self.update_task_order_num)

    def update_task_order_num(self):
        tasks = self.info_tasks.order_by('order_num')
        number = 1
        for_update = []
        for task in tasks:
            task.order_num = number
            task.title = task.generate_title()
            number += 1
            for_update.append(task)
        InfoMessageTask.objects.bulk_update(
            for_update, ['order_num', 'title']
        )

    def destroy(self):
        """
        Удаление инфописьма
        """
        # Удалять все подчиненные согласования
        self.approvals.all().delete()
        self.info_tasks.created_asuz(False).delete()
        self.info_tasks.created_asuz(True).reject()
        # Отмечать все подчиненные новости статусом Удалено
        self.news.update(is_delete=True)
        self.is_delete = True
        self.is_relevant = False
        self.save()

    def add_view(self, user):
        """
        Добавление просмотра
        """
        try:
            InfoMessageView.objects.get_or_create(user=user, info_message=self)
        except Exception:
            pass

    def save_attachments(self, attachments):
        """
        Сохранение вложений инфописьма
        """
        ids = []
        if attachments is None:
            return ids

        for attachment in attachments:
            attachment['info_message'] = self
            instance, created = InfoMessageAttachment.objects.update_or_create(pk=attachment.get('id'), defaults=attachment)
            ids.append(instance.pk)
        InfoMessageAttachment.objects.filter(info_message=self).exclude(pk__in=ids).delete()
        return ids

    def save_approvals(self, approvals, user):
        ids = []
        if approvals is None:
            return

        for approval in approvals:
            approval['need_approval'] = True
            approval['info_message'] = self
            approval['author'] = user
            approval.pop('id', None)
            instance, _ = Approval.objects.update_or_create(
                info_message=approval['info_message'],
                user=approval['user'],
                role=approval['role'],
                defaults=approval
            )
            ids.append(instance.id)
            instance.create_history_status(create_user=user)
        Approval.objects.filter(info_message=self).draft().exclude(pk__in=ids).delete()

    def save_tasks(self, tasks, user):
        ids = []
        if tasks is None:
            return ids

        if self.is_published():
            raise ValidationError(dict(tasks='Письмо опубликовано'), code='invalid')

        for task in tasks:
            enterprise_struct = task.pop('enterprise_struct_id', None)
            need_control = task.get('need_control', None)
            asuz_role_control = task.pop('asuz_role_control_id', None)

            instance, created = InfoMessageTask.objects.update_or_create(
                pk=task.get('id'), defaults=dict(**task, info_message=self, change_last_user=user)
            )
            instance.save_enterprise_struct(enterprise_struct)

            instance.save_asuz_role_control(asuz_role_control, need_control)
            ids.append(instance.pk)
            if created:
                instance.create_user = user
                instance.save()
            if created and self.is_published():
                # отправляем созданную задачу в АСУЗ
                transaction.on_commit(lambda: instance.send_to_asuz())

        InfoMessageTask.objects.filter(info_message=self).exclude(pk__in=ids).delete()
        return ids

    def copy_tasks(self, source, user):

        for item in source.info_tasks.all():
            new = InfoMessageTask(
                info_message=self,
                create_user=user,
                change_last_user=user,
                asuz_deviation_type=item.asuz_deviation_type,
                asuz_role=item.asuz_role,
                order_num=item.order_num,
                title=item.title,
                description=item.description,
                lead_time_in_minutes=item.lead_time_in_minutes,
                staging_dt=tz_now(),
                deadline_dt=item.copy_deadline_dt(),
                distribution_channel_codes=item.distribution_channel_codes,
                need_control=item.need_control,
                need_photo=item.need_photo,
                task_access=item.task_access,
            )
            new.save()
            new.save_enterprise_struct(
                list(item.enterprise_structures.all().values_list('id', flat=True))
            )
            new.save_asuz_role_control(
                list(item.asuz_role_control.all().values_list('id', flat=True))
            )

    def save_create_history(self, user):
        from history.models import HistoryInfoMessageStatus
        status_history = HistoryInfoMessageStatus(
            status=InfoMessageStatus.DRAFT,
            info_message=self,
            comment=f'Письмо создано пользователем {user.fio}',
            create_user=user
        )
        status_history.save()

    def save_edit_history(self, user):
        pass

    def save_recipients(self, recipients):
        ids = []
        if recipients is None:
            return ids

        for recipient in recipients:
            instance = InfoMessageRecipient.objects.filter(user=recipient['user'], info_message=self).first()
            if instance:
                for key, value in recipient.items():
                    setattr(instance, key, value)
                instance.save()
            else:
                instance, created = InfoMessageRecipient.objects.update_or_create(
                    user=recipient['user'], info_message=self, defaults=recipient
                )
            ids.append(instance.pk)
        InfoMessageRecipient.objects.filter(info_message=self).exclude(pk__in=ids).delete()
        return ids

    def save_enterprise_struct(self, enterprise_struct_ids):  # привязка текущей статьи к орг. структуре
        enterprise_struct_new = []
        if enterprise_struct_ids is None:
            return  # если пустое значение, то вернём пустой список
        if self.infomessageenterprisestruct_set.exists():
            self.infomessageenterprisestruct_set.all().delete()
        enterprise_struct_new.extend(
            [
                InfoMessageEnterpriseStruct(
                    enterprise_struct_id=enterprise_struct_id,
                    info_message_id=self.pk
                ) for enterprise_struct_id in set(enterprise_struct_ids)
            ]
        )
        InfoMessageEnterpriseStruct.objects.bulk_create(
            enterprise_struct_new, ignore_conflicts=True, batch_size=10000
        )

    def save_notification_enterprise_structures(self, enterprise_struct_ids):
        enterprise_struct_new = []
        if enterprise_struct_ids is None:
            return
        if self.infomessagenotificationenterprisestruct_set.exists():
            self.infomessagenotificationenterprisestruct_set.all().delete()
        enterprise_struct_new.extend(
            [
                InfoMessageNotificationEnterpriseStruct(
                    enterprise_struct_id=enterprise_struct_id,
                    info_message_id=self.pk
                ) for enterprise_struct_id in set(enterprise_struct_ids)
            ]
        )
        InfoMessageNotificationEnterpriseStruct.objects.bulk_create(
            enterprise_struct_new, ignore_conflicts=True, batch_size=10000
        )

    def save_postgroup(self, postgroup_ids):  # привязка текущей статьи к орг. структуре
        postgroup_ids_new = []
        if postgroup_ids is None:
            return postgroup_ids_new  # если пустое значение, то вернём пустой список
        for postgroup_id in postgroup_ids:
            instance, created = InfoMessagePostGroup.objects.update_or_create(postgroup_id=postgroup_id, info_message_id=self.pk)
            postgroup_ids_new.append(instance.postgroup_id)
        InfoMessagePostGroup.objects.filter(info_message_id=self.pk).exclude(postgroup_id__in=postgroup_ids_new).delete()
        return postgroup_ids_new

    def save_notification_post_groups(self, postgroup_ids):  # привязка текущей статьи к орг. структуре
        postgroup_ids_new = []
        if postgroup_ids is None:
            return postgroup_ids_new  # если пустое значение, то вернём пустой список
        for postgroup_id in postgroup_ids:
            instance, created = InfoMessageNotificationPostGroup.objects.update_or_create(postgroup_id=postgroup_id, info_message_id=self.pk)
            postgroup_ids_new.append(instance.postgroup_id)
        InfoMessageNotificationPostGroup.objects.filter(info_message_id=self.pk).exclude(postgroup_id__in=postgroup_ids_new).delete()
        return postgroup_ids_new

    @transaction.atomic(durable=True)
    def update_number(self):
        if not self.parent_id:
            # Генерация номера родительского письма
            assert self.status == InfoMessageStatus.PUBLISHED
            geography_name_count = self.geography.up_count() if self.geography else 0
            short_name = self.get_geography_short_name() or 'Нет сокращения'
            self.number = f'{short_name}-{geography_name_count}'

        else:
            # Создание дочернего письма
            parent_count = InfoMessage.objects.active().published().filter(
                parent_id=self.parent_id).count()
            self.number = f'{parent_count + 1}'
        InfoMessage.objects.bulk_update([self], ['number'])
        self.info_tasks.update_title()

    def set_number(self):
        """
        Заполнение номера инфо_письма
        Всегда заполняется при создании
        """
        if self.is_published():
            return
        else:
            self.number = 'draft'

    def get_number(self):
        """
        Получение номера инфописьма
        """
        if not self.parent_id:
            return self.number
        else:
            return f'{self.parent.number}/{self.number}'

    def is_published(self):
        """
        Статус: Опубликовано
        """
        return self.status == InfoMessageStatus.PUBLISHED

    def is_draft(self):
        """
        Статус: Черновик
        """
        return self.status == InfoMessageStatus.DRAFT

    def is_on_revision(self):
        """
        Статус: На актуализации
        """
        return self.status == InfoMessageStatus.ON_REVISION

    def is_chain_addition(self):
        """
        Тип цепочки "Дополнение"
        """
        return self.chain_type == InfoMessageChainType.ADDITION

    def has_all_access(self):
        return self.access == InfoMessageAccess.ALL

    def create_history_status(self, expert=None, create_user=None, comment=''):
        HistoryInfoMessageStatus.objects.create(
            info_message=self,
            status=self.status,
            status_type=True if expert else False,
            expert=expert,
            create_user=create_user,
            comment=comment,
        )

    def create_comment(self, user, is_admin_chat=True, is_system=True, status=False, comment=None):
        if not status:
            status = self.status
        comment = comment or {
            InfoMessageStatus.AGREED: 'Информационное письмо согласовано',
            InfoMessageStatus.PUBLISHED: 'Информационное письмо опубликовано',
            InfoMessageStatus.ON_APPROVAL: 'Информационное письмо передано на согласование',
            InfoMessageStatus.ON_REVISION: 'Информационное письмо отправлено на доработку',
            InfoMessageStatus.DRAFT: 'Информационное письмо отправлено в черновик',
        }.get(status, '')
        return InfoMessageComment.objects.create(
            info_message=self,
            comment=comment,
            is_admin_chat=is_admin_chat,
            is_system=is_system,
            user=user,
        )

    def check_publish_immediately(self, save=False):
        if self.is_publish_immediately:
            self.plan_public_date = None
        if save:
            self.save()

    def publish(self, approval_user, request_user=None):
        from distributions.tasks import distribution_task
        self.status = InfoMessageStatus.PUBLISHED
        self.plan_public_date = tz_now()
        self.save()
        self.update_number()

        self.create_history_status(create_user=request_user)
        self.create_comment(user=approval_user)
        # Выравнять дату задач
        self.info_tasks.align_dates()
        # Запустить процесс рассылки
        distribution_task.delay(self.id)
        # Запустить процесс создания задач в АСУЗ
        self.send_tasks_to_asuz()
        if self.creation_request:
            self.creation_request.set_status_done()

    def approve(self, approval_user, request_user):
        from info_messages.tasks import check_approve
        with transaction.atomic(durable=True):
            self.status = InfoMessageStatus.AGREED
            self.save()
        self.create_history_status(create_user=request_user)
        self.create_comment(user=approval_user)
        transaction.on_commit(lambda: check_approve.apply_async(args=[self.id], countdown=60))

    def ready_to_publish_immediately(self):
        return self.plan_public_date is None or self.plan_public_date <= tz_now()

    def clear_notification_data(self, save=False):
        """Очищаем данные нотификации."""
        self.infomessagenotificationpostgroup_set.all().delete()
        self.data_to_verify = None
        self.infomessagenotificationenterprisestruct_set.all().delete()
        self.notification_distribution_channel_codes = []
        if save:
            self.save()

    def save_emails_to_log(self, emails: list):
        """Сохраняем адреса, которые определили для рассылки."""
        from distributions.models import EmailMessagesLog
        log = EmailMessagesLog.objects.create(emails_list=emails, info_message=self)
        return log

    def get_emails_for_distribution(self):
        config = DistributionConfiguration.get_solo()
        with_child = self.notification_enterprise_structures.with_child_elements()
        markets = with_child.markets().is_view()

        if self.notification_distribution_channel_codes:
            markets = with_child.filter(distribution_channel_code__in=self.notification_distribution_channel_codes)

        org_structures = markets.parents().distinct('id')
        store_emails = markets.extract_store_emails()
        org_structures_ids = list(org_structures.values_list('id', flat=True))

        emails = set()
        recipients = list()
        if isinstance(self.copy_emails, list) and self.copy_emails:
            emails.update(self.copy_emails)
            recipients.extend(
                self.prepare_recipient_data(
                    users=self.get_users_by_emails(self.copy_emails),
                    role=InfoMessageRecipientRole.COPY
                )
            )

        if self.send_to_store and store_emails:
            emails.update(store_emails)

        post_ids = list(self.notification_post_groups.all().values_list('id', flat=True))
        distribution_channels = self.notification_distribution_channel_codes or []
        # если functions пустые, то подписчиков не будет!
        functions_ids = list(self.functions.all().values_list('id', flat=True))
        struct = UserEnterpriseStruct.objects.filter(
            enterprise_struct_id__in=org_structures_ids,
            user__leader__post__staff_group_id__in=post_ids
        ).has_im_subscribers()

        if self.access_type == AccessType.REGIONAL:
            struct = struct.exclude(
                enterprise_struct__in=config.exception_enterprise_structures.all()
            )

        users_targets = struct.targets()
        users_subscriptions = struct.subscriptions().filter(
            user__distribution_channel_codes__overlap=distribution_channels,
            user__user_functions__function_id__in=functions_ids
        )
        emails.update(users_targets.extract_emails())
        recipients.extend(
            self.prepare_recipient_data(
                users_ids=users_targets.values_list("user", flat=True),
                role=InfoMessageRecipientRole.TARGET
            )
        )

        emails.update(users_subscriptions.extract_emails())
        recipients.extend(
            self.prepare_recipient_data(
                users_ids=users_subscriptions.values_list("user", flat=True),
                role=InfoMessageRecipientRole.SUBSCRIPTION
            )
        )
        if self.copy_participant:
            participants = self.get_participants_emails()
            emails.update(participants)
            recipients.extend(
                self.prepare_recipient_data(
                    users=self.get_users_by_emails(participants),
                    role=InfoMessageRecipientRole.COPY
                )
            )

        emails = list(emails)
        self.save_recipients(recipients)
        self.recipient_count = len(recipients)
        self.save()

        if config.debug:
            emails = config.debug_emails

        return emails

    def get_users_by_emails(self, emails: list):
        """Не чувствительный к регистру поиск пользователей по email."""
        filter = r'(' + '|'.join(emails) + ')'
        users = User.objects.filter(
            Q(email__iregex=filter) | Q(leader__email__iregex=filter)
        )
        return users

    def prepare_recipient_data(self, role, users=None, users_ids=None):
        recipients = []
        if users_ids:
            users = User.objects.filter(id__in=users_ids)
        if users:
            recipients = [
                {
                    "info_message": self,
                    "user": user,
                    "role": role,
                    "send_dt": tz_now()
                } for user in users
            ]
        return recipients

    def get_senior_post_group(self):
        """
        У инфописьма, как правило, более одной группы.
        Вернуть старшую группу = группу с минимальным значение в поле
        parent_id или без parent_id если таковая привязана к инфописьму
        """
        post = self.post_groups.all().order_by(F('parent_id').asc(nulls_first=True)).first()
        return post

    def make_email_template(self):
        html_template_email = get_template('distributions/info_messages_email.html')
        rendered_html = html_template_email.render(
            {
                'info_message': self,
            }
        )
        self.html_template = rendered_html
        self.save()

    def save_pdf(self):
        html_template = get_template('distributions/info_messages_pdf.html')
        context = {
                'info_message': self,
            }
        filename = f'{self.get_email_subject()}.pdf'
        data = render_pdf_from_template(
            input_template=html_template,
            header_template=None,
            footer_template=None,
            context=context,
            cmd_options={'margin-top': 10, }
        )
        file_data = ContentFile(data, filename)
        self.pdf_file = file_data
        self.save()

    def make_distribution(self):
        self.save_pdf()
        self.make_email_template()
        if self.is_email:
            transaction.on_commit(lambda: self.send_emails())
            self.create_comment(
                user=self.author,
                comment=f'Письмо отправлено по почте на <{self.recipient_count}> получателей'
            )

    def get_email_subject(self):
        """
        Формирует тему сообщения.
        Пример: Информационное письмо № МРМ-Адр-122 - О поступлении товара с коротким ОСГ от РЦ
        """
        return f"Информационное письмо \u2116 { self.get_number() } - {self.about}"

    def send_emails(self):
        emails = self.get_emails_for_distribution()
        batch_size = DistributionConfiguration.get_solo().batch_size
        batches = (emails[i:i + batch_size] for i in range(0, len(emails), batch_size))
        subject = self.get_email_subject()
        for batch in batches:
            email_log = self.save_emails_to_log(batch)
            content_html, inline_files = utils.ContentTools(self.html_template).inline_files()
            engine = utils.EmailSend(
                to=[],
                bcc=batch,  # blind carbon copy
                subject=subject,
                content_text='',
                content_html=content_html,
                inlines=inline_files,
                service_messages=False
            )
            try:
                engine.run()
            except Exception as ex:
                logger.exception(ex)
            else:
                email_log.mark_as_sent(save=True)

    def get_function_names_str_list(self) -> str:
        names: str = ", ".join(self.functions.all().values_list('name', flat=True))
        return names

    def check_permission(self, user):
        if user.is_role_admin_or_super_admin():
            return
        if self.is_published() and self.has_all_access():
            return
        if self.initiator == user or self.author == user:
            return
        if self.approvals.filter(user=user).exists():
            return
        user_post_group = user.get_staff_group_id()
        enterprise_filter = Q(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        enterprise_filter = enterprise_filter | Q(
            userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
        )
        user_enterprise_structures = user.enterprise_structures.filter(
            enterprise_filter
        )

        branch_ids = user_enterprise_structures.branch_id()
        has_post = self.post_groups.filter(id__exact=user_post_group).exists()
        has_enterprise_structures = self.enterprise_structures.filter(
            Q(id__in=branch_ids)
        ).exists()
        if self.is_published() and has_post and has_enterprise_structures:
            return
        raise ValidationError('Отсутствуют права доступа к информационному письму')

    def check_secret(self, is_local_environment):
        if self.is_secret and not is_local_environment:
            raise PermissionDenied('Для доступа к ИП подключитесь в кор.сеть')

    def send_tasks_to_asuz(self):
        from info_messages.tasks import create_tasks_to_asus
        create_tasks_to_asus.delay(info_message_id=self.id)

    def get_participants_emails(self) -> list:
        """
        Возвращает адреса электронной почты участников:
         - автора ИП,
         - последнего редактора ИП,
         - Инициатора,
         - Согласующего,
         - Финального согласующего
         """
        participants = set()
        if self.author:
            participants.add(self.author.get_email())
        if self.change_last_user:
            participants.add(self.change_last_user.get_email())
        if self.initiator:
            participants.add(self.initiator.get_email())
        for approval in self.approvals.all():
            if approval.user:
                participants.add(approval.user.get_email())
        return [email for email in participants if email]

    def get_geography_key(self):
        if self.geography:
            return self.geography.key

    def get_geography_name(self):
        if self.geography:
            return self.geography.name

    def get_geography_short_name(self):
        if self.geography:
            return self.geography.short_name

    def get_public_date(self):
        return self.plan_public_date or self.change_dt

    def im_link(self):
        host = settings.FRONT_HOST
        return f'{host}/letter/{self.id}'

    def get_email_template(self, event, user, request_user=None):
        templates_map = {
            InfoMessageStatus.AGREED: 'approvals/im_agreed_notification.html',
            InfoMessageStatus.ON_REVISION: 'approvals/im_on_revision_notification.html',
            InfoMessageStatus.DRAFT: 'approvals/im_on_draft_notification.html',
            'to_draft': 'approvals/im_on_draft_notification_for_approvers.html',
        }
        html_template_email = get_template(templates_map.get(event))
        rendered_html = html_template_email.render(
            {
                'info_message': self,
                'user': user,
                'request_user': request_user,
                'subject': self.get_event_subject(event),
                'host': settings.FRONT_HOST
            }
        )
        return rendered_html

    def get_email_to_event(self, event, users=()) -> list[str]:
        """Извлекает адреса эл.почты"""
        conf = DistributionConfiguration.get_solo()
        event_dict = {
            'on_draft': list(users),
            InfoMessageStatus.AGREED: [self.initiator.get_email()]
        }

        emails = event_dict.get(event, [self.author.get_email()])
        if conf.debug:
            emails = conf.debug_emails or []

        return emails

    def get_event_subject(self, event):
        event_mapper = {
            'to_draft': 'Отмена согласования'
        }
        event_mapper.update(dict(InfoMessageStatus.CHOICES))
        event_msg = event_mapper.get(event, 'Не определен')
        default = f'Инфоцентр - уведомление о событии "{event_msg}"'
        subjects_map = {
            InfoMessageStatus.AGREED: default,
            InfoMessageStatus.ON_REVISION: default,
        }
        return subjects_map.get(event, default)

    def email_event_notification(self, event, user=None, request_user=None):
        from info_messages import tasks
        tasks.send_event_notification.delay(
            self.id,
            event,
            user_id=user.id if user else None,
            request_user_id=request_user.id if request_user else None
        )

    def send_event_notification(self, event, user=None, request_user=None):

        template = self.get_email_template(event, user, request_user)
        emails = self.get_email_to_event(event, users=(user, ))
        if any(emails):
            msg = EmailSend(
                to=emails,
                subject=self.get_event_subject(event),
                content_html=template,
            )
            msg.run()

    def approval_validation(self):
        expired_tasks = self.info_tasks.expired()
        if expired_tasks.exists():
            raise ValidationError('Дата начала задач ИП меньше текущей даты времени')

    def check_status(self, accept_statuses: list, is_publication=False):
        if self.status not in accept_statuses:
            if is_publication:
                raise ValidationError(
                    {'status': ['Публикация информационного письма не доступна']},
                    code='invalid'
                )
            else:
                raise ValidationError(
                    {'status': [f'Статус информационного письма = {self.get_status_display()}']},
                    code='invalid'
                )

    def on_approval(self, request_user):
        """Передать на согласование"""
        self.approval_validation()
        self.check_status(
            [
                InfoMessageStatus.DRAFT,
                InfoMessageStatus.ON_REVISION,
                InfoMessageStatus.REJECTED
            ]
        )
        approvals = Approval.objects.for_approval(self).except_fin_approval()
        approvals_ids = list(approvals.values_list('id', flat=True))
        approvals.set_status(ApprovalStatus.ON_APPROVAL)
        approvals = Approval.objects.filter(id__in=approvals_ids)
        approvals.create_im_history_status(create_user=request_user)

        self.status = InfoMessageStatus.ON_APPROVAL
        self.save()
        self.create_history_status(create_user=request_user)
        self.create_comment(request_user)

        approvals.make_notifications(
            type=NotificationType.NEW_TASKS,
            category=NotificationCategory.INFO,
            chapter=NotificationChapter.AWAIT_APPROVAL
        )
        approvals.make_email_notifications()

    def copy_approvals(self, copy, user):
        approvals = Approval.objects.filter(info_message=self)
        approvals_for_create = []
        for approval in approvals:
            approvals_for_create.append(
                Approval(
                    info_message=copy,
                    status=ApprovalStatus.DRAFT,
                    role=approval.role,
                    comment=approval.comment,
                    need_approval=approval.need_approval,
                    user_id=approval.user_id,
                    status_dt=tz_now(),
                    author=user,
                )
            )
        if approvals_for_create:
            Approval.objects.bulk_create(approvals_for_create)

    def copy_attachments(self, copy):
        objects = InfoMessageAttachment.objects.filter(info_message=self)
        for_create = []
        for item in objects:
            item.pk = None
            item.info_message = copy
            for_create.append(item)
        if for_create:
            InfoMessageAttachment.objects.bulk_create(for_create)

    @transaction.atomic(durable=True)
    def make_copy(self, is_copy_attachments, request_user):
        copy = InfoMessage(
            initiator_id=self.initiator_id,
            author=request_user,
            change_last_user=request_user,
            title_img=self.title_img,
            to=self.to,
            geography_id=self.geography_id,
            recipient=self.recipient,
            about=self.about,
            control=self.control,
            content_html=self.content_html,
            access_type=self.access_type,
            plan_public_date=tz_now(),
            need_send_my_work=self.need_send_my_work,
            is_email=self.is_email,
            is_secret=self.is_secret,
            status=InfoMessageStatus.DRAFT,
            is_delete=False,
            recipient_count=0,
            is_stock=self.is_stock,
            is_pos=self.is_pos,
            stock_valid_from_date=self.stock_valid_from_date,
            stock_valid_to_date=self.stock_valid_to_date,
            pos_valid_from_date=self.pos_valid_from_date,
            pos_valid_to_date=self.pos_valid_to_date,
            init_function_id=self.init_function_id,
            distribution_channel_codes=self.distribution_channel_codes,
            notification_access=self.notification_access,
            notification_distribution_channel_codes=self.notification_distribution_channel_codes,
            copy_emails=self.copy_emails,
            copy_participant=self.copy_participant

        )
        copy.save()
        self.copy_approvals(copy, request_user)  # Копирование согласующих
        copy.copy_tasks(source=self, user=request_user)  # Копирование задач
        copy.save_enterprise_struct(
            list(self.enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_postgroup(
            list(self.post_groups.all().values_list('id', flat=True))
        )
        copy.save_notification_enterprise_structures(
            list(self.notification_enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_notification_post_groups(
            list(self.notification_post_groups.all().values_list('id', flat=True))
        )
        copy.posts.add(*self.posts.all())  # Копирование должностей
        copy.articles.add(*self.articles.all())  # Копирование статей
        copy.functions.add(*self.functions.all())  # Копирование функций
        # Копирование вложений
        if is_copy_attachments:
            self.copy_attachments(copy)
        return copy

    def check_tasks_dates(self, **kwargs):
        is_publish_immediately = kwargs.get('is_publish_immediately', None)
        if is_publish_immediately is None:
            is_publish_immediately = self.is_publish_immediately

        plan_public_date = kwargs.get('plan_public_date', None)
        if plan_public_date is None:
            plan_public_date = self.plan_public_date

        check_date = tz_now().date()
        if not is_publish_immediately:
            check_date = plan_public_date.date()

        expired_tasks = self.info_tasks.filter(
            models.Q(staging_dt__date__lt=check_date) |
            models.Q(deadline_dt__date__lt=check_date)
        )
        if not expired_tasks:
            return

        raise ValidationError(
            "Дата постановки или дедлайн связанных задач ИП меньше даты"
            " публикации. Внесите изменения и выполните повторное согласование"
        )


class InfoMessageTaskQuerySet(models.QuerySet):

    def update_title(self):
        for_update = []
        for task in self:
            task.update_title()
            for_update.append(task)
        InfoMessageTask.objects.bulk_update(for_update, fields=['title'])

    def annotate_days_to_deadline(self):
        return self.annotate(
            days_to_deadline=Cast(
                ExtractDay(TruncDate(F('deadline_dt')) - TruncDate(tz_now())),
                output_field=IntegerField()
            )
        )

    def not_rejected(self):
        return self.filter(is_rejected=False)

    def created_asuz(self, flag=True):
        return self.filter(is_create_asuz=flag)

    def reject(self):
        qs = self.not_rejected()
        for task in qs:
            task.reject_from_asuz()

    def send_to_asuz(self):
        for task in self:
            task.send_to_asuz()

    def expired(self):
        return self.filter(staging_dt__date__lt=tz_now().date())

    def align_dates(self):
        outdated_tasks = self.filter(staging_dt__lt=tz_now())
        for_update = []
        for task in outdated_tasks:
            task.staging_dt = datetime.datetime.combine(
                tz_now().date(), task.staging_dt.time()
            ).replace(tzinfo=timezone.utc)
            for_update.append(task)
        InfoMessageTask.objects.bulk_update(for_update, ['staging_dt'])

    def expired_days_ago(self, days_ago=1):
        """Return tasks that expired n days ago."""
        deadline_dt = timezone.now() - timezone.timedelta(days=days_ago)
        qs = self.not_rejected().filter(
            deadline_dt__date=deadline_dt.date(),
            is_create_asuz=True
        )
        return qs


class InfoMessageTask(DateModelMixin, models.Model):
    """
    Модель: Задача инфописьма
    """
    guid = models.UUIDField(editable=False, db_index=True, unique=True, default=uuid.uuid4)
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', related_name='info_tasks', on_delete=models.CASCADE)
    asuz_deviation_type = models.ForeignKey(AsuzDeviationTypes, verbose_name='Тип девиации АСУЗ', null=True, on_delete=models.SET_NULL)
    asuz_role = models.ForeignKey(AsuzRole, verbose_name='Роль АСУЗ', null=True, on_delete=models.SET_NULL)
    order_num = models.IntegerField('Порядок', blank=True, null=True, default=None)
    title = models.CharField('Заголовок', max_length=250, blank=True, default='')
    description = models.TextField('Описание', help_text='Описание задачи HTML', default='')

    lead_time_in_minutes = models.IntegerField('Время на задачу, мин')
    staging_dt = models.DateTimeField('Дата постановки')
    deadline_dt = models.DateTimeField('Дедлайн')
    distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта', base_field=models.CharField(max_length=10), blank=True, null=True)
    need_control = models.BooleanField('На контроль')
    need_photo = models.BooleanField('Фото об исполнении')
    task_access = models.CharField(max_length=15, choices=SelectionType.CHOICES)
    create_user = models.ForeignKey(User, verbose_name='Автор', on_delete=models.PROTECT, blank=True, null=True)
    change_last_user = models.ForeignKey(
        User, verbose_name='Автор изменения', related_name='change_tasks',
        on_delete=models.PROTECT, blank=True, null=True
    )
    is_rejected = models.BooleanField('Отклонен', default=False)
    is_create_asuz = models.BooleanField('Создан в asuz', default=False)
    attach_pdf_info_message = models.BooleanField('Прикрепить ИП в формате PDF', default=True)
    status_create_to_asuz = models.TextField('Статус ответа', blank=True, default='')
    create_to_asuz_dt = models.DateTimeField('Дата время создания задачи в asuz', blank=True, default=None, null=True)
    rejected_dt = models.DateTimeField('Дата время отклонения задачи', blank=True, default=None, null=True)
    sub_tasks_update_dt = models.DateTimeField('Дата загрузки подзадач', blank=True, default=None, null=True)
    sub_tasks_update_status = models.CharField('Статус загрузки подзадач', max_length=15, choices=UpdateStatus.CHOICES, blank=True, default=None, null=True)
    sub_tasks_update_error = models.TextField('Ошибка загрузки подзадач', blank=True, default=None, null=True)
    enterprise_structures = models.ManyToManyField(
        EnterpriseStructure,
        related_name='tasks',
        through='InfoMessageTaskEnterpriseStruct',
        through_fields=('task', 'enterprise_struct'),
    )
    asuz_role_control = models.ManyToManyField(
        AsuzRole,
        related_name='tasks',
        through='InfoMessageTaskRoleControl',
        through_fields=('task', 'asuz_role'),
    )
    sub_tasks_list_file = models.FileField('Список подзадач', blank=True, null=True, default=None, upload_to=file_path, max_length=200)

    objects = InfoMessageTaskQuerySet.as_manager()

    class Meta:
        verbose_name = 'Задача'
        verbose_name_plural = 'Задачи инфо. писем'
        ordering = ('order_num', )

    def __str__(self):
        return f'Задача: {self.pk}'

    @transaction.atomic
    def save(self, *args, **kwargs):
        if self.is_rejected:
            # Если ранее объекта не было или не было с таким состоянием
            old = InfoMessageTask.objects.filter(pk=self.pk, is_rejected=True).first() if self.pk else None
            if not old:
                self.rejected_dt = tz_now()
        if self.is_create_asuz:
            # Если ранее объекта не было или не было с таким состоянием
            old = InfoMessageTask.objects.filter(pk=self.pk, is_create_asuz=True).first() if self.pk else None
            if not old:
                self.create_to_asuz_dt = tz_now()
        if self.order_num is None:
            self.order_num = self.generate_order_num()
        self.check_need_control()
        super().save(*args, **kwargs)
        self.update_title()

    def check_need_control(self):
        if self.id and not self.need_control and self.asuz_role_control.exists():
            self.infomessagetaskrolecontrol_set.all().delete()

    def days_to_deadline(self) -> int:
        """Дедлайн, через сколько дней"""
        today = self.deadline_dt - tz_now()
        return today.days

    def save_enterprise_struct(self, enterprise_struct_ids):
        enterprise_struct_new = []
        if enterprise_struct_ids is None:
            return

        if self.infomessagetaskenterprisestruct_set.exists():
            self.infomessagetaskenterprisestruct_set.all().delete()
        enterprise_struct_new.extend(
            [
                InfoMessageTaskEnterpriseStruct(
                    enterprise_struct_id=enterprise_struct_id,
                    task_id=self.pk
                ) for enterprise_struct_id in set(enterprise_struct_ids)
            ]
        )
        InfoMessageTaskEnterpriseStruct.objects.bulk_create(
            enterprise_struct_new, ignore_conflicts=True, batch_size=10000
        )

    def save_asuz_role_control(self, asuz_role_control_ids, need_control=None):
        asuz_role_control_ids_new = []
        if asuz_role_control_ids is None:
            return

        if need_control is False:
            # Если контроль не нужен, удаляем роли
            asuz_role_control_ids = []

        for asuz_role_control_id in asuz_role_control_ids:
            instance, created = InfoMessageTaskRoleControl.objects.update_or_create(
                asuz_role_id=asuz_role_control_id, task_id=self.pk)
            asuz_role_control_ids_new.append(instance.asuz_role_id)
        InfoMessageTaskRoleControl.objects.filter(
            task_id=self.pk).exclude(asuz_role_id__in=asuz_role_control_ids_new).delete()
        return asuz_role_control_ids_new

    def check_if_delete(self):
        if self.is_create_asuz and not self.is_rejected:
            raise ValidationError(
                "Удаление задач отправленных в асуз запрещено."
                " Отмените задачу для отзыва ее выполнения в асуз."
            )
        if not self.info_message.info_tasks.exclude(id=self.id).exists():
            raise ValidationError(
                "Информационное письмо должно содержать хотя бы одну задачу."
            )

    def check_if_edit(self):
        if self.is_create_asuz and not self.is_rejected:
            raise ValidationError(
                'Редактирование задач отправленных в асуз запрещено.'
                ' Отклоните задачу и создайте новую'
            )

    @property
    def get_deviation_type_title(self):
        mapper = {
            "300": "К исполнению",
            "299": "К исполнению",
            "296": "К ознакомлению",

        }
        return mapper.get(self.asuz_deviation_type.code, "К ознакомлению")

    def update_title(self):
        self.title = self.generate_title()
        InfoMessageTask.objects.filter(id=self.id).update(title=self.title)

    def generate_title(self):
        task_type = self.asuz_deviation_type.value
        public_dt = self.info_message.plan_public_date
        im_about = self.info_message.about
        public_dt_str = ''
        if isinstance(public_dt, datetime.datetime):
            public_dt_str = public_dt.strftime('%d.%m.%Y')
        title = f'{task_type}. Задача {self.order_num} к ИП \u2116{self.info_message.get_number()} от {public_dt_str} - {im_about}'
        return title

    def generate_order_num(self):
        count = 0
        if self.info_message_id:
            qs = self.info_message.info_tasks.aggregate(
                max_order_num=models.Max('order_num')
            )
            count = qs.get('max_order_num') or 0
        return count + 1

    def send_to_asuz(self):
        from info_messages.tasks import create_task_to_asuz
        create_task_to_asuz.delay(task_id=self.id)

    def mark_as_sent_to_asuz(self):
        self.create_to_asuz_dt = tz_now()
        self.is_create_asuz = True
        self.save()

    def mark_as_rejected(self):
        self.rejected_dt = tz_now()
        self.is_rejected = True
        self.save()

    def get_email_to(self):
        """Извлекает адреса эл.почты"""

        emails = []
        author = self.info_message.author.get_email()
        config = AsuzConfiguration.get_solo()
        if config.is_active:
            emails.append(author)
            emails.extend(config.status_report_emails)
        return emails

    def get_email_template(self):
        html_template_email = get_template('tasks/error_report_email.html')
        rendered_html = html_template_email.render(
            {
                'task': self,
                'url_admin': f'{settings.FRONT_HOST}/api/admin/'
            }
        )
        return rendered_html

    def make_email_report(self):
        """Отправка уведомления на email."""
        template = self.get_email_template()
        subject = 'При попытке создания задачи в АСУЗ возникла ошибка'
        msg = EmailSend(
            to=self.get_email_to(),
            subject=subject,
            content_html=template,
        )
        config = AsuzConfiguration.get_solo()
        if config.is_active:
            msg.run()

    def load_sub_tasks(self):
        from info_messages.asuz_integrations import ASUZGetTasks
        try:
            ASUZGetTasks(task=self).run()
            self.update_status_success()
        except Exception as ex:
            self.update_status_error(str(ex))
            logger.exception(ex)

    def make_sub_task_list(self):
        from info_messages.excel import ExportInfoMessageSubTasks
        filename = f'Список задач исполнителей {self.id} от {tz_now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        sub_tasks = self.sub_tasks.all()
        file_bytes = ExportInfoMessageSubTasks().export_to_excel(sub_tasks)
        file_data = ContentFile(file_bytes, filename)
        self.sub_tasks_list_file = file_data
        self.save()

    def reject_from_asuz(self):
        from info_messages.asuz_integrations import ASUZRevokeTasks
        if self.is_create_asuz:
            try:
                ASUZRevokeTasks(task=self).run()
            except Exception as ex:
                logger.exception(ex)

    def get_sap_codes(self):
        sap_codes = list(
            self.enterprise_structures.by_codes(
                self.distribution_channel_codes
            ).with_child_elements().markets().is_view().markets().values_list(
                'sap_code', flat=True
            ))
        return sap_codes

    def check_secret(self, is_local_environment):
        if self.info_message.is_secret and not is_local_environment:
            raise PermissionDenied('Для доступа к задаче подключитесь в кор.сеть')

    def check_sub_tasks_update_status(self):
        status = True
        if not self.sub_tasks_update_dt:
            return status
        delta = tz_now() - self.sub_tasks_update_dt
        # Проверка, чтобы не плодили задачи
        if self.sub_tasks_update_status == UpdateStatus.IN_PROGRESS and delta.seconds < 60*30:
            status = False
        return status

    def update_status_in_progress(self):
        self.sub_tasks_update_status = UpdateStatus.IN_PROGRESS
        self.save()

    def update_status_success(self):
        self.sub_tasks_update_status = UpdateStatus.SUCCESS
        self.sub_tasks_update_dt = tz_now()
        self.sub_tasks_update_error = ''
        self.save()

    def update_status_error(self, description):
        self.sub_tasks_update_status = UpdateStatus.ERROR
        self.sub_tasks_update_error = description
        self.save()

    def send_sub_tasks_to_email(self, email, error=None):
        """Отправка списка подзадач на email."""
        html_template_email = get_template('tasks/sub_tasks_to_email.html')
        rendered_html = html_template_email.render(
            {
                'task': self,
                'error': error
            }
        )
        subject = 'Выгрузка списка задач исполнителей в АСУЗ'
        msg = EmailSend(
            to=[email],
            subject=subject,
            content_html=rendered_html,
        )
        msg.run()

    def expiration_report_to_email(self, email, error=None):
        """Отправка списка подзадач на email по истечению крайнего срока исполнения."""
        html_template_email = get_template('tasks/expiration_task_email.html')
        rendered_html = html_template_email.render(
            {
                'task': self,
                'error': error
            }
        )
        subject = 'Отчет по истечению крайнего срока исполнения задачи'
        msg = EmailSend(
            to=[email],
            subject=subject,
            content_html=rendered_html,
        )
        msg.run()

    def copy_deadline_dt(self):
        delta = self.deadline_dt - self.staging_dt
        return tz_now() + delta

    def get_role_control_values(self, sep=','):
        role_values = list(self.asuz_role_control.values_list('value', flat=True))
        if role_values:
            return f'{sep} '.join([role for role in role_values if role])


class InfoMessageTaskRoleControl(models.Model):
    """
    Модель: Привязка задачи к ролям АСУЗ
    """
    task = models.ForeignKey(InfoMessageTask, verbose_name='Задача', on_delete=models.CASCADE)
    asuz_role = models.ForeignKey(AsuzRole, verbose_name='Роль АСУЗ', null=True, on_delete=models.SET_NULL)

    class Meta:
        unique_together = ('task', 'asuz_role')
        verbose_name = 'Привязка задач к ролям АСУЗ'
        verbose_name_plural = 'Привязка задач к ролям АСУЗ'


class InfoMessageTaskEnterpriseStruct(models.Model):
    """
    Модель: Привязка задачи к оргструктуре
    """
    task = models.ForeignKey(InfoMessageTask, verbose_name='Задача', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('task', 'enterprise_struct')
        verbose_name = 'Привязка задачи к оргструктуре'
        verbose_name_plural = 'Привязка задач к оргструктуре'


class InfoMessageSubTask(DateModelMixin, models.Model):
    task = models.ForeignKey(
        InfoMessageTask, verbose_name='Исходная задача', on_delete=models.CASCADE, related_name='sub_tasks'
    )
    task_number_asuz = models.IntegerField('Номер задачи в асуз')
    store_sap_code = models.CharField('SAP-код магазина', max_length=30)
    performer_user = models.ForeignKey(
        User, verbose_name='Автор', on_delete=models.PROTECT, blank=True, null=True, default=None
    )
    performer_user_login = models.CharField('Логин исполнителя', max_length=150)
    performer_role_display = models.CharField('Роль исполнителя', max_length=200)
    status = models.ForeignKey(
        AsuzStatus, verbose_name='Код статуса задачи ', max_length=50, null=True,
        blank=True, on_delete=models.SET_NULL
    )
    comment = models.CharField('Комментарий', max_length=2000)
    photo_url = ArrayField(verbose_name='Фото URL', base_field=models.URLField(), blank=True, null=True)

    class Meta:
        verbose_name = 'Задача исполнителей из АСУЗ'
        verbose_name_plural = 'Задачи исполнителей из АСУЗ'
        ordering = ('-create_dt', '-change_dt')

    def __str__(self):
        return f'Подзадача: {self.pk}'

    def save(self, *args, **kwargs):
        self.bind_performer_user()
        super().save(*args, **kwargs)

    def bind_performer_user(self, save=False):
        if not self.performer_user_id:
            performer_user = Leader.objects.filter(
                user_login=self.performer_user_login
            ).first()
            if performer_user and hasattr(performer_user, 'user'):
                self.performer_user = performer_user.user
                if save:
                    self.save()

    def get_shop_mame(self):
        store = Store.objects.filter(store_code=self.store_sap_code).first()
        if store:
            return store.store_name


class InfoMessageView(CreateModelMixin, models.Model):
    """
    Модель: просмотр инфо письма
    """
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', related_name='views', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='info_message_views', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Просмотр инфо письма'
        verbose_name_plural = 'Просмотры инфо писем'
        unique_together = (('user', 'info_message'),)


class InfoMessageComment(DateModelMixin, models.Model):
    comment = models.TextField('Комментарий')
    is_admin_chat = models.BooleanField('Чат администратора', default=False)
    is_system = models.BooleanField('Системный комментарий', default=False)

    parent = models.ForeignKey(
        'self', verbose_name='Родительский комментарий', related_name='comments',
        on_delete=models.CASCADE, blank=True, null=True
    )
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='info_message_comments', on_delete=models.PROTECT)
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', related_name='comments', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Комментарий инфо письма'
        verbose_name_plural = 'Комментарии инфо писем'
        ordering = ('-id', )

    def __str__(self):
        return f'Комментарий: {self.comment[:15]}...'

    def get_is_edit(self):
        return self.change_dt.ctime() != self.create_dt.ctime()

    def send_comment_email_notification(self, user):
        author_email = self.info_message.author.get_email()
        message = (
            f'Новый комментарий от {user.get_fio()} '
            f'в инфо письме <a href="{self.info_message.im_link()}">'
            f'{self.info_message.about}</a>'
        )
        task_comment_email_notification.delay(
            emails=[author_email],
            message=message,
            comment=self.comment
        )


class InfoMessageAttachmentQuerySet(models.QuerySet):
    def media(self):
        return self.filter(type=InfoMessageAttachmentType.MEDIA)

    def attachments(self, with_service=False):
        if with_service:
            return self.filter(
                Q(type=InfoMessageAttachmentType.ATTACHMENT) |
                Q(type=InfoMessageAttachmentType.SERVICE)
            )
        return self.filter(type=InfoMessageAttachmentType.ATTACHMENT)

    def service(self):
        return self.filter(type=InfoMessageAttachmentType.SERVICE)

    def without_service(self):
        return self.exclude(type=InfoMessageAttachmentType.SERVICE)

    def available(self, user):
        if not user.is_anonymous and user.is_role_admin_or_super_admin():
            return self
        return self.without_service()


class InfoMessageAttachment(models.Model):
    """
    Модель: Вложение инфо письма
    """
    order_num = models.IntegerField('Порядковый номер')
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', related_name='attachments', on_delete=models.CASCADE)
    url = models.CharField('Ссылка на файл', max_length=1000)
    name = models.CharField('Название', max_length=200)
    format = models.CharField('Формат файла', max_length=15)
    size = models.PositiveIntegerField('Размер файла в байтах')
    about = models.TextField('Описание', blank=True, null=True)
    type = models.CharField('Тип вложения', choices=InfoMessageAttachmentType.CHOICES, max_length=15)

    objects = InfoMessageAttachmentQuerySet.as_manager()

    class Meta:
        verbose_name = 'Вложение инфо письма'
        verbose_name_plural = 'Вложения инфо писем'
        ordering = ['type', 'order_num']

    def save(self, *args, **kwargs):
        """Форматирование имени файла, если передан формат"""
        self.name, *_fmt = self.name.split('.')
        super().save(*args, **kwargs)

    def get_filename(self):
        return f'{self.name}.{self.format}'

    def get_filename_for_asyz(self):
        return f'{self.get_type_display()} {self.order_num}-{self.name}.{self.format}'

    def get_file_data(self):

        # получим текущий файл
        loader = FileLoader(self.url)
        # буферизируем данные в памяти
        data = loader.get_data()
        return data


class InfoMessageLikeQueryset(models.QuerySet):

    def only_likes(self):
        return self.filter(type=LikeType.LIKE)

    def only_dislikes(self):
        return self.filter(type=LikeType.DISLIKE)


class InfoMessageLike(CreateModelMixin, models.Model):
    type = models.CharField(verbose_name='Тип лайка', max_length=30, choices=LikeType.CHOICES)
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', related_name='likes', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='info_message_likes', on_delete=models.CASCADE)
    objects = InfoMessageLikeQueryset.as_manager()

    class Meta:
        verbose_name = 'Лайк инфо письма'
        verbose_name_plural = 'Лайки инфо писем'
        unique_together = (('user', 'info_message'),)

    def __str__(self):
        return f'{self.get_type_display()} от пользователя:{self.user_id} письма:{self.info_message_id}'

    def is_like(self):
        return self.type == LikeType.LIKE

    def is_dislike(self):
        return self.type == LikeType.DISLIKE


class InfoMessageRecipientQuerySet(models.QuerySet):

    def annotate_search_fields(self):
        qs = self.annotate(
            _fio=Coalesce('user__leader__fio', 'user__fio'),
            _email=Coalesce('user__leader__email', 'user__email', output_field=models.CharField()),
        )
        return qs


class InfoMessageRecipient(models.Model):
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='info_message_recipients', on_delete=models.CASCADE)

    send_dt = models.DateTimeField('Дата и время отправки письма', blank=True, null=True)
    role = models.CharField('Роль', max_length=15, choices=InfoMessageRecipientRole.CHOICES)

    objects = InfoMessageRecipientQuerySet.as_manager()

    class Meta:
        unique_together = ('info_message', 'user')
        verbose_name = 'Получатель'
        verbose_name_plural = 'Получатели'


class InfoMessageCap(models.Model):
    file = models.ForeignKey(S3File, verbose_name='Файл', related_name='caps', on_delete=models.PROTECT)
    auto_application = models.BooleanField('Автоприменение', default=False)

    class Meta:
        verbose_name = 'Шапка письма'
        verbose_name_plural = 'Шапки писем'


# region Enterprise tree

class InfoMessageEnterpriseStruct(models.Model):
    """
    Модель: Привязка Информ. письма к оргструктуре
    """
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('info_message', 'enterprise_struct')
        verbose_name = 'Привязка Информ. письма к оргструктуре'
        verbose_name_plural = 'Привязка Информ. письма к оргструктуре'


class InfoMessageNotificationEnterpriseStruct(models.Model):
    """
    Модель: Привязка ИП к оргструктуре (Рассылка)
    """
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('info_message', 'enterprise_struct')
        verbose_name = 'Привязка Информ. письма к оргструктуре (Рассылка)'
        verbose_name_plural = 'Привязка Информ. письма к оргструктуре (Рассылка)'
# endregion


# region Post group

class InfoMessagePostGroup(models.Model):
    """
    Модель: Привязка Информ. письма к группам должностей
    """
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', blank=True, on_delete=models.CASCADE)
    postgroup = models.ForeignKey(PostGroup, verbose_name='Группа должности', blank=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('info_message', 'postgroup')
        verbose_name = 'Привязка Информ. письма к группам должностей'
        verbose_name_plural = 'Привязка Информ. письма к группам должностей'


class InfoMessageNotificationPostGroup(models.Model):
    """
    Модель: Привязка ИП к группам должностей (Рассылка)
    """
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', blank=True, on_delete=models.CASCADE)
    postgroup = models.ForeignKey(PostGroup, verbose_name='Группа должности', blank=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('info_message', 'postgroup')
        verbose_name = 'Привязка Информ. письма к группам должностей (Рассылка)'
        verbose_name_plural = 'Привязка Информ. письма к группам должностей (Рассылка)'
        ordering = ('postgroup_id', )


class InfoMessageLocking(CreateModelMixin):
    info_message = models.ForeignKey(InfoMessage, verbose_name='Письмо', blank=True, on_delete=models.CASCADE, related_name='lockers')
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='info_message_lockers', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Блокировка ИП'
        verbose_name_plural = 'Блокировки ИП'


class RequestInfoMessageQuerySet(models.QuerySet):
    """QuerySet: для модели запросов на создание ИП."""


class RequestInfoMessage(CreateModelMixin):
    initiator = models.ForeignKey(
        'users.User', verbose_name='Инициатор', related_name='my_im_requests',
        on_delete=models.CASCADE, **NULLIFIED)
    change_last_user = models.ForeignKey(
        'users.User', verbose_name='Автор изменения', related_name='change_im_requests',
        on_delete=models.CASCADE, **NULLIFIED)
    responsible = models.ForeignKey(
        'users.User', verbose_name='Ответственный от Инфоцентр', related_name='responsible_im_requests',
        on_delete=models.CASCADE, **NULLIFIED)
    status = models.CharField(
        'Статус', max_length=30, choices=RequestInfoMessageStatus.CHOICES, default=RequestInfoMessageStatus.NEW)
    about = models.CharField('Тема', max_length=150)
    content_html = models.TextField('Информация')
    plan_public_date = models.DateTimeField('Плановая дата публикации', **NULLIFIED)
    recipient = models.CharField('Получатель', max_length=30)
    geography = models.CharField('География', max_length=150)
    init_function = models.ForeignKey(
        'dictionaries.Function', verbose_name='Функция инициатор', related_name='init_function_request_info_messages',
        null=True, default=None, on_delete=models.SET_NULL)
    admin_comment = models.CharField(
        'Комментарий администратора', max_length=2000, help_text='Комментарий админа при отклонения запроса', **NULLIFIED)
    user_comment = models.CharField('Комментарий пользователя', max_length=2000, **NULLIFIED)

    objects = RequestInfoMessageQuerySet.as_manager()

    class Meta:
        verbose_name = 'Запрос ИП'
        verbose_name_plural = 'Запросы ИП'
        ordering = ('-create_dt', )

    @property
    def info_message_id(self):
        if hasattr(self, 'info_message'):
            return self.info_message.id
        return None

    def save_attachments(self, attachments):
        """
        Сохранение вложений для Запроса инфо-письма
        """
        ids = []
        if attachments is None:
            return ids

        for attachment in attachments:
            attachment['request_info_message'] = self
            instance, created = RequestInfoMessageAttachment.objects.update_or_create(pk=attachment.get('id'),
                                                                                      defaults=attachment)
            ids.append(instance.pk)
        RequestInfoMessageAttachment.objects.filter(request_info_message=self).exclude(pk__in=ids).delete()
        return ids

    def is_new(self):
        return self.status == RequestInfoMessageStatus.NEW

    def is_available_to_delete(self, user):
        is_initiator = (self.initiator == user)
        can_delete = False
        if user.is_role_admin_or_super_admin() and self.is_new():
            can_delete = True
        if user.is_role_staff() and self.is_new() and is_initiator:
            can_delete = True
        return can_delete

    def set_status_accepted(self):
        self.status = RequestInfoMessageStatus.ACCEPTED
        self.save()

    def set_status_done(self):
        self.status = RequestInfoMessageStatus.DONE
        self.save()


class RequestInfoMessageAttachment(models.Model):
    """
    Модель: Вложение для запроса инфо письма
    """
    order_num = models.IntegerField('Порядковый номер')
    request_info_message = models.ForeignKey('info_messages.RequestInfoMessage', verbose_name='Письмо', related_name='attachments', on_delete=models.CASCADE)
    url = models.CharField('Ссылка на файл', max_length=1000)
    name = models.CharField('Название', max_length=200)
    format = models.CharField('Формат файла', max_length=15)
    size = models.PositiveIntegerField('Размер файла в байтах')
    about = models.TextField('Описание', blank=True, null=True)
    type = models.CharField('Тип вложения', choices=InfoMessageAttachmentType.CHOICES, max_length=15)

    objects = InfoMessageAttachmentQuerySet.as_manager()

    class Meta:
        verbose_name = 'Вложение запроса инфо письма'
        verbose_name_plural = 'Вложения запросов инфо писем'
        ordering = ['type', 'order_num']
