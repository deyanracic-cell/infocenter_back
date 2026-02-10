from django.db import transaction
from django.utils import timezone as tz
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from approvals.choices import ApprovalRole
from approvals.models import Approval
from articles.models import Article
from articles.models import New
from dictionaries.models import AsuzRole, AsuzDeviationTypes
from dictionaries.models import Function
from dictionaries.models import Geography
from dictionaries.serializers import AsuzDictSerializer
from dictionaries.serializers import GeographySerializer
from info_messages.choices import InfoMessageRecipientRole, InfoMessageChainType, InfoMessageAccess
from info_messages.models import (
    InfoMessage, InfoMessageComment, InfoMessageLocking,
    InfoMessageTask, InfoMessageAttachment, InfoMessageRecipient, RequestInfoMessage, RequestInfoMessageAttachment
)
from notifications.models import Notification
from sap_hr.choices import NodeTypeEnterprise
from sap_hr.models import EnterpriseStructure
from temp_storage.serializers import S3FileSerializer
from users.models import User
from users.serializers import AuthorMixin, CommonFullUserSerializer, AuthorFields, ShortUserSerializer
from users.utils import check_user_emails
from utils.permission_objects import InfoMessageCommentPermissions
from utils.serializers import RecursiveField, get_write_only_extra, LikeFields, CommentFields, ViewFields, \
    FavouriteFields


class InfoMessageEnterpriseStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnterpriseStructure
        fields = ['id', 'name', 'sap_code', 'type', 'get_type_display']


class InfoMessagePostGroupSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='postgroup.id')
    name = serializers.CharField(source='postgroup.name')


class InfoMessageArticleSerializer(serializers.ModelSerializer):
    first_category_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Article
        fields = ('id', 'title', 'first_category_id')


class InfoMessageAttachmentSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = InfoMessageAttachment
        fields = (
            'id',
            'order_num',
            'url',
            'name',
            'format',
            'size',
            'about',
            'type',
        )


class ApprovalSerializer(serializers.ModelSerializer):
    user = CommonFullUserSerializer(read_only=True)
    author = CommonFullUserSerializer(read_only=True)

    class Meta:
        model = Approval
        fields = (
            'id',
            'status',
            'get_status_display',
            'user',
            'author',
            'role',
            'get_role_display',
        )


class InfoMessageRecipientSerializer(serializers.ModelSerializer):
    user = CommonFullUserSerializer(read_only=True)

    class Meta:
        model = InfoMessageRecipient
        fields = (
            'id',
            'user',
            'role',
            'get_role_display',
        )


class ApprovalEditSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    role = serializers.ChoiceField(choices=ApprovalRole.IM_CHOICES)

    class Meta:
        model = Approval
        fields = (
            'id',
            'user',
            'role',
        )


class InfoMessageRecipientEditSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(default=InfoMessageRecipientRole.COPY, choices=InfoMessageRecipientRole.CHOICES)

    class Meta:
        model = InfoMessageRecipient
        fields = (
            'id',
            'user',
            'role',
        )


class InfoMessageFunction(serializers.ModelSerializer):
    file = S3FileSerializer()

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')


class InfoMessageListSerializer(serializers.ModelSerializer):
    geography = GeographySerializer()
    author = CommonFullUserSerializer()

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'about',
            'plan_public_date',
            'number',
            'get_number',
            'geography',
            'recipient',
            'recipient_count',
            'get_access_type_display',
            'status',
            'get_status_display',
            'get_chain_type_display',
            'stock_valid_from_date',
            'stock_valid_to_date',
            'pos_valid_from_date',
            'pos_valid_to_date',
            'author'
        )


class InfoMessageAutoCompleteSerializer(serializers.ModelSerializer):
    about = serializers.CharField(source='_about')

    class Meta:
        model = InfoMessage
        fields = ('id', 'about', )


class FunctionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')


