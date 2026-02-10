from rest_framework import serializers

from info_messages.models import InfoMessage
from info_messages.serializers import InfoMessageTitleListSerializer
from periodicals.models import PeriodicInfoMessages
from users.serializers import ShortUserSerializer


class InfoMessagePeriodicalsListSerializer(serializers.ModelSerializer):
    """Список расписаний циклических писем."""
    about = serializers.CharField()
    schedule_title = serializers.CharField()
    author = ShortUserSerializer(read_only=True)
    enabled = serializers.BooleanField(source='periodic_task.enabled')
    last_run_at = serializers.DateTimeField(source='periodic_task.last_run_at')

    class Meta:
        model = PeriodicInfoMessages
        fields = [
            'id',
            'about',
            'schedule_title',
            'author',
            'enabled',
            'last_run_at'
        ]


class InfoMessagePeriodicalsDetailSerializer(InfoMessagePeriodicalsListSerializer):
    """Детальное описание расписаний циклических писем."""
    crontab = serializers.CharField(source='get_str_schedule')
    enabled = serializers.BooleanField(source='periodic_task.enabled')
    start_dt = serializers.CharField(source='periodic_task.start_time')
    end_dt = serializers.CharField(source='periodic_task.expires')
    info_message = InfoMessageTitleListSerializer(read_only=True)

    class Meta:
        model = PeriodicInfoMessages
        fields = [
            'id',
            'schedule_title',
            'crontab',
            'enabled',
            'start_dt',
            'end_dt',
            'author',
            'info_message'
        ]


class InfoMessagePeriodicalsCreateEditSerializer(serializers.ModelSerializer):
    """Создание/изменение расписаний циклических писем."""
    schedule_title = serializers.CharField(write_only=True)
    info_message_id = serializers.PrimaryKeyRelatedField(
        source='info_message', queryset=InfoMessage.objects.all(), write_only=True
    )
    enabled = serializers.BooleanField(write_only=True)
    start_dt = serializers.DateTimeField(write_only=True, allow_null=True, default=None)
    end_dt = serializers.DateTimeField(write_only=True, allow_null=True, default=None)
    crontab = serializers.CharField(write_only=True)
    author = ShortUserSerializer(read_only=True)
    info_message = InfoMessageTitleListSerializer(read_only=True)

    class Meta:
        model = PeriodicInfoMessages
        fields = [
            'id',
            'info_message_id',
            'schedule_title',
            'enabled',
            'start_dt',
            'end_dt',
            'crontab',
            'author',
            'info_message'
        ]

    def create(self, validated_data):
        instance = PeriodicInfoMessages.objects.make(
            author=self.context['request'].user,
            **validated_data
        )
        return instance

    def update(self, instance, validated_data):
        instance = instance.change(
            author=self.context['request'].user,
            **validated_data
        )
        return instance

    def to_representation(self, instance):
        self.fields['schedule_title'] = serializers.CharField()
        self.fields['enabled'] = serializers.BooleanField(source='periodic_task.enabled')
        self.fields['start_dt'] = serializers.DateTimeField(source='periodic_task.start_time')
        self.fields['end_dt'] = serializers.DateTimeField(source='periodic_task.expires')
        self.fields['crontab'] = serializers.CharField(source='get_str_schedule')
        obj = super().to_representation(instance)
        return obj
