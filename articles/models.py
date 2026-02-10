from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.contrib.postgres.search import TrigramWordSimilarity
from django.db import models
from django.db.models import F, Window
from django.db.models import Q, Exists, OuterRef
from django.db.models.functions import Greatest
from django.db.models.functions import Lag, Lead
from django.db.models.functions import RowNumber
from django.template.loader import get_template
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied

from approvals.choices import ApprovalRole
from approvals.models import Approval
from articles.choices import (
    ArticleStatus, ArticleType, LikeType, AccessType, ArticleAttachmentType, NewGeography, TestQuestionType,
    ArticleAccess, AnswerType, NewsAccess
)
from config.models import DistributionConfiguration
from dictionaries.choices import CategoryUserType
from dictionaries.models import Category, Function
from distributions.tasks import task_comment_email_notification
from distributions.utils import EmailSend
from distributions.utils import FileLoader
from history.models import HistoryArticleStatus
from info_messages.models import InfoMessage
from sap_hr.models import EnterpriseStructure, PostGroup
from temp_storage.choices import DraftType
from temp_storage.models import Draft
from users.choices import UserEnterpriseStructType
from users.models import User
from utils.models import (
    DateModelMixin, CreateModelMixin, CounterQuerySetMixin,
    PermissionQuerySetMixin, NULLIFIED
)

TITLE_ERROR_MSG = {'unique': 'Ошибка сохранения. Новость с таким названием уже существует.'}


# region Статья


class ArticleQuerySet(PermissionQuerySetMixin, CounterQuerySetMixin):

    def get_field_weight(self, field_name):
        weights = {
            'title': 'A',
            'content_html': 'C'
        }
        weight = weights.get(field_name, 'D')

        return weight

    def v_search(self,  fields, search_text):
        """Полнотекстовый поиск"""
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
        query = SearchQuery(search_text)

        qs = self.annotate(
            rank=SearchRank(vector, query),
        ).filter(Q(rank__gte=0.1) | Q(q_filter)).order_by('-rank')

        return qs

    def t_search(self, fields, search_text):
        vector = None
        for field in fields:
            weight = self.get_field_weight(field)
            if not vector:
                vector = SearchVector(field, weight=weight)
            else:
                vector += SearchVector(field, weight=weight)
        query = SearchQuery(search_text)

        search_text = search_text.strip() if search_text else search_text
        similarity_list = [TrigramWordSimilarity(search_text, field) for field in fields]
        if len(fields) > 1:
            qs = self.annotate(
                similarity=Greatest(*similarity_list)
            )
        else:
            qs = self.annotate(
                similarity=TrigramWordSimilarity(search_text, fields[0])
            )
        qs = qs.annotate(
            rank=SearchRank(vector, query)
        )
        qs = qs.filter(
            similarity__gt=0.3
        ).order_by("-rank", "-similarity", models.F('change_dt').desc(nulls_last=True))
        return qs.distinct()

    def active(self):
        return self.filter(is_delete=False)

    def by_admin_cat(self, user):
        """
        Статьи по администратору категорий
        """
        return self.filter(
            categories__category_users__user=user,
            categories__category_users__type=CategoryUserType.ADMIN
        )

    def by_post_group_query(self, sort_order):
        """Статьи по группам должностей"""
        return self.filter(post_groups__sort_order__lte=sort_order)

    def filter_permission(self, user: User):
        if user.is_role_admin_or_super_admin():
            qs = self
        else:
            available_article_ids = user.available_article_ids or []
            qs = self.filter(id__in=available_article_ids)
        return qs

    def get_available_articles(self, user):
        cat_sub_query = Exists(Article.objects.by_admin_cat(user).filter(pk=OuterRef('id')))
        qs = self.filter(
            Q(status=ArticleStatus.PUBLISHED, access=ArticleAccess.ALL) |
            Q(cat_sub_query) |
            self.members_query(user) |
            self.subscriber_query(user)
        )
        return qs.distinct()

    def filter_delete_permission(self, user):
        if user.is_role_admin_or_super_admin():
            qs = self
        else:
            cat_sub_query = Exists(Article.objects.by_admin_cat(user).filter(pk=OuterRef('id')))
            qs = self.filter(cat_sub_query)
        return qs.distinct()

    def members_filter(self, user):
        return self.filter(self.members_query(user))

    def members_query(self, user):
        return Q(
            Q(approvals__user_id=user.id) |
            Q(author_id=user.id)
        )

    def subscriber_filter(self, user):
        return self.filter(self.subscriber_query(user))

    def subscriber_query(self, user):
        user_post_group = user.get_staff_group_id()
        user_enterprise_structures = user.enterprise_structures.exclude(
            Q(userenterprisestruct__type=UserEnterpriseStructType.ADMIN_MACRO)
        )
        target_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        subscriber_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
        )

        qs = Q(
            status=ArticleStatus.PUBLISHED,
            post_groups__id__exact=user_post_group,
        ) & Q(
            Q(
                enterprise_structures__id__in=target_struct.branch_id()
            ) | Q(
                enterprise_structures__id__in=subscriber_struct.branch_id(),
                distribution_channel_codes__overlap=user.distribution_channel_codes or []
            )
        )
        return qs

    def published(self):
        return self.filter(
            status=ArticleStatus.PUBLISHED
        )

    def director_encyclopedias(self):
        return self.active().filter(
            is_director_encyclopedia=True,
            status=ArticleStatus.PUBLISHED
        )

    def salesman_encyclopedias(self):
        return self.active().filter(
            is_salesman_encyclopedia=True,
            status=ArticleStatus.PUBLISHED
        )

    def annotate_category_id(self):
        category = ArticleCategory.objects.filter(article_id=OuterRef('id'))
        return self.annotate(
            category_id=models.Subquery(category.values('category_id')[:1])
        )

    def annotate_category_path(self):
        category = ArticleCategory.objects.filter(article_id=OuterRef('id')).order_by(
            'category__path', 'category__sort_order', 'sort_order')
        return self.annotate(
            category_path=models.Subquery(category.values('category__path')[:1]),
            cat_sort=models.Subquery(category.values('category__sort_order')[:1]),
            sort_order=models.Subquery(category.values('sort_order')[:1])
        )

    def my_info_article(self, user, article_filters: Q = None, info_filters: Q = None):
        article_q_filters = Q(
            approvals__user=user,
            approvals__role=ApprovalRole.FROM_OPERATION,
            is_delete=False)
        if article_filters:
            article_q_filters &= Q(article_filters)
        info_q_filters = Q(
            Q(Q(author=user) | Q(initiator=user)) &
            Q(is_delete=False)
        )
        if info_filters:
            info_q_filters &= Q(info_filters)

        qs1 = self.values().values(
            "status",
            "id",
            "create_dt",
            plan_public_date=models.Value(value=None, output_field=models.DateTimeField()),
            is_publish_immediately=models.Value(value=None, output_field=models.BinaryField()),
            name=models.F("title"),
            object_type=models.Value("article"),

        ).filter(article_q_filters).annotate_unpublished_changes()
        qs2 = InfoMessage.objects.all()
        qs2 = qs2.values(
            "status",
            "id",
            "create_dt",
            "plan_public_date",
            "is_publish_immediately",
            name=models.F("about"),
            object_type=models.Value("info"),
        ).filter(info_q_filters).annotate_unpublished_changes()
        return qs1.union(qs2).order_by("-create_dt")

    def secret_filter(self, is_local_environment):
        qs = self
        if not is_local_environment:
            qs = qs.filter(is_secret=False)
        return qs

    def annotate_unpublished_changes(self):
        drafts = Draft.objects.filter(
            object_type=DraftType.ARTICLE,
            object_id=models.OuterRef('id')
        )
        qs = self.annotate(
            unpublished_changes=models.Exists(drafts)
        )
        return qs

    def annotate_next_prev(self, ordering=(), is_local_environment=False):
        if not any(ordering):
            ordering = ('category_path', 'cat_sort', 'sort_order')
        qs = self.filter(categories__isnull=False)
        if not is_local_environment:
            qs = qs.filter(is_secret=False)
        qs = qs.annotate_category_path()
        return qs.annotate(
            prev_id=models.Window(
                Lag('id'), order_by=ordering
            ),
            next_id=models.Window(
                Lead('id'), order_by=ordering
            )
        )


