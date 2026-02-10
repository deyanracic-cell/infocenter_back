
from rest_framework import serializers

from temp_storage.models import S3File, Draft
from users.serializers import CommonUserSerializer


class S3FileSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = S3File
        fields = (
            'id',
            'url',
            'name',
            'format',
            'size',
            'about',
        )


class S3Serializer(serializers.Serializer):
    client_method = serializers.ChoiceField(choices=('get_object', 'put_object',))
    key = serializers.CharField()
    content_type = serializers.CharField(required=False)


class DraftSerializer(serializers.ModelSerializer):
    json = serializers.JSONField()
    object_type_display = serializers.CharField(source='get_object_type_display', read_only=True)
    author = CommonUserSerializer(read_only=True)

    class Meta:
        model = Draft
        fields = [
            'id',
            'create_dt',
            'change_dt',
            'object_type',
            'object_type_display',
            'object_id',
            'json',
            'author'
        ]

    def get_request_user(self):
        return self.context['request'].user

    def validate(self, attrs):
        attrs.update({"author": self.get_request_user()})
        return super().validate(attrs)
