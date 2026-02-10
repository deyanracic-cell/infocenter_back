from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.db import models
from django.db.models import F, Max, Case, When
from django.db.models import OuterRef, Subquery
from django.db.models import Q
from django.db.models.functions import Coalesce
from django.template.loader import get_template
from django.utils.timezone import now as tz_now
from rest_framework.exceptions import ValidationError as RestValidationError

from approvals.choices import ApprovalStatus, ApprovalRole
from approvals.raw_query import FOR_APPROVAL_COUNTS
from config.models import DistributionConfiguration
from distributions.tasks import email_notification_approvals_task
from distributions.utils import EmailSend
from history.models import HistoryArticleStatus, HistoryInfoMessageStatus
from info_messages.choices import InfoMessageStatus
from notifications.models import (
    Notification, NotificationType, NotificationCategory, NotificationChapter
)
from utils.models import DateModelMixin, dictfetchall


class ApprovalQuerySet(models.QuerySet):
    def draft(self):
        return self.filter(status=ApprovalStatus.DRAFT)

    def update(self, **kwargs):
        # Если на обновление пришел статус, то обновляем время статуса
        if 'status' in kwargs:
            kwargs['status_dt'] = tz_now()
        # Дату изменения меняем всегда
        kwargs['change_dt'] = tz_now()
        return super().update(**kwargs)

    def on_approval_only(self):
        return self.filter(status=ApprovalStatus.ON_APPROVAL)

    def with_articles(self):
        return self.filter(article__isnull=False)

    def with_info_messages(self):
        return self.filter(info_message__isnull=False)

    def create_article_history_status(self, comment='', create_user=None):
        HistoryArticleStatus.objects.bulk_create(
            [
                HistoryArticleStatus(
                    article_id=approval.article_id,
                    status=approval.status,
                    status_type=True,
                    expert_id=approval.user_id,
                    create_user=create_user,
                    comment=comment,
                ) for approval in self.with_articles()
            ]
        )

    def create_im_history_status(self, comment='', create_user=None):
        HistoryInfoMessageStatus.objects.bulk_create(
            [
                HistoryInfoMessageStatus(
                    info_message=approval.info_message,
                    status=approval.status,
                    status_type=True,
                    expert_id=approval.user_id,
                    create_user=create_user,
                    comment=comment,
                ) for approval in self.with_info_messages()
            ]
        )

    def make_notifications(self, type, category, chapter, is_read=False, user=None):
        Notification.objects.bulk_create(
            [
                Notification(
                    type=type,
                    category=category,
                    chapter=chapter,
                    user=user or approval.user,
                    article=approval.article,
                    info_message=approval.info_message,
                    is_read=is_read
                )
                for approval in self
            ]
        )

    def make_email_notifications(self):
        for approval in self:
            email_notification_approvals_task.delay(approval.id)

    def email_event_notification(self, event, request_user):
        for approval in self:
            approval.event_notification(event, request_user=request_user)

    def for_approval(self, info_message):
        return self.filter(
            Q(info_message=info_message,
              need_approval=True),
            ~Q(status=ApprovalStatus.ON_APPROVAL)
        )

    def except_fin_approval(self):
        return self.exclude(role=ApprovalRole.FIN_APPROVAL_IM)

    def set_status(self, status):
        return self.update(status=status)

    def other_fin_approvals(self, info_message):
        return self.filter(
            Q(need_approval=True, info_message=info_message, role=ApprovalRole.FIN_APPROVAL_IM),
            ~Q(status__in=[ApprovalStatus.AGREED, ApprovalStatus.ON_APPROVAL])
            )

    def simple_not_agreed(self, info_message):
        return self.filter(
            Q(need_approval=True, info_message=info_message),
            ~Q(status=ApprovalStatus.AGREED),
            ~Q(role=ApprovalRole.FIN_APPROVAL_IM)
        )

    def with_active(self):
        return self.filter(
            Q(info_message__is_delete=False) |
            Q(article__is_delete=False)
        )

    def need_approval(self):
        return self.with_active().filter(need_approval=True)

    def __get_last_date(self):
        from articles.models import ArticleStatus
        from info_messages.models import InfoMessageStatus
        return Coalesce(
                Max(
                    Case(
                        When(
                            article__history_status__status_type=False,
                            article__history_status__status=ArticleStatus.ON_APPROVAL,
                            then='article__history_status__create_dt'
                        )
                    )
                ),
                Max(
                    Case(
                        When(
                            info_message__history_status__status_type=False,
                            info_message__history_status__status=InfoMessageStatus.ON_APPROVAL,
                            then='info_message__history_status__create_dt'
                        )
                    )
                )
            )

    def __get_status(self):
        return Coalesce('article__status', 'info_message__status')

    def __get_name(self):
        return Coalesce('article__title', 'info_message__about')

    def __get_type(self):
        return Case(
            When(
                info_message_id__isnull=False,
                then=models.Value('info'),
            ),
            When(
                article_id__isnull=False,
                then=F('article__type'),
            ),
            default=None,
        )

    def annotate_first_category(self):
        from articles.models import ArticleCategory
        from dictionaries.models import Category
        article_category = ArticleCategory.objects.filter(article__pk=OuterRef('article_id'))
        info_message_category = Category.objects.filter(articles__info_messages__id=OuterRef('info_message_id'))
        return Case(
            When(
                article_id__isnull=False,
                then=Subquery(article_category.values('category_id')[:1])
            ),
            When(
                info_message_id__isnull=False,
                then=Subquery(info_message_category.values('id')[:1])
            ),
            default=None,
            output_field=models.IntegerField()
        )

    def get_for_approval(self):
        qs = self.need_approval().values(
            'info_message_id',
            'article_id',
        ).annotate(
            last_history_status_dt=self.__get_last_date(),
            common_status=self.__get_status(),
            type=self.__get_type(),
            plan_public_date=F('info_message__plan_public_date'),
            is_publish_immediately=F('info_message__is_publish_immediately'),
            name=self.__get_name(),
            first_category_id=self.annotate_first_category()
        ).order_by(
            F('last_history_status_dt').desc(nulls_last=True)
        )
        return qs.exclude(common_status='published')

    def get_for_approval_counts(self, user_id):
        params = {
            'user_id': user_id
        }
        with connection.cursor() as cursor:
            cursor.execute(FOR_APPROVAL_COUNTS, params)
            counts = dictfetchall(cursor)
        return counts

    def role_from_function(self):
        return self.filter(role=ApprovalRole.FROM_FUNCTION)

    def role_from_operation(self):
        return self.filter(role=ApprovalRole.FROM_OPERATION)

    def role_from_teach(self):
        return self.filter(role=ApprovalRole.FROM_TEACH)

    def role_approval_im(self):
        return self.filter(role=ApprovalRole.APPROVAL_IM)

    def role_fin_approval_im(self):
        return self.filter(role=ApprovalRole.FIN_APPROVAL_IM)

    def change_to_draft(self):
        self.update(
            status=ApprovalStatus.DRAFT,
            status_dt=tz_now(),
            comment=''
        )