class Article(DateModelMixin, models.Model):
    """
    Модель: статьи
    """
    is_delete = models.BooleanField('Удалена', default=False)
    is_secret = models.BooleanField('Коммерческая тайна', default=False, blank=True)
    title = models.CharField('Название', max_length=250)
    content_html = models.TextField('Описание')
    type = models.CharField('Тип', max_length=30, choices=ArticleType.CHOICES, default=ArticleType.ARTICLE)
    status = models.CharField('Статус', max_length=30, choices=ArticleStatus.CHOICES, default=ArticleStatus.DRAFT)
    access = models.CharField('Выбор доступа', max_length=30, choices=ArticleAccess.CHOICES, default=ArticleAccess.FILTER)
    distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта', base_field=models.CharField(max_length=10), blank=True, null=True)

    author = models.ForeignKey(User, verbose_name='Автор создания', related_name='articles', on_delete=models.PROTECT)

    controller = models.ForeignKey(User, verbose_name='Кем проверено на актуальность', related_name='controller_articles', on_delete=models.PROTECT, blank=True, null=True)
    date_check = models.DateTimeField('Когда проверено на актуальность', blank=True, null=True)

    change_last_user = models.ForeignKey(
        User, verbose_name='Автор изменения', related_name='change_articles', on_delete=models.PROTECT, blank=True, null=True
    )

    functions = models.ManyToManyField(Function, verbose_name='Функции', related_name='articles', blank=True)
    favourites = models.ManyToManyField(User, verbose_name='В избранном', related_name='favourite_articles', blank=True)
    categories = models.ManyToManyField(
        Category,
        related_name='articles',
        through='ArticleCategory',
        through_fields=('article', 'category'),
    )
    enterprise_structures = models.ManyToManyField(
        EnterpriseStructure,
        related_name='articles',
        through='ArticleEnterpriseStruct',
        through_fields=('article', 'enterprise_struct'),
    )
    post_groups = models.ManyToManyField(
        PostGroup,
        related_name='articles',
        through='ArticlePostGroup',
        through_fields=('article', 'postgroup'),
    )
    is_director_encyclopedia = models.BooleanField('Это энциклопедия директора магазина', default=False)
    is_salesman_encyclopedia = models.BooleanField('Это энциклопедия продавца-кассира', default=False)
    delete_dt = models.DateTimeField('Дата удаления статьи', blank=True, null=True, default=None)
    delete_user = models.ForeignKey(
        User, verbose_name='Автор удаления', related_name='deleted_articles',
        on_delete=models.SET_NULL, blank=True, null=True, default=None
    )

    objects = ArticleQuerySet.as_manager()

    class Meta:
        verbose_name = 'Статья'
        verbose_name_plural = 'Статьи'

    def __str__(self):
        return self.title

    @property
    def web_link(self):
        if hasattr(self, 'category_id'):
            category_id = self.category_id
        else:
            category_id = self.first_category_id
        return (
            f"{settings.FRONT_HOST}/knowledgebase/categories/"
            f"{category_id}/articles/{self.id}"
        )

    def destroy(self, user=None):
        # Удалять все подчиненные согласования
        self.approvals.all().delete()
        # Удаляем привязку данной статьи в избранное у всех пользователей
        self.favourites.clear()
        # Отмечать все подчиненные новости статусом Удалено
        self.news.update(is_delete=True)
        # Статус = “Черновик”
        self.status = ArticleStatus.DRAFT
        # Автор удаления = id пользователя из реквеста
        self.delete_user = user
        # Дата удаления записи = “Текущая дата время“
        self.delete_dt = timezone.now()
        # присваивать статус Удалено
        self.is_delete = True
        self.save()

    def is_project(self):
        """
        Тип: Проект
        """
        return self.type == ArticleType.PROJECT

    def is_draft(self):
        """
        Статус: Черновик
        """
        return self.status == ArticleStatus.DRAFT

    def is_on_actualization(self):
        """
        Статус: На актуализации
        """
        return self.status == ArticleStatus.ON_ACTUALIZATION

    def add_view(self, user):
        try:
            ArticleView.objects.get_or_create(user=user, article=self)
        except Exception:
            pass

    def _save_questions(self, objects, user):
        """
        Сохранение тестовых вопросов
        """
        ids = []
        if objects is None:
            return ids

        for data in objects:
            object_id = data.get('id')
            answers = data.pop('answers')
            data['author'] = user
            postgroup = data.pop('postgroup', None)
            data['article'] = self
            data['test_seconds'] = TestQuestion.ANSWER_SECONDS * len(answers)
            instance, created = TestQuestion.objects.update_or_create(pk=object_id, defaults=data)
            instance._save_answers(answers)
            instance._save_postgroup(postgroup)
            ids.append(instance.pk)
        TestQuestion.objects.filter(article=self).exclude(pk__in=ids).delete()
        return ids

    def _save_categories(self, category_ids):
        if category_ids is None:
            return

        exists_ids = ArticleCategory.objects.filter(article=self).values_list('category_id', flat=True)
        for_create = [
            ArticleCategory(article=self, category_id=category_id)
            for category_id in category_ids
            if category_id not in exists_ids
        ]
        if for_create:
            ArticleCategory.objects.bulk_create(for_create, ignore_conflicts=True)
        ArticleCategory.objects.filter(article=self).exclude(category_id__in=category_ids).delete()

    def _save_objects(self, model, objects, user=None, qs=None):
        """
        Сохранение вложенных сущностей
        """
        ids = []
        if objects is None:
            return ids

        for object in objects:
            object_id = object.get('id')
            if not object_id and hasattr(model, 'author'):
                object.setdefault('author', user)
            if hasattr(model, 'change_last_user'):
                object.setdefault('change_last_user', user)
            object['article'] = self
            instance, created = model.objects.update_or_create(pk=object_id, defaults=object)
            ids.append(instance.pk)
        if not qs:
            qs = model.objects.all()
        qs.filter(article=self).exclude(pk__in=ids).delete()
        return ids

    def save_approvals(self, approvals, user):
        ids = []
        if approvals is None:
            return

        for approval in approvals:
            approval['article'] = self
            approval['author'] = user
            approval.pop('id', None)
            instance, _ = Approval.objects.update_or_create(
                article=approval['article'],
                user=approval['user'],
                role=approval['role'],
                defaults=approval
            )
            instance.create_history_status(create_user=user)
            ids.append(instance.id)
        Approval.objects.filter(article=self).draft().exclude(pk__in=ids).delete()

    def _save_enterprise_struct(self, enterprise_struct_ids):   # привязка текущей статьи к орг. структуре
        enterprise_struct_ids_new = []
        if enterprise_struct_ids is None:
            return enterprise_struct_ids_new    # если пустое значение, то вернём пустой список
        for enterprise_struct_id in enterprise_struct_ids:
            instance, created = ArticleEnterpriseStruct.objects.update_or_create(enterprise_struct_id=enterprise_struct_id, article_id=self.pk)
            enterprise_struct_ids_new.append(instance.enterprise_struct_id)
        ArticleEnterpriseStruct.objects.filter(article_id=self.pk).exclude(enterprise_struct_id__in=enterprise_struct_ids_new).delete()
        return enterprise_struct_ids_new

    def _save_postgroup(self, postgroup_ids):  # привязка текущей статьи к орг. структуре
        postgroup_ids_new = []
        if postgroup_ids is None:
            return postgroup_ids_new  # если пустое значение, то вернём пустой список
        for postgroup_id in postgroup_ids:
            instance, created = ArticlePostGroup.objects.update_or_create(postgroup_id=postgroup_id, article_id=self.pk)
            postgroup_ids_new.append(instance.postgroup_id)
        ArticlePostGroup.objects.filter(article_id=self.pk).exclude(postgroup_id__in=postgroup_ids_new).delete()
        return postgroup_ids_new

    def _save_courses(self, objects, user):
        """
        Сохранение тестовых вопросов
        """
        ids = []
        if objects is None:
            return ids
        for data in objects:
            object_id = data.get('id')
            data['article'] = self
            data['author'] = user
            data.pop('id', None)
            instance, _ = ArticleCourse.objects.update_or_create(
                id=object_id,
                defaults=data
            )
            ids.append(instance.pk)
        ArticleCourse.objects.filter(article=self).exclude(pk__in=ids).delete()
        return ids

    def can_published(self):
        """
        Можно опубликовать статью

        Если статус "Согласовано"
        или если нет согласований для согласования
        """
        if self.status == ArticleStatus.AGREED:
            return True
        if not self.approvals.filter(need_approval=True).exists():
            return True
        return False

    def create_history_status(self, expert=None, create_user=None, comment=''):
        HistoryArticleStatus.objects.create(
            article=self,
            status=self.status,
            status_type=True if expert else False,
            expert=expert,
            create_user=create_user,
            comment=comment,
        )

    def create_comment(self, user, is_admin_chat=True, is_system=True, comment=None):
        comment = comment or {
            ArticleStatus.AGREED: 'Согласовано',
            ArticleStatus.PUBLISHED: 'Статья опубликована',
            ArticleStatus.ON_ACTUALIZATION: 'Требуется актуализация',
            ArticleStatus.ON_APPROVAL: 'Статья отправлена на согласование',
            ArticleStatus.DRAFT: 'Статья отправлена в черновик'
        }.get(self.status, '')
        return ArticleComment.objects.create(
            article=self,
            comment=comment,
            is_admin_chat=is_admin_chat,
            is_system=is_system,
            user=user,
        )

    def is_published(self):
        return self.status == ArticleStatus.PUBLISHED

    def has_all_access(self):
        return self.access == ArticleAccess.ALL

    def check_permission(self, user):
        if user.is_role_admin_or_super_admin():
            return

        if self.is_published() and self.has_all_access():
            return
        is_admin_category = user.user_categories.filter(
            category__in=self.categories.all(),
            type=CategoryUserType.ADMIN,
        ).exists()

        if is_admin_category or self.author == user:
            return

        if self.approvals.filter(user=user).exists():
            return

        user_post_group = user.get_staff_group_id()
        enterprise_filter = Q(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        has_share_codes = bool(
            set(self.distribution_channel_codes) &
            set(user.distribution_channel_codes)
        )
        if has_share_codes:
            enterprise_filter = enterprise_filter | Q(
                userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
            )
        user_enterprise_structures = user.enterprise_structures.exclude(
            Q(userenterprisestruct__type=UserEnterpriseStructType.ADMIN_MACRO)
        ).filter(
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
            raise PermissionDenied('Для доступа к статье подключитесь в кор.сеть')

    def has_admins_permissions(self, user):
        has_permissions = False
        is_admin_category = user.user_categories.filter(
            category__in=self.categories.all(),
            type=CategoryUserType.ADMIN,
        ).exists()

        if user.is_role_admin_or_super_admin() or is_admin_category:
            has_permissions = True
        return has_permissions

    def check_delete_permission(self, user):

        if not self.has_admins_permissions(user):
            raise ValidationError(
                'Удаление статьи доступно суперадмину,'
                ' администратору портала или администратору категорий'
            )

    def check_recovery_permission(self, user):
        if not self.has_admins_permissions(user):
            raise ValidationError(
                'Восстановление статьи доступно суперадмину, '
                'администратору портала или администратору категорий'
            )

    @property
    def first_category_id(self):
        category = self.categories.order_by('path', 'sort_order').first()
        if category:
            return category.id

    @property
    def first_category_name(self):
        category = self.categories.order_by('path', 'sort_order').first()
        if category:
            return category.name

    @property
    def get_names_categories(self):
        return '; '.join(self.categories.values_list('name', flat=True))

    @property
    def get_names_approvals_from_operation(self):
        return '; '.join([approval.user.get_fio() for approval in self.approvals.role_from_operation() if approval.user])

    def recovery(self):
        self.is_delete = False
        self.delete_dt = None
        self.delete_user = None
        self.save()
        self.news.all().update(is_delete=False)

    def full_delete(self):
        self.news.all().delete()
        self.delete()

    def letter_link(self):
        host = settings.FRONT_HOST
        category_id = self.first_category_id
        return f'{host}/knowledgebase/categories/{category_id}/articles/{self.id}'

    def get_email_template(self, event, user, request_user):
        templates_map = {
            ArticleStatus.AGREED: 'approvals/article_agreed_notification.html',
            ArticleStatus.ON_ACTUALIZATION: 'approvals/article_on_actualization_notification.html',
            ArticleStatus.ON_REVISION: 'approvals/article_on_revision_notification.html',
            ArticleStatus.DRAFT: 'approvals/article_on_draft_notification.html',
            'to_draft': 'approvals/article_on_draft_notification_for_approvers.html',
        }
        html_template_email = get_template(templates_map.get(event))
        rendered_html = html_template_email.render(
            {
                'article': self,
                'user': user,
                'request_user': request_user,
                'subject': self.get_email_subject(event),
                'host': settings.FRONT_HOST
            }
        )
        return rendered_html

    def get_email_to_event(self, user) -> list[str]:
        """Извлекает адреса эл.почты"""
        conf = DistributionConfiguration.get_solo()
        emails = [user.get_email()]
        if conf.debug:
            emails = conf.debug_emails
        return emails

    def get_email_subject(self, event):
        event_mapper = {
            'to_draft': 'Отмена согласования'
        }
        event_mapper.update(dict(ArticleStatus.CHOICES))
        event_msg = event_mapper.get(event, 'Не определен')
        default = f'Инфоцентр - уведомление о событии "{event_msg}"'
        subjects_map = {
            ArticleStatus.AGREED: default,
            ArticleStatus.ON_ACTUALIZATION: default,
            ArticleStatus.ON_REVISION: default,
            ArticleStatus.DRAFT: f'Инфоцентр - уведомление о событии "В {event_msg.lower()}"',
        }
        return subjects_map.get(event, default)

    def email_event_notification(self, event, user=None, request_user=None):
        from articles import tasks
        tasks.send_event_notification(
            self.id,
            event,
            user_id=user.id if user else None,
            request_user_id=request_user.id if request_user else None
        )

    def send_event_notification(self, event, user=None, request_user=None):
        approval = self.approvals.role_from_operation().first()
        if not approval:
            return
        user_from_operation = approval.user
        template = self.get_email_template(event, user, request_user)
        emails = self.get_email_to_event(user_from_operation)
        if any(emails):
            msg = EmailSend(
                to=emails,
                subject=self.get_email_subject(event),
                content_html=template,
            )
            msg.run()

    def related_info_messages(self):
        return self.info_messages.all().order_by(
            models.F('plan_public_date').desc(nulls_last=True)
        )


class ArticleCategoryQuerySet(models.QuerySet):

    def active(self):
        return self.filter(article__is_delete=False)

    def filter_permission(self, user):
        if user.is_role_admin_or_super_admin():
            qs = self
        else:
            cat_sub_query = Exists(Article.objects.by_admin_cat(user).filter(pk=OuterRef('article__id')))
            qs = self.filter(
                Q(article__status=ArticleStatus.PUBLISHED, article__access=ArticleAccess.ALL) |
                Q(cat_sub_query) |
                self.members_query(user) |
                self.subscriber_query(user)
            )

        return qs.active()

    def members_filter(self, user):
        return self.filter(self.members_query(user))

    def members_query(self, user):
        return Q(
            Q(article__approvals__user_id=user.id) |
            Q(article__author_id=user.id)
        )

    def subscriber_filter(self, user):
        return self.filter(self.subscriber_query(user))

    def subscriber_query(self, user):
        user_post_group = user.get_staff_group_id()
        user_enterprise_structures = user.enterprise_structures.exclude(
            Q(userenterprisestruct__type=UserEnterpriseStructType.ADMIN_MACRO)
        )
        target_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        subscriber_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
        )

        qs = Q(
            article__status=ArticleStatus.PUBLISHED,
            article__post_groups__id__exact=user_post_group,
        ) & Q(
            Q(
                article__enterprise_structures__id__in=target_struct.branch_id()
            ) | Q(
                article__enterprise_structures__id__in=subscriber_struct.branch_id(),
                article__distribution_channel_codes__overlap=user.distribution_channel_codes or []
            )
        )
        return qs

    def director_encyclopedias(self):
        return self.active().filter(
            article__is_director_encyclopedia=True,
            article__status=ArticleStatus.PUBLISHED
        ).order_by(
            'category__path',
            'category__sort_order',
            'sort_order'
        ).select_related('article', 'category')

    def salesman_encyclopedias(self):
        return self.active().filter(
            article__is_salesman_encyclopedia=True,
            article__status=ArticleStatus.PUBLISHED
        ).order_by(
            'category__path',
            'category__sort_order',
            'sort_order'
        ).select_related('article', 'category')

    def add_row_number_encyclopedias(self):
        return self.annotate(
            row_number=Window(
                expression=RowNumber(),
                partition_by=F('category__path'),
                order_by=("category__path", "category__sort_order", "sort_order"))
        )

    def with_chapters(self):
        article_category: ArticleCategory
        mapper = set()
        for article_category in self:
            parents = list(
                article_category.category.get_ancestors().values_list('name', 'depth')
            )
            parents.append(
                (article_category.category.name, article_category.category.depth)
            )
            existed_key = []
            for parent in tuple(parents):
                existed_key.append(parent)
                if tuple(existed_key) not in mapper:
                    mapper.add(tuple(existed_key))
                else:
                    parents.remove(parent)
            article_category.__setattr__('chapters', parents)
        return list(self)


class ArticleCategory(models.Model):
    article = models.ForeignKey(Article, verbose_name='Статья', on_delete=models.CASCADE, related_name='article_categories')
    category = models.ForeignKey(Category, verbose_name='Категория', on_delete=models.CASCADE, related_name='category_articles')
    sort_order = models.IntegerField('Сортировка', default=0)

    objects = ArticleCategoryQuerySet.as_manager()

    class Meta:
        unique_together = ('article', 'category')
        verbose_name = 'Категория статьи'
        verbose_name_plural = 'Категории статей'


class ArticleCourse(CreateModelMixin, models.Model):
    """
    Модель: курса статьи
    """
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='courses', on_delete=models.CASCADE)
    name = models.CharField('Название курса', max_length=50)
    link = models.CharField('Ссылка на курс', max_length=500)
    author = models.ForeignKey(User, verbose_name='Автор', related_name='article_courses', on_delete=models.PROTECT)

    class Meta:
        verbose_name = 'Курс'
        verbose_name_plural = 'Курсы'

    def __str__(self):
        return self.name