class InfoMessageFavouritesListSerializer(
    serializers.ModelSerializer,
    LikeFields,
    ViewFields,
    FavouriteFields,
    AuthorFields
):
    functions = FunctionSerializer(read_only=True, many=True)
    author = CommonFullUserSerializer()
    title = serializers.CharField(source='about')
    type_name = serializers.SerializerMethodField()
    geography = GeographySerializer()
    plan_public_date = serializers.DateTimeField()
    article = serializers.SerializerMethodField()
    info_message = serializers.SerializerMethodField()
    first_category_id = serializers.SerializerMethodField()

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'title',
            'type_name',
            'access_type',
            'geography',
            'recipient',
            'create_dt',
            'change_dt',
            'content_html',
            'plan_public_date',
            'first_category_id',

            'likes_count',
            'dislikes_count',
            'views_count',
            'my_like',
            'my_dislike',
            'my_favourite',

            'author',
            'article',
            'info_message',

            'functions',
        )

    def get_first_category_id(self, info_message: InfoMessage):
        article = info_message.articles.filter(categories__isnull=False).first()
        if article:
            return article.first_category_id

    def get_type_name(self, info_message):
        return 'Информационное письмо'

    def get_article(self, info_message):
        return ''

    def get_info_message(self, info_message):
        return ''


class InfoMessageShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = InfoMessage
        fields = [
            'id',
            'about'
        ]


class EnterpriseStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnterpriseStructure
        fields = [
            'id',
            'name'
        ]


class InfoMessageTasksListSerializer(serializers.ModelSerializer):
    info_message = InfoMessageShortSerializer(read_only=True)
    enterprise_struct = EnterpriseStructureSerializer(many=True, read_only=True, source='enterprise_structures')
    asuz_role_control = AsuzDictSerializer(many=True, read_only=True)
    task_access_display = serializers.CharField(source='get_task_access_display', read_only=True)
    asuz_deviation_type = AsuzDictSerializer(read_only=True)
    asuz_role = AsuzDictSerializer(read_only=True)
    is_create_asuz = serializers.BooleanField(read_only=True)
    is_rejected = serializers.BooleanField(read_only=True)
    sub_tasks_update_dt = serializers.DateTimeField(read_only=True)
    sub_tasks_update_status = serializers.CharField(read_only=True)
    sub_tasks_update_status_display = serializers.CharField(
        source='get_sub_tasks_update_status_display', read_only=True)
    create_user = CommonFullUserSerializer()

    class Meta:
        model = InfoMessageTask
        fields = [
            'id',
            'guid',
            'info_message',
            'asuz_deviation_type',
            'order_num',
            'title',
            'description',
            'asuz_role',
            'lead_time_in_minutes',
            'staging_dt',
            'deadline_dt',
            'days_to_deadline',
            'enterprise_struct',
            'asuz_role_control',
            'distribution_channel_codes',
            'need_control',
            'need_photo',
            'create_dt',
            'change_dt',
            'create_user',
            'is_rejected',
            'rejected_dt',
            'task_access',
            'task_access_display',
            'is_create_asuz',
            'create_to_asuz_dt',
            'sub_tasks_update_dt',
            'sub_tasks_update_status',
            'sub_tasks_update_status_display',
            'attach_pdf_info_message'
        ]

    def get_permissions(self, obj):
        user = self.context['request'].user
        permissions = InfoMessageCommentPermissions(user).get_permissions([obj.id])
        return permissions.get(obj.id)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["asuz_deviation_type_id"] = instance.asuz_deviation_type_id
        data["asuz_role_id"] = instance.asuz_role_id
        data["enterprise_struct_id"] = [ent.id for ent in instance.enterprise_structures.all()]
        data["asuz_role_control_id"] = [role.id for role in instance.asuz_role_control.all()]
        return data


