import boto3
from botocore.config import Config
from django.conf import settings
from rest_framework.exceptions import APIException
from rest_framework.generics import RetrieveUpdateDestroyAPIView, ListCreateAPIView
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from temp_storage.filters import DraftFilter
from temp_storage.models import Draft
from temp_storage.serializers import S3Serializer, DraftSerializer


class S3UrlViewSet(GenericViewSet):
    serializer_class = S3Serializer

    def post(self, request, *args, **kwargs):
        """
        Получение предписанной ссылки
        """
        if not settings.AWS_BUCKET_NAME:
            raise APIException('На сервере не доступны предписанные ссылки')

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        client_method = serializer.validated_data['client_method']
        params = {
            'Bucket': settings.AWS_BUCKET_NAME,
            'Key': serializer.validated_data['key'],
        }
        if 'content_type' in serializer.validated_data:
            params['ContentType'] = serializer.validated_data['content_type']
        return Response(dict(url=self.get_presigned_url(client_method, params)))

    def get_presigned_url(self, client_method, params):
        return boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name='eu-north-1',
            config=Config(signature_version='s3v4'),
            endpoint_url=settings.AWS_ENDPOINT,
        ).generate_presigned_url(ClientMethod=client_method, Params=params, ExpiresIn=3600)


class DraftListCreateView(ListCreateAPIView):
    """Черновик не проверенных форм список/создание."""
    serializer_class = DraftSerializer
    queryset = Draft.objects.all()
    filterset_class = DraftFilter


class DraftRUDView(RetrieveUpdateDestroyAPIView):
    """Черновик не проверенных форм (RUD)."""
    serializer_class = DraftSerializer
    queryset = Draft.objects.all()