# endregion


# region Новость

class NewQuerySet(CounterQuerySetMixin, PermissionQuerySetMixin):

    def active(self, flag=True):
        return self.exclude(is_delete=flag)

    def subscriber_filter(self, user):
        return self.filter(self.subscriber_query(user))

    def subscriber_query(self, user):
        user_post_group = user.get_staff_group_id()
        user_enterprise_structures = user.enterprise_structures.exclude(
            Q(userenterprisestruct__type=UserEnterpriseStructType.ADMIN_MACRO)
        )
        target_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.TARGET
        )
        subscriber_struct = user_enterprise_structures.filter(
            userenterprisestruct__type=UserEnterpriseStructType.SUBSCRIPTION
        )

        qs = (
                # ~Q(access=NewsAccess.ALL) &
                Q(post_groups__id__exact=user_post_group) &
                Q(
                    Q(
                        enterprise_structures__id__in=target_struct.branch_id()
                    ) | Q(
                        enterprise_structures__id__in=subscriber_struct.branch_id(),
                        distribution_channel_codes__overlap=user.distribution_channel_codes or []
                    )
                )
        )
        return qs

    def filter_permission(self, user: User):
        qs = self
        if not user.is_role_admin_or_super_admin():
            available_news_ids = user.available_news_ids or []
            qs = qs.filter(id__in=available_news_ids)
        return qs

    def get_available_news(self, user: User):
        available_article_ids = user.available_article_ids or []
        qs = self.active()
        qs = qs.filter(
            plan_public_date__lte=timezone.now(),
            is_view=True,
        )
        qs = qs.filter(
            Q(
                article_id__in=available_article_ids
            ) |
            Q(
                access=NewsAccess.ALL,
            ) |
            self.subscriber_query(user)
        )
        return qs.distinct()