class InfoMessageTasksCreate(InfoMessageTasksListSerializer):
    info_message_id = serializers.PrimaryKeyRelatedField(
        queryset=InfoMessage.objects.all(), write_only=True, source="info_message")
    asuz_deviation_type_id = serializers.PrimaryKeyRelatedField(
        queryset=AsuzDeviationTypes.objects.all(), write_only=True, source="asuz_deviation_type")
    asuz_role_id = serializers.PrimaryKeyRelatedField(
        queryset=AsuzRole.objects.all(), write_only=True, source="asuz_role")
    enterprise_struct_id = serializers.ListSerializer(
        child=serializers.CharField(), write_only=True)
    asuz_role_control_id = serializers.ListSerializer(
        child=serializers.CharField(), write_only=True, required=False)
    distribution_channel_codes = serializers.ListSerializer(child=serializers.CharField())
    order_num = serializers.IntegerField(read_only=True)

    class Meta:
        model = InfoMessageTask
        fields = [
            'id',
            'guid',
            'info_message_id',
            'info_message',
            'order_num',
            'asuz_deviation_type_id',
            'asuz_deviation_type',
            'title',
            'description',
            'asuz_role_id',
            'asuz_role',
            'lead_time_in_minutes',
            'staging_dt',
            'deadline_dt',
            'enterprise_struct_id',
            'enterprise_struct',
            'asuz_role_control_id',
            'asuz_role_control',
            'distribution_channel_codes',
            'need_control',
            'need_photo',
            'task_access',
            'task_access_display',
            'attach_pdf_info_message'
        ]

    def validate(self, attrs):
        if attrs.get('need_control') and not attrs.get('asuz_role_control_id'):
            raise ValidationError("Поле “Роль на контроль обязательно для заполнения")
        return super().validate(attrs)

    def create(self, validated_data):
        user = self.context['request'].user
        validated_data['change_last_user'] = user
        validated_data['create_user'] = user

        enterprise_struct = validated_data.pop('enterprise_struct_id', None)
        asuz_role_control = validated_data.pop('asuz_role_control_id', None)
        need_control = validated_data.get('need_control', None)

        instance: InfoMessageTask = super().create(validated_data)
        instance.save_enterprise_struct(enterprise_struct)
        instance.save_asuz_role_control(asuz_role_control, need_control)

        if instance.info_message.is_published():
            instance.send_to_asuz()
        return instance

    def update(self, instance, validated_data):
        user = self.context['request'].user
        validated_data['change_last_user'] = user

        instance.check_if_edit()
        enterprise_struct = validated_data.pop('enterprise_struct_id', None)
        asuz_role_control = validated_data.pop('asuz_role_control_id', None)
        need_control = validated_data.get('need_control', None)
        instance = super().update(instance, validated_data)
        instance.save_enterprise_struct(enterprise_struct)
        instance.save_asuz_role_control(asuz_role_control, need_control)
        return instance


class InfoMessageTasksInnerCreate(InfoMessageTasksCreate):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = InfoMessageTask
        fields = [
            'id',
            'guid',
            'info_message',
            'order_num',
            'asuz_deviation_type_id',
            'asuz_deviation_type',
            'title',
            'description',
            'asuz_role_id',
            'asuz_role',
            'lead_time_in_minutes',
            'staging_dt',
            'deadline_dt',
            'enterprise_struct_id',
            'enterprise_struct',
            'asuz_role_control_id',
            'asuz_role_control',
            'distribution_channel_codes',
            'need_control',
            'need_photo',
            'task_access',
            'task_access_display',
            'attach_pdf_info_message'
        ]


