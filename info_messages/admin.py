from django.contrib import admin
from django.contrib import messages
from django.contrib.admin import ModelAdmin, TabularInline

from approvals.models import Approval
from info_messages.models import (
    InfoMessage, InfoMessageTask, InfoMessageTaskRoleControl, InfoMessageSubTask,
    InfoMessageView, InfoMessageComment, InfoMessageLike, InfoMessageRecipient,
    InfoMessageAttachment, InfoMessageCap, InfoMessageEnterpriseStruct,
    InfoMessagePostGroup, InfoMessageTaskEnterpriseStruct, RequestInfoMessage
)


class InfoMessagePostGroupInline(TabularInline):
    raw_id_fields = ('postgroup', )
    model = InfoMessagePostGroup
    extra = 0
    verbose_name_plural = 'Группы должностей'


class InfoMessageEnterPrisesInline(TabularInline):
    raw_id_fields = ('enterprise_struct', )
    model = InfoMessageEnterpriseStruct
    extra = 0
    verbose_name_plural = 'Регионы'


class ApprovalsInline(TabularInline):
    raw_id_fields = ('user', 'author')
    model = Approval
    extra = 0
    verbose_name_plural = 'Согласования'


class InfoMessageTasksInline(TabularInline):
    model = InfoMessageTask
    readonly_fields = (
        'create_dt', 'guid', 'asuz_deviation_type', 'asuz_role', 'title',
        'is_create_asuz', 'is_rejected'
    )
    extra = 0
    verbose_name_plural = 'Задачи'
    can_delete = False
    show_change_link = True
    fields = (
        'id',  'guid', 'asuz_deviation_type', 'asuz_role', 'title',
        'is_create_asuz', 'is_rejected'
    )

    def has_add_permission(self, request, obj=None):
        return False


class InfoMessageFunctionInline(TabularInline):
    raw_id_fields = ('function',)
    model = InfoMessage.functions.through
    extra = 0
    verbose_name_plural = 'Функции'


class InfoMessageFavouritesInline(TabularInline):
    raw_id_fields = ('user', )
    model = InfoMessage.favourites.through
    extra = 0
    verbose_name_plural = 'У пользователей в избранном'


class InfoMessageAttachmentInline(TabularInline):
    verbose_name_plural = 'Вложения инфописьма'
    model = InfoMessageAttachment
    extra = 0


@admin.register(InfoMessage)
class InfoMessageAdmin(ModelAdmin):
    inlines = (
        ApprovalsInline,
        InfoMessageFunctionInline,
        InfoMessageFavouritesInline,
        InfoMessagePostGroupInline,
        InfoMessageEnterPrisesInline,
        InfoMessageTasksInline,
        InfoMessageAttachmentInline,
    )
    exclude = ('approvals', 'categories', 'functions', 'favourites', 'org_units', 'posts')

    list_display = (
        'id',
        'get_number',
        '_from',
        'to',
        'about',
        'control',
        'status',
        'access_type',
        'plan_public_date',
        'is_delete',
        'is_relevant',
        'is_publish_immediately',
    )
    list_filter = ('status', 'is_publish_immediately')
    list_select_related = ('author', 'change_last_user', 'initiator', 'parent')
    raw_id_fields = ('author', 'change_last_user', 'initiator', 'parent')
    search_fields = ('about', )
    actions = ['make_sync_distribution', 'clean_recipients']

    @admin.action(description='Принудительно выполнить рассылку')
    def make_sync_distribution(self, request, queryset):
        qs = queryset.published()
        success_count = 0
        error_ids = dict()
        for obj in qs:
            try:
                obj.make_distribution()
            except Exception as e:
                error_ids.update({obj.id: e})
            else:
                success_count += 1

        self.message_user(
            request,
            f'Обработано успешно {success_count} из {qs.count()}',
            messages.SUCCESS
        )

    @admin.action(description='Очистить получателей(для повторной рассылки)')
    def clean_recipients(self, request, queryset):
        qs = queryset.published()
        count = qs.count()
        qs.update(recipient_count=0)
        self.message_user(
            request,
            f'Успешно обновлено {count} опубликованных ИП',
            messages.SUCCESS
        )