class New(DateModelMixin, models.Model):
    """
    Модель: Новости
    """
    title = models.CharField('Название', max_length=250)
    content_html = models.TextField('Описание')
    is_view = models.BooleanField('Отображать', default=False)
    is_delete = models.BooleanField('Удалена', default=False)
    access_type = models.CharField('Тип доступа', max_length=30, choices=AccessType.CHOICES, blank=True, null=True)
    old_geography = models.CharField('География (deprecated)', max_length=150, choices=NewGeography.CHOICES, blank=True, null=True)
    geography = models.ForeignKey('dictionaries.Geography', verbose_name='География', default=None,
                                  blank=True, null=True, on_delete=models.SET_NULL)
    recipient = models.CharField('Получатель', max_length=30, blank=True, null=True)
    is_send_my_work = models.BooleanField('Передать в Моя работа', default=False)
    plan_public_date = models.DateTimeField('Плановая дата публикации', blank=True, null=True)

    author = models.ForeignKey(User, verbose_name='Автор', related_name='news', on_delete=models.PROTECT)
    change_last_user = models.ForeignKey(User, verbose_name='Пользователь последнего изменения', related_name='last_change_news', on_delete=models.PROTECT)
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='news', on_delete=models.PROTECT, blank=True, null=True)
    info_message = models.ForeignKey(InfoMessage, verbose_name='Инфо письмо', related_name='news', on_delete=models.PROTECT, blank=True, null=True)
    expert = models.ForeignKey(User, verbose_name='Эксперт', related_name='expert_news', on_delete=models.PROTECT, blank=True, null=True)
    functions = models.ManyToManyField(Function, verbose_name='Функции', related_name='news', blank=True)
    favourites = models.ManyToManyField(User, verbose_name='В избранном', related_name='favourite_news', blank=True)
    access = models.CharField('Выбор доступа', max_length=30, choices=NewsAccess.CHOICES, **NULLIFIED)
    distribution_channel_codes = ArrayField(verbose_name='Каналы сбыта', base_field=models.CharField(max_length=10), blank=True, null=True)
    enterprise_structures = models.ManyToManyField(
        EnterpriseStructure,
        related_name='news_list',
        through='NewsEnterpriseStruct',
        through_fields=('news', 'enterprise_struct'),
    )
    post_groups = models.ManyToManyField(
        PostGroup,
        related_name='news_list',
        through='NewsPostGroup',
        through_fields=('news', 'postgroup'),
    )

    objects = NewQuerySet.as_manager()

    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости'

    def __str__(self):
        return f'Новость: {self.title}'

    def destroy(self):
        self.is_delete = True
        self.save()

    def get_geography_key(self):
        if self.geography:
            return self.geography.key

    def _save_enterprise_struct(self, enterprise_struct_ids):
        """Привязка текущей новости к орг. структуре."""
        enterprise_struct_ids_new = []
        if enterprise_struct_ids is None:
            # Очищаем в БД
            self.news_enterprise_struct.all().delete()
            return enterprise_struct_ids_new    # если пустое значение, то вернём пустой список
        for enterprise_struct_id in enterprise_struct_ids:
            instance, created = NewsEnterpriseStruct.objects.update_or_create(enterprise_struct_id=enterprise_struct_id, news_id=self.pk)
            enterprise_struct_ids_new.append(instance.enterprise_struct_id)
        self.news_enterprise_struct.exclude(enterprise_struct_id__in=enterprise_struct_ids_new).delete()
        return enterprise_struct_ids_new

    def _save_postgroup(self, postgroup_ids):  # привязка текущей статьи к орг. структуре
        postgroup_ids_new = []
        if postgroup_ids is None:
            self.news_postgroups.all().delete()
            return postgroup_ids_new  # если пустое значение, то вернём пустой список
        for postgroup_id in postgroup_ids:
            instance, created = NewsPostGroup.objects.update_or_create(postgroup_id=postgroup_id, news_id=self.pk)
            postgroup_ids_new.append(instance.postgroup_id)
        self.news_postgroups.exclude(postgroup_id__in=postgroup_ids_new).delete()
        return postgroup_ids_new

