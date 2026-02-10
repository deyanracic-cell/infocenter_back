from django.contrib import admin
from django.contrib import messages

from .models import Post, Store, Node, Leader, SaleChannel, PostGroup, EnterpriseStructure


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'get_staff_group_name', 'is_default_post')
    list_select_related = ('staff_group', )
    readonly_fields = ('is_default_post', )
    search_fields = ('name', 'staff_group__name', )
    list_filter = ('staff_group', 'is_default_post')

    def get_staff_group_name(self, obj):
        return obj.staff_group.name if obj.staff_group else '-'
    get_staff_group_name.short_description = 'Группа должности'
    get_staff_group_name.admin_order_field = 'staff_group__name'


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'store_code',
        'store_name',
        'network_code',
        'cfo_code',
        'store_status',
        'distribution_channel_code',
        'node_path',
    )
    search_fields = (
        'store_code',
        'store_name',
        'cfo_code',
        'network_code',
        'store_status',
        'distribution_channel_code',
    )
    list_filter = (
        'network_code',
        'store_status',
        'distribution_channel_code',
    )
    list_per_page = 20


@admin.register(Node)
class NodeAdmin(admin.ModelAdmin):
    list_display = ('id', 'node_type', 'mdm_code', 'sap_code', 'name', 'path', 'is_active')
    search_fields = ('mdm_code', 'name')
    list_filter = ('node_type', 'is_active')
    list_per_page = 20


@admin.register(Leader)
class LeaderAdmin(admin.ModelAdmin):
    list_display = ('tn', 'main_tn', 'leader_type', 'fio', 'user_login', 'from_ad')
    search_fields = ('tn', 'main_tn', 'fio', 'user_login')
    list_filter = ('leader_type', 'from_ad')
    list_per_page = 20
    actions = ['update_from_ad']

    @admin.action(description='Подтянуть из AD')
    def update_from_ad(self, request, queryset):
        success_count = 0
        for obj in queryset:
            obj.update_from_ad()
            if obj.from_ad:
                success_count += 1

        self.message_user(
            request,
            f'Данные успешно получены и обновлены для {success_count} записей.',
            messages.SUCCESS
        )


@admin.register(SaleChannel)
class SaleChannelAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'profile', 'is_active')
    search_fields = ('code', 'name',)
    list_filter = ('is_active',)


@admin.register(PostGroup)
class PostGroupAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'name', 'sort_order', 'parent',
        'edit_subscribe_info_message', 'default_subscribe_info_message',
        'is_default_postgroup_for_post'
    )
    list_editable = ('sort_order', )
    actions = ['update_default_values']

    @admin.action(description='Обновить у пользователей параметры по умолчанию')
    def update_default_values(self, request, queryset):
        from sap_hr.tasks import update_users_default_values_task
        update_users_default_values_task.delay()
        self.message_user(request, 'Процесс обновления запущен, время выполнения до 10 минут', messages.SUCCESS)


@admin.register(EnterpriseStructure)
class EnterpriseStructureAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'path',
        'type',
        'sap_code',
        'is_view',
    )
    search_fields = (
        'sap_code',
        'name',
        'path',
        'distribution_channel_code',
    )
    list_filter = (
        'is_view',
        'type',
    )