class InfoMessageTaskEnterPrisesInline(TabularInline):
    raw_id_fields = ('enterprise_struct', )
    model = InfoMessageTaskEnterpriseStruct
    extra = 0
    verbose_name_plural = 'Регионы'


class InfoMessageTaskRolesInline(TabularInline):
    # raw_id_fields = ('asuz_role', )
    model = InfoMessageTaskRoleControl
    extra = 0
    verbose_name_plural = 'Контролирующие роли'


@admin.register(InfoMessageTask)
class InfoMessageTaskAdmin(ModelAdmin):
    inlines = [
        # InfoMessageTaskEnterPrisesInline,  # Списки очень большие, тормозит на продакшене
        InfoMessageTaskRolesInline
    ]
    list_display = ('id', 'title', 'order_num', 'deadline_dt', 'days_to_deadline', 'is_create_asuz')
    search_fields = ('title', )
    raw_id_fields = ('info_message', 'create_user', 'change_last_user')
    list_filter = ('deadline_dt', )
    readonly_fields = ('create_dt', 'guid')

    actions = ['send_to_asuz']

    @admin.action(description='Отправить в АСУЗ')
    def send_to_asuz(self, request, queryset):
        queryset.send_to_asuz()
        self.message_user(
            request,
            'Задачи успешно поставлены в очередь на отправку в АСУЗ',
            messages.SUCCESS
        )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate_days_to_deadline()

    def days_to_deadline(self, obj):
        return obj.days_to_deadline

    days_to_deadline.short_description = 'Дней до окончания срока'
    days_to_deadline.admin_order_field = 'days_to_deadline'


@admin.register(InfoMessageSubTask)
class InfoMessageSubTaskAdmin(ModelAdmin):
    list_display = ('id', 'task', 'task_number_asuz', 'performer_user_login')
    search_fields = ('store_sap_code', 'performer_user_login')


@admin.register(InfoMessageView)
class InfoMessageViewAdmin(ModelAdmin):
    list_display = ('id', 'user_id', 'info_message_id')
    raw_id_fields = ('user', 'info_message')


@admin.register(InfoMessageComment)
class InfoMessageCommentAdmin(ModelAdmin):
    raw_id_fields = ('user', 'info_message', 'parent')


@admin.register(InfoMessageLike)
class InfoMessageLikeAdmin(ModelAdmin):
    raw_id_fields = ('user', 'info_message')


@admin.register(InfoMessageRecipient)
class InfoMessageRecipientAdmin(ModelAdmin):
    list_display = ('info_message', 'user', 'role', 'send_dt')
    list_filter = ('role', )
    list_select_related = ('info_message', 'user',)
    raw_id_fields = ('info_message', 'user',)


@admin.register(InfoMessageAttachment)
class InfoMessageAttachmentAdmin(ModelAdmin):
    list_display = ('id', 'name', 'type', 'size', 'info_message', 'info_message_id', 'order_num', )
    list_filter = ('type', 'format')
    list_select_related = ('info_message', )
    raw_id_fields = ('info_message', )


@admin.register(InfoMessageCap)
class InfoMessageCapAdmin(ModelAdmin):
    pass


@admin.register(InfoMessageEnterpriseStruct)
class InfoMessageEnterpriseStructAdmin(admin.ModelAdmin):
    list_display = ('id', 'info_message', 'enterprise_struct', )
    search_fields = ('info_message', 'enterprise_struct', )
    raw_id_fields = ('info_message', 'enterprise_struct', )
    list_select_related = ('info_message', 'enterprise_struct', )


@admin.register(RequestInfoMessage)
class RequestInfoMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'create_dt', 'about', 'status')
    raw_id_fields = ('initiator', 'change_last_user', 'responsible', 'init_function')
    list_filter = ('status', )