# endregion


# region Комментарии Статьи/Новости


class ArticleComment(DateModelMixin, models.Model):
    comment = models.TextField('Комментарий')
    is_admin_chat = models.BooleanField('Чат администратора', default=False)
    is_system = models.BooleanField('Системный комментарий', default=False)

    article = models.ForeignKey(Article, verbose_name='Статья', related_name='comments', on_delete=models.CASCADE)
    parent = models.ForeignKey(
        'self', verbose_name='Родительский комментарий', related_name='comments',
        on_delete=models.CASCADE, blank=True, null=True
    )
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='article_comments', on_delete=models.PROTECT)

    class Meta:
        verbose_name = 'Комментарий статьи'
        verbose_name_plural = 'Комментарии статей'

    def __str__(self):
        return f'Комментарий: {self.comment[:30]}...'

    def get_is_edit(self):
        return self.change_dt.ctime() != self.create_dt.ctime()

    def send_comment_email_notification(self, user):
        users_from_operation = list(self.article.approvals.role_from_operation().values_list(
            'user__email', flat=True
        ))
        message = (
            f'Новый комментарий от {user.get_fio()} '
            f'в cтатье <a href="{self.article.web_link}">'
            f'{self.article.title}</a>'
        )
        task_comment_email_notification.delay(
            emails=users_from_operation,
            message=message,
            comment=self.comment
        )