class InfoMessageDetailSerializer(
    LikeFields,
    CommentFields,
    ViewFields,
    FavouriteFields,
    serializers.ModelSerializer
):
    initiator = CommonFullUserSerializer()
    author = CommonFullUserSerializer()

    functions = InfoMessageFunction(many=True)
    init_function = InfoMessageFunction()
    approvals = ApprovalSerializer(many=True)
    articles = InfoMessageArticleSerializer(many=True)
    attachments = serializers.SerializerMethodField(method_name='get_attachments')
    tasks = InfoMessageTasksListSerializer(many=True, source='info_tasks')
    enterprise_struct = InfoMessageEnterpriseStructureSerializer(many=True, source='enterprise_structures')
    postgroup = serializers.SerializerMethodField()
    parent_number = serializers.CharField()
    notification_enterprise_structures = InfoMessageEnterpriseStructureSerializer(many=True)
    notification_post_groups = InfoMessagePostGroupSerializer(many=True, source='infomessagenotificationpostgroup_set')
    geography = GeographySerializer()
    to = serializers.CharField(source='get_geography_key')
    unpublished_changes = serializers.BooleanField(read_only=True)

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'status',
            'get_status_display',
            'chain_type',
            'get_chain_type_display',
            'access',
            'access_type',
            'get_access_type_display',

            'comments_count',
            'views_count',
            'likes_count',
            'dislikes_count',
            'my_like',
            'my_dislike',
            'my_favourite',
            'number',
            'get_number',
            'about',
            'plan_public_date',
            'is_publish_immediately',
            'recipient',
            '_from',
            'to',
            'copy_emails',
            'distribution_channel_codes',
            'content_html',
            'is_email',
            'is_secret',
            'need_send_my_work',
            'parent_id',
            'parent_number',

            'initiator',
            'author',

            'functions',
            'init_function',
            'approvals',
            'articles',
            'attachments',
            'recipient_count',
            'tasks',
            'enterprise_struct',
            'postgroup',
            'notification_access',
            'notification_distribution_channel_codes',
            'notification_post_groups',
            'notification_enterprise_structures',
            'is_stock',
            'is_pos',
            'stock_valid_from_date',
            'stock_valid_to_date',
            'pos_valid_from_date',
            'pos_valid_to_date',
            'copy_participant',
            'geography',
            'unpublished_changes',
            'send_to_store'
        )

    def get_postgroup(self, instance):
        post_groups = instance.infomessagepostgroup_set.all().order_by('postgroup__sort_order')
        return InfoMessagePostGroupSerializer(post_groups, many=True).data

    def get_attachments(self, instance: InfoMessage):
        qs = instance.attachments.available(user=self.context['request'].user)
        return InfoMessageAttachmentSerializer(qs, many=True).data


