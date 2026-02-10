from django.db import models

from temp_storage.choices import DraftType
from utils.models import DateModelMixin, NULLIFIED


class S3File(models.Model):
    url = models.CharField('Ссылка на файл', max_length=1000)
    name = models.CharField('Название', max_length=200)
    format = models.CharField('Формат файла', max_length=15)
    size = models.PositiveIntegerField('Размер файла в байтах')
    about = models.TextField('Описание', blank=True, null=True)

    class Meta:
        verbose_name = 'Файл S3'
        verbose_name_plural = 'Файлы S3'


class Draft(DateModelMixin):
    """Модель для сохранения черновиков не проверенных форм."""
    json = models.JSONField('JSON')
    object_type = models.CharField('Тип объекта', choices=DraftType.CHOICES, max_length=50)
    object_id = models.BigIntegerField('ИД объекта', **NULLIFIED)
    author = models.ForeignKey('users.User', verbose_name='Автор', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Черновик'
        verbose_name_plural = 'Черновики'

    def __str__(self):
        return f"Draft: {self.id}"
