import uuid

from django.core.files.base import ContentFile
from django.db import models

from distributions.utils import proxy_adapter, get_path_from_url
from utils.models import CreateModelMixin
from utils.utils import file_path


class FileStorage(CreateModelMixin):
    guid = models.UUIDField(editable=False, db_index=True, unique=True, default=uuid.uuid4)
    name = models.CharField(max_length=200, blank=True, null=True, default=None)
    file = models.FileField('Файл', max_length=200, upload_to=file_path)
    description = models.CharField(max_length=200, blank=True, null=True, default=None)

    class Meta:
        verbose_name = 'Файл'
        verbose_name_plural = 'Файлы'

    def save(self, *args, **kwargs):
        """Форматирование имени файла, если передан формат"""
        self.name, *_fmt = self.name.split('.')
        super().save(*args, **kwargs)

    def url(self):
        return self.file.url

    def size(self):
        return self.file.size

    def path(self):
        return get_path_from_url(self.file.url)

    def proxy_url(self):
        return proxy_adapter(self.file.url)

    def format(self):
        return self.file.url.split('.')[-1]

    @classmethod
    def create_from_bytes(cls, data, file_name, description=None):
        file_data = ContentFile(data)
        image = FileStorage.objects.create(name=file_name, description=description)
        image.file.save(file_name, file_data)
        return image
