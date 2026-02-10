from django.db import models
from utils.models import DateModelMixin, NULLIFIED
from security.choices import EventType, EventStatus


class EventQuerySet(models.QuerySet):
    """Queryset for Event model."""

    def register_event(self, type_event, user, ip=None, source_id=None, source_name=None):
        self.create(
            type=type_event,
            user=user,
            ip_address=ip,
            source_id=source_id,
            source_name=source_name
        )


class Events(DateModelMixin):
    type = models.CharField('Тип события', max_length=255, choices=EventType.CHOICES, default=EventType.NOT_IDENTIFIED)
    status = models.CharField('Статус', max_length=255, choices=EventStatus.CHOICES, default=EventStatus.SUCCESS)
    ip_address = models.GenericIPAddressField(
        'IP Адрес', help_text='IP адрес источника события', **NULLIFIED)
    user = models.ForeignKey(
        'users.User', verbose_name='Пользователь', related_name='events', on_delete=models.CASCADE, **NULLIFIED)
    source_name = models.CharField('Наименование источника события', max_length=255, **NULLIFIED)
    source_id = models.CharField('Идентификатор источника события', max_length=255, **NULLIFIED)

    objects = EventQuerySet.as_manager()

    class Meta:
        verbose_name = 'Событие'
        verbose_name_plural = 'События'
        ordering = ('-create_dt', )

    @classmethod
    def register_user_export_event(cls, request):
        cls.objects.register_event(
            EventType.DATA_EXPORT,
            request.user,
            cls.get_client_ip(request),
            source_id=None,
            source_name='Экспорт списка пользователей в Excel'
        )

    @classmethod
    def get_client_ip(cls, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
