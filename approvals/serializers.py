from rest_framework import serializers
from django.utils.timezone import now as tz_now
from approvals.models import Approval
from articles.choices import ArticleStatus
from info_messages.choices import InfoMessageStatus
from rest_framework.exceptions import ValidationError


class ApprovalListSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='get_name')
    duration = serializers.CharField(source='get_duration')
    type = serializers.CharField(source='get_type')
    plan_public_date = serializers.DateTimeField(source='get_plan_public_date')
    is_publish_immediately = serializers.BooleanField(source='get_is_publish_immediately', allow_null=True)
    categories = serializers.ListField(source='get_categories', child=serializers.IntegerField())

    class Meta:
        model = Approval
        fields = (
            'id',
            'status_dt',
            'role',
            'get_role_display',
            'status',
            'get_status_display',
            'comment',
            'need_approval',
            'info_message_id',
            'article_id',

            'categories',
            'name',
            'duration',
            'type',
            'plan_public_date',
            'is_publish_immediately',
        )


class ApprovalAgreedSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False)
    plan_public_date = serializers.DateTimeField(required=False)
    is_publish_immediately = serializers.BooleanField(required=False)

    def validate(self, data):
        is_publish_immediately = data.get('is_publish_immediately', False)
        plan_public_date = data.get('plan_public_date')
        if plan_public_date and not is_publish_immediately:
            if plan_public_date <= tz_now():
                text_error = (
                    "Плановая дата публикации информационного письма меньше текущей даты времени."
                    " Измените  плановую дату в параметрах информационного письма и повторите попытку "
                )
                raise ValidationError({"plan_public_date": text_error})
        return data


class ForApprovalSerializer(serializers.Serializer):
    last_history_status_dt = serializers.DateTimeField(read_only=True)
    status = serializers.CharField(read_only=True, source='common_status')
    get_status_display = serializers.SerializerMethodField(read_only=True, method_name='status_display')
    info_message_id = serializers.IntegerField(read_only=True)
    article_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    type = serializers.CharField(read_only=True)
    plan_public_date = serializers.DateTimeField(read_only=True)
    is_publish_immediately = serializers.BooleanField(read_only=True)
    first_category_id = serializers.IntegerField()

    def status_display(self, obj):
        status = obj.get('common_status')
        if obj.get('info_message_id'):
            choices_dict = dict(InfoMessageStatus.CHOICES)
        else:
            choices_dict = dict(ArticleStatus.CHOICES)
        return choices_dict.get(status)
