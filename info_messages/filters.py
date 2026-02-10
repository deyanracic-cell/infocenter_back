import re

from django.db.models import F, Q
from django_filters import NumberFilter
from django_filters.rest_framework import FilterSet, DateFilter, ChoiceFilter, BooleanFilter, CharFilter

from approvals.models import Approval
from info_messages.choices import InfoMessageStatus, InfoMessageAccess
from info_messages.models import (
    InfoMessage, InfoMessageComment, InfoMessageTask, InfoMessageRecipient, RequestInfoMessage
)
from utils.filterset import SearchFilterSet, TrigramSearchFilterSet


class MsgTypeFilterMixin(FilterSet):
    """
    Миксин фильтрации по типу сообщения
    """
    msg_type = ChoiceFilter(
        choices=(
            ('incoming', 'Входящие'),
            ('outgoing', 'Исходящие'),
            ('outgoing_not_published', 'Исходящие (не опубликованные)')
        ),
        label='Тип сообщений',
        method='filter_msg_type'
    )

    def filter_msg_type(self, qs, name, value):
        if value:
            if value == 'incoming':
                qs = qs.filter(
                    status=InfoMessageStatus.PUBLISHED,
                ).filter_permission(self.request.user)
            elif value == 'outgoing':
                qs = qs.filter(
                    author=self.request.user,
                    status=InfoMessageStatus.PUBLISHED,
                )
            elif value == 'outgoing_not_published':
                qs = qs.filter(
                    ~Q(status=InfoMessageStatus.PUBLISHED),
                    author=self.request.user,
                )
        return qs


class InfoMessageMsgTypeFilterMixin(MsgTypeFilterMixin):

    def filter_msg_type(self, qs, name, value):
        user = self.request.user
        if value:
            if value == 'incoming':
                qs = qs.filter_permission(user)  # subscriber_filter(user)
            elif value == 'outgoing':
                qs = qs.members_filter(user).published()
            elif value == 'outgoing_not_published':
                qs = qs.members_filter(user).not_published()
        return qs.distinct()


class InfoMessageListFilter(InfoMessageMsgTypeFilterMixin):
    search_method = 'icontains'
    search_params = {
        'q': ['number', 'about'],
        'q_content': ['content_html']
    }
    plan_public_date = DateFilter(field_name='plan_public_date__date')
    plan_public_date_isnull = BooleanFilter(field_name='plan_public_date', lookup_expr='isnull')
    plan_public_date_gte = DateFilter(field_name='plan_public_date__date', lookup_expr='gte')
    plan_public_date_lte = DateFilter(field_name='plan_public_date__date', lookup_expr='lte')
    stock_valid_on_dt = DateFilter(method='get_stock_valid_on_dt')
    pos_valid_on_dt = DateFilter(method='get_pos_valid_on_dt')
    q_content = CharFilter(method='filter_content_search', help_text='Поиск по контенту')
    q = CharFilter(method='filter_search', help_text='Поиск')
    function_id = CharFilter(method='filter_function_id')

    class Meta:
        model = InfoMessage
        fields = (
            'access_type',
            'is_publish_immediately',
            'is_pos',
            'is_stock',
            'author_id',
            'initiator_id'
        )

    def filter_content_search(self, queryset, name, value):
        return queryset

    def filter_search(self, queryset, name, value):
        return queryset

    def get_stock_valid_on_dt(self, qs, name, value):
        return qs.filter(
            Q(
                stock_valid_from_date__date__lte=value,
                stock_valid_to_date__date__gte=value
            ) |
            Q(
                stock_valid_from_date__date__lte=value,
                stock_valid_to_date__isnull=True
            )
        )

    def get_pos_valid_on_dt(self, qs, name, value):
        return qs.filter(
            Q(
                pos_valid_from_date__date__lte=value,
                pos_valid_to_date__date__gte=value
              ) |
            Q(
                pos_valid_from_date__date__lte=value,
                pos_valid_to_date__isnull=True
            ),
        )

    def search_query(self, queryset):
        search_fields = []
        search_value = None
        for field_name, fields in self.search_params.items():
            value = self.data.get(field_name, None)
            if not value:
                continue
            search_value = value
            search_fields.extend(self.search_params[field_name])
        if search_value:
            queryset = queryset.t_search(fields=search_fields, search_text=search_value)
        return queryset

    def filter_queryset(self, queryset):
        user = self.request.user
        is_local = self.request.is_local_environment
        qs = super().filter_queryset(queryset)
        if not self.data.get('msg_type', None):
            qs = qs.filter_permission(user)
        qs = qs.annotate_views_count()
        qs = self.search_query(qs)
        qs = qs.annotate_unpublished_changes()
        qs = qs.distinct().active().secret_filter(is_local)
        qs = qs.select_related(
            'geography',
            'author',
            'author__leader',
            'author__leader__post'
        )
        return qs

    def filter_function_id(self, qs, name, value):
        ids = re.findall(r'\d+', value)
        return qs.filter(functions__id__in=ids)


