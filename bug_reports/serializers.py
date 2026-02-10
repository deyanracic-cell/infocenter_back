from django.db import transaction
from rest_framework import serializers

from articles.models import Article
from bug_reports import tasks
from bug_reports.choices import PageBugReportTypes
from bug_reports.models import PageBugReport
from info_messages.models import InfoMessage
from users.models import User
from utils.serializers import get_write_only_extra


class PageBugReportCreateSerializer(serializers.ModelSerializer):
    info_message_id = serializers.PrimaryKeyRelatedField(
        queryset=InfoMessage.objects.all(), write_only=True, source="info_message", allow_null=True)
    article_id = serializers.PrimaryKeyRelatedField(
        queryset=Article.objects.all(), write_only=True, source="article", allow_null=True)

    class Meta:
        model = PageBugReport
        fields = (
            'id',
            'comment',
            'url_page',
            'url_image',
            'info_message_id',
            'article_id',
            'type'
        )
        extra_kwargs = get_write_only_extra(fields)

    def validate(self, attrs):
        attrs.update({"author": self.context['request'].user})
        return super().validate(attrs)

    @transaction.atomic()
    def create(self, validated_data):
        bug_report = super().create(validated_data)
        user = self.context['request'].user
        bug_report.create_comment(user)
        if bug_report.type != PageBugReportTypes.ANOTHER:
            # создать новое уведомление об ошибке
            bug_report.make_notifications()
        transaction.on_commit(lambda: tasks.send_report_to_email.delay(bug_report.id, user.id))
        return bug_report


class BugReportAuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id',
            'fio',
            'username',
            'email'
        ]


class BugReportArticleSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='title')
    author = BugReportAuthorSerializer()

    class Meta:
        model = Article
        fields = [
            'id',
            'name',
            'author'
        ]


class BugReportInfoMessageSerializer(serializers.ModelSerializer):
    author = BugReportAuthorSerializer()
    name = serializers.CharField(source='about')

    class Meta:
        model = InfoMessage
        fields = [
            'id',
            'name',
            'author'
        ]


class PageBugReportSerializer(serializers.ModelSerializer):
    info_message = BugReportInfoMessageSerializer()
    article = BugReportArticleSerializer(read_only=True)
    author = BugReportAuthorSerializer(read_only=True)

    class Meta:
        model = PageBugReport
        fields = (
            'id',
            'comment',
            'url_page',
            'url_image',
            'type',
            'info_message',
            'article',
            'author',
            'create_dt',
            'is_processed',
            'article_comment_id',
            'info_message_comment_id'
        )


class PageBugReportShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageBugReport
        fields = (
            'id',
            'comment',
        )