class InfoMessageCreateEditSerializer(AuthorMixin, serializers.ModelSerializer):
    attachments = InfoMessageAttachmentSerializer(many=True, required=False, write_only=True)
    tasks = InfoMessageTasksInnerCreate(many=True, required=False, write_only=True)
    approvals = ApprovalEditSerializer(many=True, required=False, write_only=True)
    enterprise_struct = serializers.ListSerializer(required=False, write_only=True, child=serializers.IntegerField())
    postgroup = serializers.ListSerializer(required=False, write_only=True, child=serializers.IntegerField())
    copy_emails = serializers.ListSerializer(required=False, write_only=True, child=serializers.EmailField())
    init_function_id = serializers.PrimaryKeyRelatedField(
        queryset=Function.objects.all(), write_only=True, source='init_function')

    notification_enterprise_structures = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(),
        error_messages={"required": "Не выбраны получатели уведомления в дереве оргструктуры"}
    )
    notification_post_groups = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(),
        error_messages={"required": "Не выбраны группы должностей в блоке рассылки"}
    )
    notification_distribution_channel_codes = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.CharField(),
        error_messages={"required": "Не выбраны коды каналов сбыта в блоке рассылки"},
    )
    is_stock = serializers.BooleanField(write_only=True)
    is_pos = serializers.BooleanField(write_only=True)
    geography_id = serializers.PrimaryKeyRelatedField(
        queryset=Geography.objects.active(), write_only=True, source='geography')

    creation_request_id = serializers.PrimaryKeyRelatedField(
        queryset=RequestInfoMessage.objects.all(), write_only=True,
        source='creation_request', required=False)

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'about',
            'recipient',
            'geography_id',
            'copy_emails',
            'distribution_channel_codes',
            'title_img',
            'content_html',
            'access_type',
            'plan_public_date',
            'is_publish_immediately',
            'need_send_my_work',
            'is_email',
            'is_secret',
            'access',
            'init_function_id',
            'initiator',
            'articles',
            'functions',
            'approvals',

            'tasks',
            'attachments',
            'enterprise_struct',
            'postgroup',
            'notification_access',
            'notification_distribution_channel_codes',
            'notification_post_groups',
            'notification_enterprise_structures',
            'is_stock',
            'is_pos',
            'stock_valid_from_date',
            'stock_valid_to_date',
            'pos_valid_from_date',
            'pos_valid_to_date',
            'copy_participant',
            'creation_request_id',
            'send_to_store'
        )
        extra_kwargs = get_write_only_extra(fields)

    def validate_copy_emails(self, value):
        return check_user_emails(value)

    def check_notification_data(self, data, instance=None):
        data_to_verify = {
            "notification_enterprise_structures": "Не выбраны получатели уведомления в дереве оргструктуры",
            "notification_post_groups": "Не выбраны группы должностей в блоке рассылки",
            "notification_distribution_channel_codes": "Не выбраны коды каналов сбыта в блоке рассылки",
        }

        if data.get('need_send_my_work') or data.get('is_email'):
            # Проверяем наличие необходимых данных
            errors = []
            for field in data_to_verify.keys():
                if field not in data:
                    errors.append({field: data_to_verify[field]})

            if errors:
                raise ValidationError(errors)
        else:
            # Очищаем данные
            for field in data_to_verify.keys():
                data.pop(field, None)
            if instance:
                instance.clear_notification_data()

    def validate(self, attrs):
        if attrs.get('is_pos') and not attrs.get('pos_valid_from_date'):
            raise ValidationError("Дата начала действия Pos не установлена")

        if attrs.get('is_stock') and not attrs.get('stock_valid_from_date'):
            raise ValidationError("Дата начала действия акции не установлена")

        return super().validate(attrs)

    @transaction.atomic()
    def create(self, validated_data):
        self.check_notification_data(validated_data)
        approvals = validated_data.pop('approvals', None)
        attachments = validated_data.pop('attachments', None)
        tasks = validated_data.pop('tasks', None)
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        postgroup = validated_data.pop('postgroup', None)
        if not postgroup:
            raise serializers.ValidationError(dict(postgroup='Хотя бы одна должность должна быть заполнена'))
        notification_enterprise_structures = validated_data.pop('notification_enterprise_structures', None)
        notification_post_groups = validated_data.pop('notification_post_groups', None)
        msg = super().create(validated_data)  # type: InfoMessage
        user = self.get_request_user()
        msg.save_approvals(approvals, user)
        msg.save_attachments(attachments)
        msg.save_create_history(user)
        msg.save_tasks(tasks, user)
        # Костыль. Автоподставление верхнего уровня. Когда выбрано доступно всем
        if validated_data.get('access') == InfoMessageAccess.ALL:
            enterprise_struct = EnterpriseStructure.objects.filter(
                type=NodeTypeEnterprise.RETAIL_CHAIN
            ).values_list('id', flat=True)
        msg.save_enterprise_struct(enterprise_struct)  # привязка текущего письма к орг. структуре
        msg.save_postgroup(postgroup)
        msg.save_notification_enterprise_structures(notification_enterprise_structures)
        msg.save_notification_post_groups(notification_post_groups)
        self.publication(msg, validated_data)
        msg.check_publish_immediately(save=True)

        # меняем статус запроса если передан
        creation_request = validated_data.get('creation_request')
        if creation_request:
            creation_request.set_status_accepted()
        return msg

    @transaction.atomic()
    def update(self, instance, validated_data):
        self.check_notification_data(validated_data, instance)
        validated_data.pop('author', None)  # Автора не обновляем
        old_status = instance.status
        attachments = validated_data.pop('attachments', None)
        tasks = validated_data.pop('tasks', None)
        approvals = validated_data.pop('approvals', None)
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        postgroup = validated_data.pop('postgroup', None)
        notification_enterprise_structures = validated_data.pop('notification_enterprise_structures', None)
        notification_post_groups = validated_data.pop('notification_post_groups', None)
        if isinstance(postgroup, list) and len(postgroup) == 0:
            raise serializers.ValidationError(dict(postgroup='Хотя бы одна должность должна быть заполнена'))
        msg = super().update(instance, validated_data)
        user = self.get_request_user()
        msg.save_approvals(approvals, user)
        msg.save_attachments(attachments)
        msg.save_edit_history(user)
        msg.save_tasks(tasks, user)
        # Костыль. Автоподставление верхнего уровня. Когда выбрано доступно всем
        if validated_data.get('access') == InfoMessageAccess.ALL:
            enterprise_struct = EnterpriseStructure.objects.filter(
                type=NodeTypeEnterprise.RETAIL_CHAIN
            ).values_list('id', flat=True)
        msg.save_enterprise_struct(enterprise_struct)
        msg.save_postgroup(postgroup)
        msg.save_notification_enterprise_structures(notification_enterprise_structures)
        msg.save_notification_post_groups(notification_post_groups)
        self.publication(msg, validated_data, old_status)
        msg.check_publish_immediately(save=True)

        # меняем статус запроса если передан
        creation_request = validated_data.get('creation_request')
        if creation_request:
            creation_request.set_status_accepted()

        return msg

    def publication(self, instance, validated_data, old_status=None):
        """
        Если изменился статус и новый статус "опубликован". Создается новость
        """
        if instance.is_published() and instance.status != old_status:
            functions = validated_data.get('functions', [])
            new = New(
                title=instance.about,
                content_html=instance.content_html,
                is_view=True,
                author_id=instance.author_id,
                change_last_user_id=instance.author_id,
                access_type=instance.access_type,
                geography=instance.geography,
                recipient=instance.recipient,
                plan_public_date=tz.now(),
                is_send_my_work=True,
                info_message=instance,
            )
            new.save()
            if functions:
                new.functions.set(functions)


class InfoMessageManyDeleteSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1))


class InfoMessageDateListSerializer(serializers.Serializer):
    date = serializers.DateField(source='plan_public_date__date')


class InfoMessageTitleListSerializer(serializers.ModelSerializer):

    class Meta:
        model = InfoMessage
        fields = ('id', 'about',)


class InfoMessageCommentSerializer(serializers.ModelSerializer):
    user = CommonFullUserSerializer()
    comments = RecursiveField(many=True, required=False)
    is_edit = serializers.BooleanField(source='get_is_edit')

    class Meta:
        model = InfoMessageComment
        fields = (
            'id',
            'create_dt',
            'is_admin_chat',
            'is_system',
            'comment',
            'parent_id',

            'user',
            'comments',
            'is_edit',
        )


class InfoMessageCommentCreateSerializer(serializers.ModelSerializer):
    create_dt = serializers.DateTimeField(read_only=True)
    user = CommonFullUserSerializer(read_only=True)
    is_edit = serializers.BooleanField(source='get_is_edit', read_only=True)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = InfoMessageComment
        fields = (
            'id',
            'comment',
            'parent',
            'create_dt',
            'user',
            'is_admin_chat',
            'is_edit',
            'permissions'
        )

    def get_permissions(self, obj):
        user = self.context['request'].user
        permissions = InfoMessageCommentPermissions(user).get_permissions([obj.id])
        return permissions.get(obj.id)

    def validate(self, attrs):
        info_message = get_object_or_404(InfoMessage, pk=self.context['request'].parser_context['kwargs']['pk'])
        parent = attrs.get('parent')
        if parent and parent.info_message_id != info_message.id:
            raise serializers.ValidationError(dict(parent='Новость родителя отличается'))
        attrs.update(
            dict(
                user=self.context['request'].user,
                info_message=info_message,
            )
        )
        return super().validate(attrs)

    def create(self, validated_data):
        user = self.context['request'].user
        instance = super().create(validated_data)
        Notification.objects.notify_about_comment(
            instance, request_user_id=user.id
        )
        if instance.is_admin_chat and instance.info_message_id:
            instance.send_comment_email_notification(user)
        return instance


class InfoMessageCommentUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = InfoMessageComment
        fields = (
            'id',
            'comment',
        )


class InfoMessageChainSerializer(serializers.ModelSerializer):

    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'about',
            'number',
            'get_number',
            'plan_public_date',
            'is_relevant',
            'chain_type',
            'get_chain_type_display',
        )


class InfoMessageCopySerializer(serializers.Serializer):
    chain_type = serializers.ChoiceField(choices=InfoMessageChainType.CHOICES, required=False)
    is_copy_attachments = serializers.BooleanField(default=False)


class InfoMessageAgreedSerializer(serializers.Serializer):
    approval_id = serializers.IntegerField(min_value=1, label='Ид согласования')


