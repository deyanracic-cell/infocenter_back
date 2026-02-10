from django.contrib import admin
from django.contrib.admin import TabularInline
from solo.admin import SingletonModelAdmin

from config.models import DistributionConfiguration, AsuzConfiguration

admin.site.register(AsuzConfiguration, SingletonModelAdmin)


class InfoMessageCategoriesInline(TabularInline):
    raw_id_fields = ('enterprisestructure', )
    model = DistributionConfiguration.exception_enterprise_structures.through
    extra = 0
    verbose_name_plural = (
        'Исключаемые структурные единицы - "Исключать из рассылки '
        'пользователей привязанных к орг.структурам если ИП  с типом '
        '"Регионально""'
    )


@admin.register(DistributionConfiguration)
class DistributionConfigurationAdmin(SingletonModelAdmin):
    inlines = [InfoMessageCategoriesInline]
    fieldsets = (
        (None, {'fields': ('batch_size', 'debug', 'debug_emails')}),
    )