class Approval(DateModelMixin, models.Model):
    role = models.CharField('Роль', max_length=30, choices=ApprovalRole.CHOICES)
    status = models.CharField('Статус', max_length=30, choices=ApprovalStatus.CHOICES, default=ApprovalStatus.DRAFT)
    comment = models.CharField('Комментарий от согласующего', max_length=2000, blank=True, default='')
    need_approval = models.BooleanField('Требуется согласование', default=False)

    info_message = models.ForeignKey(
        'info_messages.InfoMessage', verbose_name='Письмо', related_name='approvals',
        on_delete=models.CASCADE, blank=True, null=True)
    article = models.ForeignKey('articles.Article', verbose_name='Статья', related_name='approvals',
                                on_delete=models.CASCADE, blank=True, null=True)
    user = models.ForeignKey('users.User', verbose_name='Согласующий', related_name='approvals',
                             on_delete=models.CASCADE)
    author = models.ForeignKey('users.User', verbose_name='Автор', related_name='author_approvals',
                               on_delete=models.CASCADE)
    status_dt = models.DateTimeField('Дата, время статуса', blank=True, null=True)

    objects = ApprovalQuerySet.as_manager()

    class Meta:
        verbose_name = 'Согласование'
        verbose_name_plural = 'Согласования'
        unique_together = [
            ('role', 'info_message', 'user'),
            ('role', 'article', 'user'),
        ]

    def save(self, *args, **kwargs):
        old = Approval.objects.filter(pk=self.pk).first() if self.pk else None
        self.valid_foreign()
        self.set_status_dt(old)
        if self.info_message_id:
            self.need_approval = True
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        self.valid_foreign()

    def valid_foreign(self):

        foreign_list = [item for item in [self.info_message_id, self.article_id] if item]
        if not foreign_list:
            raise ValidationError('Не выбран ни один связующий объект')
        if len(foreign_list) > 1:
            raise ValidationError('Выбрано несколько связующих объектов')

        if self.info_message_id:
            if self.role not in ApprovalRole.IM_ITEMS:
                raise ValidationError('Выбрана не корректная роль')

        if self.article_id:
            if self.role not in ApprovalRole.ARTICLE_ITEMS:
                raise ValidationError('Выбрана не корректная роль')

    def get_type(self):
        if self.article_id:
            if self.article.is_project():
                return 'project'
            else:
                return 'article'
        elif self.info_message_id:
            return 'info_message'
        return 'Не известный тип'

    def get_type_name(self):
        if self.article_id:
            return f'Статья: {self.article_id}'
        elif self.info_message_id:
            return f'Информационное письмо: {self.info_message_id}'
        return 'Не известный тип'

    def set_status_dt(self, old: 'Approval'):
        if not old or self.status != old.status:
            self.status_dt = tz_now()

    def get_name(self):
        # Статья.Название
        if self.article_id:
            return self.article.title
        # ИП.Тема
        if self.info_message_id:
            return self.info_message.about

    def get_duration(self):
        if not self.info_message_id:
            return None
        return self.info_message.info_tasks.aggregate(sum=models.Sum('duration_minutes')).get('sum')

    def get_plan_public_date(self):
        if not self.info_message_id:
            return None
        return self.info_message.plan_public_date

    def get_is_publish_immediately(self):
        if not self.info_message_id:
            return None
        return self.info_message.is_publish_immediately

    def get_categories(self):
        if self.article_id:
            return self.article.categories.values_list('pk', flat=True)
        elif self.info_message_id:
            return self.info_message.categories.values_list('pk', flat=True)
        return []

    def create_history_status(self, comment='', create_user=None):
        if self.article_id:
            HistoryArticleStatus.objects.create(
                article_id=self.article_id,
                status=self.status,
                status_type=True,
                expert_id=self.user_id,
                create_user=create_user,
                comment=comment,
            )
        if self.info_message_id:
            HistoryInfoMessageStatus.objects.create(
                info_message_id=self.info_message_id,
                status=self.status,
                status_type=True,
                expert_id=self.user_id,
                create_user=create_user,
                comment=comment,
            )

    def agreed(self, request_user=None, comment='', event=False):
        self.status = ApprovalStatus.AGREED
        self.comment = comment
        self.save()
        self.create_history_status(create_user=request_user)
        if event:
            self.event_notification(ApprovalStatus.AGREED, request_user=request_user)

    def to_draft(self, request_user=None, comment=''):
        self.status = ApprovalStatus.DRAFT
        self.comment = comment
        self.save()
        self.create_history_status(create_user=request_user, comment=comment)
        self.event_notification(ApprovalStatus.ON_REVISION, request_user=request_user)

    def on_approval(self, comment=''):
        self.status = ApprovalStatus.ON_APPROVAL
        self.comment = comment
        self.save()

    def get_agreed_comment_msg(self, request_user):
        msg = 'Согласовано'
        if self.user.id != request_user.id:
            msg = f'Согласовано ({request_user.get_fio()})'
        return msg

    def make_im_agreed(self, request_user, comment=''):
        info_message = self.info_message
        if not info_message:
            return
        if self.is_role_fin_im():
            info_message.check_tasks_dates()
        self.agreed(request_user=request_user, event=True)
        info_message.create_comment(
            user=self.user, comment=self.get_agreed_comment_msg(request_user)
        )
        if comment:
            notification_comment = info_message.create_comment(
                self.user, comment=comment, is_system=False
            )
            self.create_notification(
                type=NotificationType.NEW_TASKS,
                category=NotificationCategory.INFO,
                chapter=NotificationChapter.APPROVAL,
                user=info_message.change_last_user,
                info_message_comment=notification_comment
            )

        # если еще есть другие не согласованные
        if Approval.objects.simple_not_agreed(info_message).exists():
            return info_message
        # если у фин. согласующего есть записи не "AGREED" или не "ON_APPROVAL", то установим "ON_APPROVAL"
        approvals = Approval.objects.other_fin_approvals(info_message)
        approvals_ids = list(approvals.values_list('id', flat=True))
        if approvals_ids:
            for approval in approvals:
                approval.on_approval()
            approvals = Approval.objects.filter(id__in=approvals_ids)
            approvals.create_im_history_status(create_user=request_user)
            approvals.make_notifications(
                type=NotificationType.NEW_TASKS,
                category=NotificationCategory.INFO,
                chapter=NotificationChapter.AWAIT_APPROVAL
            )
            approvals.make_email_notifications()

        # всё согласовано
        if not Approval.objects.filter(
                need_approval=True,
                info_message=info_message).exclude(status=ApprovalStatus.AGREED).exists():
            info_message.approve(self.user, request_user)
            # Проверяем возможность публикации
            if info_message.ready_to_publish_immediately():
                # Публикуем
                info_message.publish(self.user, request_user)
            # Остальные будут обработаны задачей по расписанию

        return info_message

    def make_im_on_revision(self, request_user, comment):
        info_message = self.info_message
        info_message.status = InfoMessageStatus.ON_REVISION
        info_message.save()
        info_message.create_comment(self.user)
        if comment:
            notification_comment = info_message.create_comment(
                self.user, is_system=False, comment=comment)
            self.create_notification(
                type=NotificationType.NEW_TASKS,
                category=NotificationCategory.INFO,
                chapter=NotificationChapter.AWAIT_REVISION,
                user=info_message.change_last_user,
                info_message_comment=notification_comment
            )
        info_message.create_history_status(create_user=request_user)
        another_approvals = Approval.objects.filter(
            Q(need_approval=True, info_message=info_message),
            ~Q(status=ApprovalStatus.DRAFT)
        )
        another_approvals_ids = list(another_approvals.values_list('id', flat=True))
        another_approvals.update(
            status=ApprovalStatus.DRAFT,
            comment='',
            status_dt=tz_now()
        )
        Approval.objects.filter(
            id__in=another_approvals_ids
        ).create_im_history_status(
            create_user=request_user
        )

    def make_article_agreed(self, request_user, comment=''):
        from articles.models import ArticleStatus
        article = self.article
        if not article:
            return
        self.agreed(request_user)
        article.create_comment(
            user=self.user, comment=self.get_agreed_comment_msg(request_user))
        if comment:
            notification_comment = article.create_comment(
                self.user, comment=comment, is_system=False
            )
            self.create_notification(
                type=NotificationType.NEW_TASKS,
                category=NotificationCategory.BASE,
                chapter=NotificationChapter.APPROVAL,
                user=article.change_last_user,
                article_comment=notification_comment
            )
        another_approvals = Approval.objects.filter(
            Q(need_approval=True, article=article),
            ~Q(status=ApprovalStatus.AGREED)
        )
        if not another_approvals.exists():
            article.status = ArticleStatus.PUBLISHED
            article.save()
            article.create_history_status(create_user=request_user)
            article.create_comment(user=request_user, comment='Статья согласована')
            article.create_comment(user=request_user)
        return article

    def make_article_on_revision(self, request_user, comment=''):
        article = self.article
        article.status = InfoMessageStatus.ON_REVISION
        article.save()
        article.create_comment(self.user)
        if comment:
            notification_comment = article.create_comment(
                self.user, comment=comment, is_system=False
            )
            from_operation = article.approvals.role_from_operation().first()
            if from_operation:
                self.create_notification(
                    type=NotificationType.NEW_TASKS,
                    category=NotificationCategory.BASE,
                    chapter=NotificationChapter.AWAIT_REVISION,
                    user=from_operation.user,
                    article_comment=notification_comment
                )

        article.create_history_status(create_user=request_user)
        another_approvals = Approval.objects.filter(
            Q(need_approval=True, article=article),
            ~Q(status=ApprovalStatus.DRAFT)
        )
        another_approvals_ids = list(another_approvals.values_list('id', flat=True))
        another_approvals.update(
            status=ApprovalStatus.DRAFT,
            comment='',
            status_dt=tz_now()
        )
        Approval.objects.filter(
            id__in=another_approvals_ids
        ).create_im_history_status(
            create_user=request_user
        )

    def create_notification(
            self,
            type,
            category,
            chapter,
            user=None,
            article_comment=None,
            info_message_comment=None
    ):

        Notification.objects.create(
            type=type,
            category=category,
            chapter=chapter,
            user=user or self.user,
            article=self.article,
            article_comment=article_comment,
            info_message_comment=info_message_comment,
            info_message=self.info_message,
            is_read=False
        )

    def is_role_fin_im(self):
        return self.role == ApprovalRole.FIN_APPROVAL_IM

    def valid_plan_public_date(self):
        info_message = self.info_message
        text_error = (
            "Плановая дата публикации информационного письма меньше текущей даты времени."
            " Измените  плановую дату в параметрах информационного письма и повторите попытку "
        )
        if not info_message:
            return
        has_other_fin_approvals = Approval.objects.filter(
            Q(need_approval=True, info_message=info_message, role=ApprovalRole.FIN_APPROVAL_IM),
            ~Q(status__in=[ApprovalStatus.AGREED]),
            ~Q(id=self.id)
        ).exists()
        if info_message.is_publish_immediately:
            return
        if self.is_role_fin_im and not has_other_fin_approvals:
            if not info_message.plan_public_date or info_message.plan_public_date <= tz_now():
                raise RestValidationError({"plan_public_date": text_error})

    def approval_link(self, action):
        action_list = ['agreed', 'on_revision']
        assert action in action_list
        host = settings.FRONT_HOST
        obj_type = 'infomessage'
        obj_id = self.info_message_id
        if self.article_id:
            obj_type = 'article'
            obj_id = self.article_id

        return f'{host}/onapproval/{obj_type}/{obj_id}/approvals/{self.id}/{action}'

    def get_email_template(self):
        html_template_email = get_template('approvals/notification_email.html')
        rendered_html = html_template_email.render(
            {
                'info_message': self.info_message,
                'article': self.article,
                'agreed_link': self.approval_link('agreed'),
                'on_revision_link': self.approval_link('on_revision'),
            }
        )
        return rendered_html

    def get_email_to(self):
        """Извлекает адреса эл.почты"""
        conf = DistributionConfiguration.get_solo()
        emails = [self.user.get_email()]
        if conf.debug:
            emails = conf.debug_emails

        return emails

    def get_email_attachments(self):
        """Извлекает вложения эл.почты"""
        attachments = []
        if self.info_message:
            self.info_message.save_pdf()
            attachments.append(
                self.info_message.pdf_file
            )
        return attachments

    def get_email_subject(self):
        return 'Инфоцентр согласование материалов'

    def make_email_notification(self):
        """Отправка уведомления на email."""
        template = self.get_email_template()
        msg = EmailSend(
            to=self.get_email_to(),
            subject=self.get_email_subject(),
            content_html=template,
            attachments=self.get_email_attachments()
        )
        msg.run()

    def event_notification(self, event, request_user):
        if self.info_message:
            self.info_message.email_event_notification(
                event, user=self.user, request_user=request_user)
        if self.article:
            self.article.email_event_notification(
                event, user=self.user, request_user=request_user)
