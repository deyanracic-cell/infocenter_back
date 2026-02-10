from rest_framework.generics import CreateAPIView
from storage.models import FileStorage
from storage.serializers import FileStorageSerializer


class FileStorageView(CreateAPIView):
    """Принимает объект файла, сохраняет его в s3 и возвращает ссылку на него."""
    serializer_class = FileStorageSerializer
    queryset = FileStorage.objects.all()
