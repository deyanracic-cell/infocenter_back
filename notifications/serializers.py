from rest_framework import serializers

from bug_reports.serializers import PageBugReportShortSerializer
from notifications.models import Notification


class NotificationListSerializer(serializers.ModelSerializer):
    info_message_number = serializers.CharField()
    info_message_name = serializers.CharField()
    article_name = serializers.CharField()
    article_comment = serializers.CharField(source='get_article_comment')
    info_message_comment = serializers.CharField(source='get_info_message_comment')
    page_bug_report = PageBugReportShortSerializer()

    class Meta:
        model = Notification
        fields = (
            'id',
            'type',
            'category',
            'chapter',
            'is_read',
            'create_dt',

            'article_id',
            'article_comment_id',
            'article_name',
            'article_comment',

            'info_message_id',
            'info_message_comment_id',
            'info_message_number',
            'info_message_name',
            'info_message_comment',
            'get_type_display',
            'get_category_display',
            'get_chapter_display',
            'page_bug_report',
        )


class NotificationSetReadSerializer(serializers.Serializer):
    ids = serializers.ListSerializer(child=serializers.IntegerField())


class NotificationSetReadAllTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            'type'
        ]