class InfoMessageTasksReject(serializers.ModelSerializer):
    class Meta:
        model = InfoMessageTask
        fields = [
            'id',
            'is_rejected',
            'rejected_dt'
        ]

    def update(self, instance, validated_data):
        if instance.is_rejected:
            raise ValidationError("Задача уже отменена")
        if not instance.is_create_asuz:
            raise ValidationError("Отменить можно только задачи отправленные в асуз")
        instance.reject_from_asuz()
        validated_data['is_rejected'] = True
        return super().update(instance, validated_data)


class InfoMessagePermissionsSerializer(serializers.Serializer):
    ids = serializers.ListSerializer(child=serializers.IntegerField())


class InfoMessageSubTasksSerializer(serializers.Serializer):
    email = serializers.EmailField()


class InfoMessageLockingSerializer(serializers.ModelSerializer):
    user = ShortUserSerializer(read_only=True)

    class Meta:
        model = InfoMessageLocking
        fields = [
            'user',
            'create_dt',
        ]

    def create(self, validated_data):
        user = self.context['request'].user
        info_message = get_object_or_404(InfoMessage.objects.active(), id=self.context['view'].kwargs.get('pk'))
        lockers = info_message.lockers.select_for_update().all()
        with transaction.atomic():
            lockers.delete()
            instance = InfoMessageLocking.objects.create(
                user=user,
                info_message=info_message
            )
        return instance


class InfoMessagePosStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = InfoMessage
        fields = [
            "is_pos",
            "is_stock",
            "stock_valid_from_date",
            "stock_valid_to_date",
            "pos_valid_from_date",
            "pos_valid_to_date",
        ]

    def validate(self, attrs):
        if attrs.get('is_pos') and not attrs.get('pos_valid_from_date'):
            raise ValidationError("Дата начала действия Pos не установлена")

        if attrs.get('is_stock') and not attrs.get('stock_valid_from_date'):
            raise ValidationError("Дата начала действия акции не установлена")

        return super().validate(attrs)


class RequestInfoMessageAttachmentSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = RequestInfoMessageAttachment
        fields = (
            'id',
            'order_num',
            'url',
            'name',
            'format',
            'size',
            'about',
            'type',
        )


class RequestInfoMessageCreateEditSerializer(serializers.ModelSerializer):
    attachments = RequestInfoMessageAttachmentSerializer(many=True, required=False, write_only=True)
    init_function_id = serializers.PrimaryKeyRelatedField(
        queryset=Function.objects.all(), write_only=True, source='init_function')
    responsible_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), write_only=True, source='responsible', required=False)

    class Meta:
        model = RequestInfoMessage
        fields = [
            'id',
            'about',
            'init_function_id',
            'recipient',
            'responsible_id',
            'plan_public_date',
            'geography',
            'content_html',
            'user_comment',
            'attachments',
            'status'
        ]
        extra_kwargs = get_write_only_extra(fields)

    def validate(self, attrs):
        attrs.update({"initiator": self.context['request'].user})
        return super().validate(attrs)

    def create(self, validated_data):
        attachments = validated_data.pop('attachments', None)
        instance = super().create(validated_data)  # type: RequestInfoMessage
        instance.save_attachments(attachments)
        return instance

    def update(self, instance, validated_data):
        attachments = validated_data.pop('attachments', None)
        instance = super().update(instance, validated_data)
        instance.save_attachments(attachments)
        return instance


class RequestInfoMessageListSerializer(serializers.ModelSerializer):
    info_message_id = serializers.IntegerField()

    class Meta:
        model = RequestInfoMessage
        fields = [
            'id',
            'about',
            'initiator',
            'responsible',
            'status',
            'admin_comment',
            'plan_public_date',
            'info_message_id',
            'create_dt',
        ]


class RequestInfoMessageDetailSerializer(serializers.ModelSerializer):
    init_function = InfoMessageFunction()
    attachments = RequestInfoMessageAttachmentSerializer(many=True)
    initiator = CommonFullUserSerializer(read_only=True)
    responsible = CommonFullUserSerializer(read_only=True)

    class Meta:
        model = RequestInfoMessage
        fields = [
            'id',
            'about',
            'initiator',
            'responsible',
            'status',
            'user_comment',
            'admin_comment',
            'plan_public_date',
            'info_message_id',
            'create_dt',
            'content_html',
            'init_function',
            'recipient',
            'geography',
            'attachments'
        ]
