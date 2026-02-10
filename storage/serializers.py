from rest_framework import serializers
from storage.models import FileStorage


class FileStorageSerializer(serializers.ModelSerializer):
    name = serializers.CharField()
    file = serializers.FileField(write_only=True)
    url = serializers.URLField(read_only=True)
    proxy_url = serializers.URLField(read_only=True)
    path = serializers.CharField(read_only=True)
    format = serializers.CharField(read_only=True)

    class Meta:
        model = FileStorage
        fields = [
            'guid',
            'name',
            'file',
            'description',
            'url',
            'proxy_url',
            'path',
            'size',
            'format'
        ]
