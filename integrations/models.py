from django.db import models

from utils.models import CreateModelMixin


class StreamType:
    LEADER = 'leader'

    ITEMS = [
        LEADER,
    ]

    CHOICES = (
        (LEADER, 'Руководители'),
    )


class Stream(CreateModelMixin):
    send_code = models.CharField('Код выгрузки', db_index=True, max_length=15)
    stream_type = models.CharField('Тип потока', choices=StreamType.CHOICES, max_length=20)
    json = models.JSONField('JSON')
    is_done = models.BooleanField('Выполнено', default=False)
    is_control = models.BooleanField('Контрольный файл', default=False)

    class Meta:
        verbose_name = 'Поток'
        verbose_name_plural = 'Потоки'


class SecondaryStream(CreateModelMixin):
    request_dt = models.DateTimeField('Дата запроса', help_text='Начальная дата запрашиваемого периода')
    json = models.JSONField('JSON')
    is_done = models.BooleanField('Выполнено', default=False)

    class Meta:
        verbose_name = 'Второстепенный поток'
        verbose_name_plural = 'Второстепенные потоки'
