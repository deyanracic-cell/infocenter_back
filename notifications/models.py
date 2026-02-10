from django.db import models

from notifications.choices import NotificationType, NotificationChapter, NotificationCategory
from users.models import User
from utils.models import CreateModelMixin, NULLIFIED


class NotificationQuerySet(models.QuerySet):

    def notify_about_comment(self, instance, request_user_id):
        from articles.models import ArticleComment
        users = set()
        super_admin_ids = list(User.objects.get_super_admins().values_list('id', flat=True))
        initiator_id = None
        if not instance:
            return

        params = dict(
            type=NotificationType.NEW_MESSAGES,
        )
        if isinstance(instance, ArticleComment):
            params.update(
                dict(
                    article_id=instance.article_id,
                    article_comment_id=instance.pk,
                    category=NotificationCategory.BASE,
                )
            )
            change_last_user_id = instance.article.change_last_user.id
            author_id = instance.article.author_id
            approval_users_ids = list(
                instance.article.approvals.values_list('user_id', flat=True)
            )
        else:
            params.update(
                dict(
                    info_message_id=instance.info_message_id,
                    info_message_comment_id=instance.pk,
                    category=NotificationCategory.INFO,
                ))
            change_last_user_id = instance.info_message.change_last_user.id
            author_id = instance.info_message.author_id
            approval_users_ids = list(
                instance.info_message.approvals.values_list('user_id', flat=True)
            )
            approval_users_ids.append(instance.info_message.initiator_id)
            initiator_id = instance.info_message.initiator_id

        if instance.is_admin_chat and instance.parent_id and instance.comment:
            # Ответ на сообщение в чате администратор
            # (is_admin_chat: true  / parent: 45 , comment: “комментарий“)
            params.update(dict(
                type=NotificationType.NEW_TASKS,
                chapter=NotificationChapter.NEW_ANSWER_ADMIN_CHAT
            ))
            users.add(instance.parent.user_id)
        elif instance.is_admin_chat and not instance.parent_id and instance.comment:
            # Новое сообщение в чате администратор
            # (is_admin_chat: true  / parent: null , comment: “комментарий“)
            params.update(dict(
                type=NotificationType.NEW_TASKS,
                chapter=NotificationChapter.NEW_MSG_ADMIN_CHAT
            ))
            # последний редактор статьи
            users.add(change_last_user_id)
            # автор статьи или ИП
            users.add(author_id)
            # все согласующие
            users.update(approval_users_ids)
        elif instance.parent_id and instance.comment:
            # Ответ на сообщения
            # (parent: 45 , comment: “комментарий“)
            params.update(dict(
                chapter=NotificationChapter.NEW_ANSWER
            ))
            users.add(instance.parent.user_id)
            # все супер админы
            users.update(super_admin_ids)
            # все согласующие
            users.update(approval_users_ids)
            # автор статьи или ИП
            users.add(author_id)
            # инициатор ИП (только для ИП)
            if initiator_id:
                users.add(initiator_id)
        elif not instance.parent_id and instance.comment:
            # Новый комментарий от пользователей в статьях
            params.update(dict(
                chapter=NotificationChapter.NEW_COMMENT
            ))
            # последний редактор статьи
            users.add(change_last_user_id)
            # все согласующие
            users.update(approval_users_ids)
            # все супер админы
            users.update(super_admin_ids)
            # автор статьи или ИП
            users.add(author_id)
            # инициатор ИП (только для ИП)
            if initiator_id:
                users.add(initiator_id)

        else:
            # в других случаях вызов игнорируем
            return
        # Исключаем отправку уведомления самому себе
        if request_user_id in users:
            users.remove(request_user_id)
        self.bulk_create(
            [
                Notification(
                    user_id=user_id,
                    **params
                ) for user_id in users
            ]
        )

    def set_as_read(self):
        return self.update(is_read=True)

    def new_only(self):
        return self.filter(is_read=False)

    def not_approval(self):
        return self.exclude(
            models.Q(chapter=NotificationChapter.AWAIT_APPROVAL) |
            models.Q(chapter=NotificationChapter.APPROVAL)
        )

    def notify_about_actualization(self, article):
        super_admin_ids = list(User.objects.get_super_admins().values_list('id', flat=True))
        approval_users_ids = list(
            article.approvals.values_list('user_id', flat=True)
        )
        users = set()
        params = dict(
            type=NotificationType.NEW_TASKS,
            category=NotificationCategory.BASE,
            chapter=NotificationChapter.BASE_ON_ACTUALIZATION,
            is_read=False,
            article_id=article.id,
            article_comment_id=None,
            info_message_id=None,
            info_message_comment_id=None,
            page_bug_report=None
        )
        users.update(super_admin_ids)
        users.update(approval_users_ids)
        self.bulk_create(
            [
                Notification(
                    user_id=user_id,
                    **params
                ) for user_id in users
            ]
        )


class Notification(CreateModelMixin, models.Model):
    type = models.CharField('Тип', max_length=30, choices=NotificationType.CHOICES)
    category = models.CharField('Категория', max_length=30, choices=NotificationCategory.CHOICES)
    chapter = models.CharField('Раздел', max_length=30, choices=NotificationChapter.CHOICES)
    user = models.ForeignKey('users.User', verbose_name='Пользователь', related_name='notifications', on_delete=models.CASCADE)
    article = models.ForeignKey('articles.Article', verbose_name='Статья', related_name='notifications', on_delete=models.SET_NULL, blank=True, null=True)
    info_message = models.ForeignKey('info_messages.InfoMessage', verbose_name='Инфописьмо', related_name='notifications', on_delete=models.SET_NULL, blank=True, null=True)
    article_comment = models.ForeignKey('articles.ArticleComment', verbose_name='Комментарий статьи', related_name='notifications', on_delete=models.SET_NULL, blank=True, null=True)
    info_message_comment = models.ForeignKey('info_messages.InfoMessageComment', verbose_name='Комментарий инфописьма', related_name='notifications', on_delete=models.SET_NULL, blank=True, null=True)
    is_read = models.BooleanField('Прочитано', default=False)
    page_bug_report = models.ForeignKey('bug_reports.PageBugReport', verbose_name='Отчет об ошибке на странице', **NULLIFIED, on_delete=models.SET_NULL)

    objects = NotificationQuerySet.as_manager()

    class Meta:
        verbose_name_plural = 'Уведомления'
        verbose_name = 'Уведомление'

    def __str__(self):
        return f'{self.user_id}:{self.get_chapter_display()}'

    @property
    def article_name(self):
        return self.article.title if self.article_id else None

    @property
    def info_message_name(self):
        return self.info_message.about if self.info_message_id else None

    @property
    def get_info_message_comment(self):
        return self.info_message_comment.comment if self.info_message_comment_id else None

    @property
    def get_article_comment(self):
        return self.article_comment.comment if self.article_comment_id else None
