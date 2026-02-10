from django.db import models

from articles.choices import ArticleStatus
from info_messages.choices import InfoMessageStatus
from users.models import User
from utils.models import CreateModelMixin


class HistoryArticleStatus(CreateModelMixin, models.Model):
    status = models.CharField('Статус', max_length=30, choices=ArticleStatus.CHOICES)
    comment = models.CharField('Комментарий', max_length=2000, blank=True, null=True)

    status_type = models.BooleanField('Тип статуса', default=False)

    article = models.ForeignKey(
        'articles.Article', verbose_name='Статья', related_name='history_status', on_delete=models.CASCADE
    )
    expert = models.ForeignKey(
        User, verbose_name='Эксперт', related_name='history_article_status',
        on_delete=models.PROTECT, blank=True, null=True
    )
    create_user = models.ForeignKey(
        User, verbose_name='Инициатор', related_name='creators_history_article_status',
        on_delete=models.PROTECT, blank=True, null=True, default=None
    )

    class Meta:
        verbose_name = 'Изменение статуса статьи'
        verbose_name_plural = 'Изменения статусов статей'


class HistoryInfoMessageStatus(CreateModelMixin, models.Model):
    status = models.CharField('Статус', max_length=30, choices=InfoMessageStatus.CHOICES)
    comment = models.CharField('Комментарий', max_length=2000)

    status_type = models.BooleanField('Тип статуса', default=False)

    info_message = models.ForeignKey(
        'info_messages.InfoMessage', verbose_name='Письмо', related_name='history_status', on_delete=models.CASCADE
    )
    expert = models.ForeignKey(
        User, verbose_name='Эксперт', related_name='history_info_message_status',
        on_delete=models.PROTECT, blank=True, null=True
    )
    create_user = models.ForeignKey(
        User, verbose_name='Инициатор', related_name='creators_history_info_message_status',
        on_delete=models.PROTECT, blank=True, null=True, default=None
    )

    class Meta:
        verbose_name = 'Изменение статуса инфописьма'
        verbose_name_plural = 'Изменения статусов инфописем'