class TestQuestionQuerySet(models.QuerySet):

    def by_posts(self, staff_ids):
        return self.filter(post_groups__id__in=staff_ids)


class TestQuestion(DateModelMixin, models.Model):
    ANSWER_SECONDS = 16

    article = models.ForeignKey(Article, verbose_name='Статья', related_name='test_questions', on_delete=models.CASCADE)
    question = models.CharField('Вопрос', max_length=250)
    type = ArrayField(models.CharField(max_length=15, choices=TestQuestionType.CHOICES), size=2, blank=True, null=True)
    answer_type = models.CharField('Тип ответов', max_length=20, choices=AnswerType.CHOICES, default=AnswerType.ONE)
    test_seconds = models.IntegerField('Время на прохождение теста', default=0)
    author = models.ForeignKey(User, verbose_name='Автор', related_name='author_test_questions', blank=True, null=True, on_delete=models.PROTECT)
    post_groups = models.ManyToManyField(
        PostGroup,
        related_name='test_question',
        through='TestQuestionPostGroup',
        through_fields=('test_question', 'postgroup'),
    )

    objects = TestQuestionQuerySet.as_manager()

    class Meta:
        verbose_name = 'Тестовый вопрос'
        verbose_name_plural = 'Тестовые вопросы'

    def __str__(self):
        return self.question

    def _save_answers(self, objects):
        """
        Сохранение тестовых ответов
        """
        ids = []
        if objects is None:
            return ids

        for data in objects:
            object_id = data.get('id')
            data['test_question'] = self
            instance, created = TestAnswer.objects.update_or_create(pk=object_id, defaults=data)
            ids.append(instance.pk)
        TestAnswer.objects.filter(test_question=self).exclude(pk__in=ids).delete()
        return ids

    def _save_postgroup(self, postgroup_ids):
        postgroup_ids_new = []
        if postgroup_ids is None:
            return postgroup_ids_new
        for postgroup_id in postgroup_ids:
            instance, created = TestQuestionPostGroup.objects.update_or_create(postgroup_id=postgroup_id, test_question_id=self.pk)
            postgroup_ids_new.append(instance.postgroup_id)
        TestQuestionPostGroup.objects.filter(test_question_id=self.pk).exclude(postgroup_id__in=postgroup_ids_new).delete()
        return postgroup_ids_new

    def post_group_ids(self):
        return list(self.post_groups.values_list('id', flat=True))


