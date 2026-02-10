import re

from django.conf import settings
from django.db import models
from django.template.loader import get_template

from bug_reports.choices import PageBugReportTypes
from distributions.utils import EmailSend
from users.models import User
from utils.models import CreateModelMixin, NULLIFIED
from notifications.models import Notification
from notifications.choices import NotificationType, NotificationCategory, NotificationChapter


class PageBugReport(CreateModelMixin, models.Model):
    comment = models.TextField('Комментарий')
    url_page = models.CharField('Ссылка на страницу', max_length=100)
    url_image = models.CharField('Ссылка на изображение', max_length=200, default=None, blank=True, null=True)
    author = models.ForeignKey(User, verbose_name='Пользователь', related_name='page_bug_reports', on_delete=models.PROTECT)
    is_processed = models.BooleanField(default=False)
    article = models.ForeignKey(
        'articles.Article', verbose_name='Статья', related_name='page_bug_reports',
        on_delete=models.PROTECT, blank=True, null=True)
    info_message = models.ForeignKey(
        'info_messages.InfoMessage', verbose_name='Инфо письмо',
        related_name='page_bug_reports', on_delete=models.PROTECT, blank=True,
        null=True)
    type = models.CharField(
        'Типу ошибки', max_length=30, choices=PageBugReportTypes.CHOICES,
        default=PageBugReportTypes.CONTENT)
    article_comment = models.ForeignKey(
        'articles.ArticleComment', verbose_name='Комментарий в статье',
        related_name='bug_reports', **NULLIFIED, on_delete=models.SET_NULL)
    info_message_comment = models.ForeignKey(
        'info_messages.InfoMessageComment', verbose_name='Комментарий в инфо письме',
        related_name='bug_reports', **NULLIFIED, on_delete=models.SET_NULL)

    class Meta:
        verbose_name = 'Отчет об ошибке на странице'
        verbose_name_plural = 'Отчеты об ошибках на страницах'

    @property
    def get_url_page(self):
        url = self.url_page
        http_pattern = u'^https?://[^/]+/'
        endpoint_pattern = u'^/'
        if bool(re.search(http_pattern, url)):
            return url
        if bool(re.search(endpoint_pattern, url)):
            url = f'{settings.FRONT_HOST}{url}'
        else:
            url = f'{settings.FRONT_HOST}/{url}'
        return url

    def get_rendered_html(self, request_user):
        html_template_email = get_template('bug_reports/article_template.html')
        if self.info_message:
            html_template_email = get_template('bug_reports/im_template.html')
        rendered_html = html_template_email.render(
            {
                'info_message': self.info_message,
                'article': self.article,
                'bug_report': self,
                'host': settings.FRONT_HOST,
                'request_user': request_user
            }
        )
        return rendered_html

    def _send_mail(self, request_user):
        """
        Отправка письма с ошибкой
        """
        from config.models import DistributionConfiguration
        config = DistributionConfiguration.get_solo()
        if self.info_message:
            users = [self.info_message.author]
        else:
            users = [approval.user for approval in self.article.approvals.role_from_operation()]

        if settings.EMAIL_2_HOST:
            if config.debug:
                email_to = config.debug_emails
            else:
                email_to = [user.get_email() for user in users]
            msg = EmailSend(
                subject='Сообщения об ошибках по моим статьям и ИП',
                to=email_to,
                content_html=self.get_rendered_html(request_user),
            )
            msg.run()

    def get_notification_chapter(self):
        assert (self.info_message_id or self.article_id), 'Article or Info ID required!'
        chapter = NotificationChapter.INFO_BUG
        if self.article_id is not None:
            chapter = NotificationChapter.ARTICLE_BUG
        return chapter

    def make_notifications(self):

        users = list(User.objects.get_super_admins().values_list('id', flat=True))
        if self.article_id:
            approval_users_ids = list(self.article.approvals.all().values_list('user_id', flat=True))
            users.extend(approval_users_ids)
        if self.info_message_id:
            approval_users_ids = list(self.info_message.approvals.all().values_list('user_id', flat=True))
            users.extend(approval_users_ids)
            users.append(self.info_message.author_id)
            users.append(self.info_message.initiator_id)

        Notification.objects.bulk_create(
            [
                Notification(
                    type=NotificationType.NEW_TASKS,
                    category=NotificationCategory.BUG,
                    chapter=self.get_notification_chapter(),
                    user_id=user_id,
                    article_id=self.article_id,
                    info_message_id=self.info_message_id,
                    is_read=False,
                    page_bug_report_id=self.id
                ) for user_id in set(users) if user_id is not None
            ]
        )

    def create_comment(self, user):
        comment = f'Сообщение об ошибке: {self.comment}'
        if self.article_id:
            self.article_comment = self.article.create_comment(
                user, is_admin_chat=False, is_system=True, comment=comment)
        if self.info_message_id:
            self.info_message_comment = self.info_message.create_comment(
                user, is_admin_chat=False, is_system=True, comment=comment
            )
        self.save()
