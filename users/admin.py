from django.contrib import admin
from django.contrib import messages
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from rest_framework.authtoken.admin import TokenAdmin

from users.models import User, SubUser, UserEnterpriseStruct


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'fio', 'email', 'get_fio', 'phone', 'role', 'is_active')
    search_fields = ('username', 'fio', 'email', 'leader__fio')
    list_per_page = 25
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        (_('Personal info'), {'fields': ('fio', 'email', 'phone', 'role', 'leader', 'photo')}),
        (_('Permissions'), {
            'fields': (
                'is_active', 'is_staff', 'is_superuser', 'groups',
                'user_permissions', 'distribution_channel_codes',

            ),
        }),
        ('Настройки подписок', {
            'fields': ('subscribe_info_message', 'edit_subscribe_info_message', 'subscribe_bz')
        }
         ),
        (_('Important dates'), {'fields': ('last_login', 'date_joined')}),
    )
    raw_id_fields = ('leader', )
    list_display_links = ('username', 'fio')
    list_filter = ('role', 'is_active', )
    actions = ['update_default_values']

    @admin.action(description='Обновить у пользователей параметры по умолчанию')
    def update_default_values(self, request, queryset):
        updated = queryset.count()
        queryset.set_subscribe_from_postgroup()
        self.message_user(request, ngettext(
            '%d user was successfully updated.',
            '%d users were successfully updated.',
            updated,
        ) % updated, messages.SUCCESS)


@admin.register(SubUser)
class SubUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'sub')
    search_fields = ('user__username', 'sub__username',)
    raw_id_fields = ('user', 'sub')


@admin.register(UserEnterpriseStruct)
class UseEnterpriseStructAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'enterprise_struct', 'type')
    search_fields = ('user__username', 'enterprise_struct__name',)
    list_filter = ('type', 'enterprise_struct__type')
    raw_id_fields = ('user', 'enterprise_struct',)
    list_select_related = ('user', 'enterprise_struct',)


TokenAdmin.raw_id_fields = ['user']