class InfoMessageTrashListFilter(MsgTypeFilterMixin, SearchFilterSet):
    search_fields = ('number', 'about', 'content_html')
    plan_public_date = DateFilter(field_name='plan_public_date__date')
    plan_public_date_gte = DateFilter(field_name='plan_public_date__date', lookup_expr='gte')
    plan_public_date_lte = DateFilter(field_name='plan_public_date__date', lookup_expr='lte')

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'about',
            'create_dt',
            'plan_public_date',
            'need_send_my_work',
            'is_delete',
            'is_email',
            'is_secret',
            'number',
            '_from',
            'to',
            'control',
            'access_type',
            'recipient',
            'url',
            'recipient_count',
            'content_html',

            'access_type',
            'status',
            'chain_type',
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.annotate_views_count().select_related(
            'parent',
        )
        return qs


class InfoMessageFavouritesListFilter(MsgTypeFilterMixin, SearchFilterSet):

    class Meta:
        model = InfoMessage
        fields = (
            'access_type',
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter(favourites=self.request.user)
        qs = qs.annotate(author_fio=F('author__fio'))
        qs = qs.annotate(author_email=F('author__email'))
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.prefetch_related(
            'functions',
        )
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_views_count()
        return qs


class InfoMessageDateListFilter(InfoMessageMsgTypeFilterMixin, FilterSet):
    class Meta:
        model = InfoMessage
        fields = (
        )

    def filter_queryset(self, queryset):
        user = self.request.user
        qs = super().filter_queryset(queryset)
        if not self.data.get('msg_type', None):
            qs = qs.filter_permission(user)
        return qs.only('plan_public_date__date').values(
            'plan_public_date__date'
        ).distinct().order_by(
            '-plan_public_date__date'
        )


class InfoMessageTitleListFilter(InfoMessageMsgTypeFilterMixin, FilterSet):
    plan_public_date = DateFilter(field_name='plan_public_date__date')

    class Meta:
        model = InfoMessage
        fields = (
        )

    def filter_queryset(self, queryset):
        user = self.request.user
        qs = super().filter_queryset(queryset)
        if not self.data.get('msg_type', None):
            qs = qs.filter_permission(user)
        return qs.distinct().active()


class InfoMessageDetailFilter(FilterSet):
    class Meta:
        model = InfoMessage
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.annotate(
            parent_number=F('parent__number'),
        )
        qs = qs.annotate_comments_count()
        qs = qs.annotate_views_count()
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.annotate_unpublished_changes()
        qs = qs.prefetch_related(
            'notification_enterprise_structures',
            'enterprise_structures',
            'info_tasks',
            'info_tasks__enterprise_structures',
            'info_tasks__asuz_deviation_type',
            'info_tasks__asuz_role',
            'info_tasks__info_message',
            'info_tasks__create_user',
            'enterprise_structures',
            'approvals__user',
            'approvals__author',
        ).select_related(
            'author',
            'initiator',
            'parent'
        )
        return qs


class InfoMessageRestoreFromTrashDetailFilter(FilterSet):
    """
    Фильтр восстановления из корзины
    """

    class Meta:
        model = InfoMessage
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter_permission(self.request.user)
        return qs


class InfoMessageCommentFilter(SearchFilterSet):
    search_fields = ('comment', )

    class Meta:
        model = InfoMessageComment
        fields = (
            'is_admin_chat',
            'is_system',
        )

    @property
    def qs(self):
        qs = super().qs
        qs = qs.filter(
            info_message=self.request.parser_context['kwargs']['pk'],
            parent__isnull=True
        ).select_related('user').prefetch_related('comments')
        return qs


class InfoMessageApprovalsFilter(SearchFilterSet):
    search_fields = ()

    class Meta:
        model = Approval
        fields = (
            'need_approval',
        )

    @property
    def qs(self):
        qs = super().qs
        qs = qs.filter(info_message=self.request.parser_context['kwargs']['pk'])
        return qs


class InfoMessageTasksListChoices:
    AWAIT = 'await'
    ACQUAINTED = 'acquainted'
    EXPIRED = 'expired'

    CHOICES = (
        (AWAIT, 'Ожидает ознакомления'),
        (ACQUAINTED, 'Ознакомлен'),
        (EXPIRED, 'Просрочено'),
    )


class InfoMessageTasksListFilter(SearchFilterSet):
    search_fields = (
        'title',
        'info_message__about',
        'create_user__username',
        'create_user__fio',
        'create_user__leader__fio',
    )
    deadline_data_dt_gte = DateFilter(field_name='deadline_dt__date', lookup_expr='gte')
    deadline_data_lte = DateFilter(field_name='deadline_dt__date', lookup_expr='lte')
    user_id = NumberFilter(field_name='create_user_id')

    class Meta:
        model = InfoMessageTask
        fields = (
            'is_rejected',
            'is_create_asuz',
            'asuz_role',
            'asuz_deviation_type'
        )


class InfoMessageAutoCompleteFilter(TrigramSearchFilterSet):
    """
    Фильтр автокомлита инфо писем
    """
    search_fields = ('_about',)

    class Meta:
        model = InfoMessage
        fields = (
        )


class InfoMessageRecipientFilter(SearchFilterSet):
    search_fields = ('_email', '_fio', 'user__username')

    class Meta:
        model = InfoMessageRecipient
        fields = (
        )


class ExportInfoMessageListFilter(FilterSet):
    info_message_id = NumberFilter(field_name='id')
    plan_public_date_gte = DateFilter(field_name='plan_public_date__date', lookup_expr='gte')
    plan_public_date_lte = DateFilter(field_name='plan_public_date__date', lookup_expr='lte')
    status = CharFilter(method='filter_status')
    author_id = CharFilter(method='filter_author_id')
    initiator_id = CharFilter(method='filter_initiator_id')
    approvals_id = CharFilter(method='filter_approvals_id')
    functions_id = CharFilter(method='filter_functions_id')
    access = ChoiceFilter(field_name='access', choices=InfoMessageAccess.CHOICES)

    class Meta:
        model = InfoMessage
        fields = [
            'recipient',
            'is_secret',
            'is_delete',
            'geography_id'
        ]

    def filter_status(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(status__in=values)

    def filter_author_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(author_id__in=values)

    def filter_initiator_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(initiator_id__in=values)

    def filter_approvals_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(approvals__user_id__in=values)

    def filter_functions_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(functions__id__in=values)


class RequestInfoMessageFilter(SearchFilterSet):
    search_fields = ('about', )

    class Meta:
        model = RequestInfoMessage
        fields = [
            'initiator_id',
            'responsible_id'
        ]
