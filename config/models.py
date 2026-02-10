from django.db import models
from django_jsonform.models.fields import ArrayField
from solo.models import SingletonModel

from sap_hr.models import EnterpriseStructure


class DistributionConfiguration(SingletonModel):
    batch_size = models.IntegerField('Размер партии получателей', default=200)
    debug = models.BooleanField('Отладка', default=True)
    debug_emails = ArrayField(
        verbose_name='Отладочные адреса рассылки', base_field=models.EmailField(), blank=True, null=True)
    exception_enterprise_structures = models.ManyToManyField(
        EnterpriseStructure,
        verbose_name="Исключаемые структурные единицы",
        related_name='distribution_conf',
        help_text="Исключать из рассылки пользователей привязанных к орг.структурам если ИП с типом 'Регионально'"
    )

    def __str__(self):
        return "Конфигурация службы рассылок"

    class Meta:
        verbose_name = "Конфигурация службы рассылок"


class AsuzConfiguration(SingletonModel):
    is_active = models.BooleanField('Активация функционала', default=False)
    status_report_emails = ArrayField(
        verbose_name='Адреса для уведомления', base_field=models.EmailField(),
        blank=True, null=True,
        help_text="В случае ошибок на данные адреса отправляется отчет"
    )

    def __str__(self):
        return "Конфигурация АСУЗ"

    class Meta:
        verbose_name = "Конфигурация АСУЗ"