class TestAnswer(DateModelMixin, models.Model):
    answer = models.CharField('Ответ', max_length=250)
    is_true = models.BooleanField('Верно')
    test_question = models.ForeignKey(
        TestQuestion, verbose_name='Тестовый вопрос', related_name='test_answers', on_delete=models.CASCADE
    )
    order_num = models.IntegerField('Порядок', default=0)

    class Meta:
        verbose_name = 'Тестовый ответ'
        verbose_name_plural = 'Тестовые ответы'

    def __str__(self):
        return self.answer

# endregion


# region Лайки Статьи/Новости


class LikeAbstract(models.Model):
    """
    Абстрактная модель лайков/дизлайков
    """
    type = models.CharField(verbose_name='Тип лайка', max_length=30, choices=LikeType.CHOICES)
    create_dt = models.DateTimeField('Создание записи', auto_now_add=True)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='%(class)s_likes', on_delete=models.CASCADE)

    class Meta:
        abstract = True

    def is_like(self):
        return self.type == LikeType.LIKE

    def is_dislike(self):
        return self.type == LikeType.DISLIKE


class LikeBaseQueryset(models.QuerySet):
    def only_likes(self):
        return self.filter(type=LikeType.LIKE)

    def only_dislikes(self):
        return self.filter(type=LikeType.DISLIKE)


class ArticleLikeQueryset(LikeBaseQueryset):
    pass


class ArticleLike(LikeAbstract):
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='likes', on_delete=models.CASCADE)
    objects = ArticleLikeQueryset.as_manager()

    class Meta:
        verbose_name = 'Лайк статьи'
        verbose_name_plural = 'Лайки статей'
        unique_together = (('user', 'article'),)

    def __str__(self):
        return f'{self.get_type_display()} от пользователя:{self.user_id} статьи:{self.article_id}'


class NewLikeQueryset(LikeBaseQueryset):
    pass


class NewLike(LikeAbstract):
    new = models.ForeignKey(New, verbose_name='Новость', related_name='likes', on_delete=models.CASCADE)
    objects = NewLikeQueryset.as_manager()

    class Meta:
        verbose_name = 'Лайк новости'
        verbose_name_plural = 'Лайки новостей'
        unique_together = (('user', 'new'),)

    def __str__(self):
        return f'{self.get_type_display()} от пользователя:{self.user_id} новости:{self.new_id}'
# endregion


# region Просмотры Статьи/Новости

class ArticleView(CreateModelMixin, models.Model):
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='views', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='article_views', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Просмотр статьи'
        verbose_name_plural = 'Просмотры статей'
        unique_together = (('user', 'article'),)


class NewView(CreateModelMixin, models.Model):
    new = models.ForeignKey(New, verbose_name='Новость', related_name='views', on_delete=models.CASCADE)
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='new_views', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Просмотр новости'
        verbose_name_plural = 'Просмотры новостей'
        unique_together = (('user', 'new'),)

# endregion


# region Вложения

class ArticleAttachmentQuerySet(models.QuerySet):
    def media(self):
        return self.filter(type=ArticleAttachmentType.MEDIA)

    def attachments(self):
        return self.filter(type=ArticleAttachmentType.ATTACHMENT)

    def filter_permission(self, user):
        articles = Exists(
            Article.objects.filter_permission(user).filter(
                id=OuterRef('article_id'),
                is_delete=False
            )
        )
        return self.filter(articles)

    def service(self):
        return self.filter(type=ArticleAttachmentType.SERVICE)

    def without_service(self):
        return self.exclude(type=ArticleAttachmentType.SERVICE)

    def available(self, user, is_admin_category=False):
        is_admin = user.is_role_admin_or_super_admin() or is_admin_category
        if not user.is_anonymous and is_admin:
            return self
        return self.without_service()


class ArticleAttachment(models.Model):
    """
    Модель: Вложение статьи
    """
    order_num = models.IntegerField('Порядковый номер')
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='attachments', on_delete=models.CASCADE)
    url = models.CharField('Ссылка на файл', max_length=1000)
    name = models.CharField('Название', max_length=200)
    format = models.CharField('Формат файла', max_length=15)
    size = models.PositiveIntegerField('Размер файла в байтах')
    about = models.TextField('Описание', blank=True, null=True)
    type = models.CharField('Тип вложения', choices=ArticleAttachmentType.CHOICES, max_length=15)

    objects = ArticleAttachmentQuerySet.as_manager()

    class Meta:
        verbose_name = 'Вложение статьи'
        verbose_name_plural = 'Вложения статей'
        ordering = ['type', 'order_num']

    def get_filename(self):
        return f'{self.name}.{self.format}'

    def get_file_data(self):

        # получим текущий файл
        loader = FileLoader(self.url)
        # буферизируем данные в памяти
        data = loader.get_data()
        return data

# endregion


# region Enterprise tree

class ArticleEnterpriseStruct(models.Model):
    """
    Модель: Привязка Статьи к оргструктуре
    """
    article = models.ForeignKey(Article, verbose_name='Статья', related_name='enterprise_struct', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('article', 'enterprise_struct')
        verbose_name = 'Привязка Статьи к оргструктуре'
        verbose_name_plural = 'Привязка Статьи к оргструктуре'

# endregion


# region Post group

class ArticlePostGroup(models.Model):
    """
    Модель: Привязка Статьи к группам должностей
    """
    article = models.ForeignKey(Article, verbose_name='Статья', blank=True, on_delete=models.CASCADE)
    postgroup = models.ForeignKey(PostGroup, verbose_name='Группа должности', blank=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('article', 'postgroup')
        verbose_name = 'Привязка Статьи к группам должностей'
        verbose_name_plural = 'Привязка Статьи к группам должностей'

# endregion


class TestQuestionPostGroup(models.Model):
    """
    Модель: Привязка Тестов к группам должностей
    """
    test_question = models.ForeignKey(TestQuestion, verbose_name='Тест', blank=True, on_delete=models.CASCADE)
    postgroup = models.ForeignKey(PostGroup, verbose_name='Группа должности', blank=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('test_question', 'postgroup')
        verbose_name = 'Привязка Теста к группам должностей'
        verbose_name_plural = 'Привязка Теста к группам должностей'


class ArticleLocking(CreateModelMixin):
    article = models.ForeignKey(Article, verbose_name='Статья', on_delete=models.CASCADE, related_name='lockers')
    user = models.ForeignKey(User, verbose_name='Пользователь', related_name='article_lockers', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Блокировка статьи'
        verbose_name_plural = 'Блокировки статей'


class NewsEnterpriseStruct(models.Model):
    """
    Модель: Привязка Новости к оргструктуре
    """
    news = models.ForeignKey(New, verbose_name='Новость', related_name='news_enterprise_struct', on_delete=models.CASCADE)
    enterprise_struct = models.ForeignKey(EnterpriseStructure, verbose_name='Структурная единица', blank=False, null=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('news', 'enterprise_struct')
        verbose_name = 'Привязка Новости к оргструктуре'
        verbose_name_plural = 'Привязки Новостей к оргструктуре'


class NewsPostGroup(models.Model):
    """
    Модель: Привязка Новости к группам должностей
    """
    news = models.ForeignKey(New, verbose_name='Новость', blank=True, related_name='news_postgroups', on_delete=models.CASCADE)
    postgroup = models.ForeignKey(PostGroup, verbose_name='Группа должности', blank=True, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('news', 'postgroup')
        verbose_name = 'Привязка Новости к группам должностей'
        verbose_name_plural = 'Привязки Новостей к группам должностей'
