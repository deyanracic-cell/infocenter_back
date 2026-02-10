from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers

from articles.choices import ArticleStatus
from dictionaries.choices import CategoryUserType
from dictionaries.models import Category, Function, FunctionUser
from info_messages.choices import InfoMessageStatus
from sap_hr.models import EnterpriseStructure
from users.choices import UserImStaff, UserEnterpriseStructType
from users.models import User, SubUser
from utils.models import save_nested
from utils.utils import SerializeTree


class UserEnterpriseStructureSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='enterprise_struct.id')
    name = serializers.CharField(source='enterprise_struct.name')
    type = serializers.CharField(source='enterprise_struct.type')
    get_type_display = serializers.CharField(source='enterprise_struct.get_type_display')
    binding_type = serializers.CharField(source='type')
    binding_type_display = serializers.CharField(source='get_type_display')


class UserFunctionsSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    file_id = serializers.IntegerField()


class ChangeUserMixin(serializers.Serializer):

    def validate(self, attrs):
        attrs.update({"change_last_user": self.get_request_user()})
        return super().validate(attrs)

    def get_request_user(self):
        return self.context['request'].user


class AuthorMixin(ChangeUserMixin):

    def validate(self, attrs):
        attrs.update({"author": self.get_request_user()})
        return super().validate(attrs)


class UserAutoCompleteSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='get_field_name')

    class Meta:
        model = User
        fields = ('id', 'name', )


class SubUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='sub.id')
    fio = serializers.CharField(source='sub.get_fio')
    username = serializers.CharField(source='sub.username')
    post_name = serializers.CharField(source='sub.get_post_name')


class SaleChannelSerializer(serializers.Serializer):
    code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)


class UserSerializer(serializers.ModelSerializer):
    staff_group_name = serializers.CharField(
        label='Наименование группы должностей', source='_post_group_name', read_only=True
    )
    post_name = serializers.CharField(source='_post_name', read_only=True)
    fio = serializers.CharField(source='_fio', read_only=True)
    phone = serializers.CharField(source='_phone', read_only=True)
    email = serializers.CharField(source='_email', read_only=True)
    permissions = serializers.ListSerializer(source='get_permissions', child=serializers.CharField(), read_only=True)
    leader_type = serializers.CharField(read_only=True)
    leader_type_display = serializers.CharField(read_only=True)
    subscribe_distribution_channels = SaleChannelSerializer(many=True, read_only=True)
    functions = UserFunctionsSerializer(many=True, read_only=True)
    sub_users = SubUserSerializer(many=True, read_only=True)
    categories = serializers.SerializerMethodField(label='Категории где он администратор', read_only=True)
    enterprise_struct = UserEnterpriseStructureSerializer(many=True, source='userenterprisestruct_set', read_only=True)

    class Meta:
        model = User
        fields = (
            'id',
            'fio',
            'phone',
            'role',
            'get_role_display',
            'username',
            'email',
            'staff_group_name',
            'post_name',
            'photo',
            'permissions',
            'leader_type',
            'leader_type_display',
            'subscribe_info_message',
            'subscribe_bz',
            'subscribe_distribution_channels',
            'functions',
            'sub_users',
            'categories',
            'enterprise_struct',
        )

    def get_categories(self, user: User):
        user_categories = Category.objects.filter(
            category_users__user=user,
            category_users__type=CategoryUserType.ADMIN,
        ).all()
        if not user_categories:
            return []

        paths = [x.path for x in user_categories]
        q_filters = Q()
        # Фильтры вниз (по детям и самому себе)
        for path in paths:
            q_filters |= Q(path__startswith=path)

        categories = Category.objects.filter(q_filters).order_by('depth')
        tree = SerializeTree(categories).run()
        return tree


class UserEditSerializer(serializers.ModelSerializer):
    enterprise_struct = serializers.PrimaryKeyRelatedField(queryset=EnterpriseStructure.objects.all(), many=True,
                                                           required=False, write_only=True)

    class Meta:
        model = User
        fields = (
            'email',
            'phone',
            'fio',
            'role',
            'subscribe_info_message',
            'subscribe_bz',
            'im_staff',
            'enterprise_struct',
            'photo'
        )

    @transaction.atomic()
    def update(self, instance, validated_data):
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        user = super().update(instance, validated_data)
        user.save_enterprise_structs(enterprise_structs=enterprise_struct, type_=UserEnterpriseStructType.ADMIN_MACRO)
        return user

    def to_representation(self, instance):
        return UserSerializer(instance).data


class CommonUserSerializer(serializers.ModelSerializer):
    """
    Используется в других модулях
    """
    name = serializers.CharField(source='get_field_name')

    class Meta:
        model = User
        fields = (
            'id',
            'fio',
            'username',
            'email',
            'name',
        )


class CommonFullUserSerializer(serializers.ModelSerializer):
    """
    Используется в других модулях (расширеная версия)
    """
    name = serializers.CharField(source='get_field_name')
    post_name = serializers.CharField(source='get_post_name')
    fio = serializers.CharField(source='get_fio')
    email = serializers.CharField(source='get_email')

    class Meta:
        model = User
        fields = (
            'id',
            'fio',
            'username',
            'email',
            'name',
            'post_name',
            'photo'
        )


class ProfileSerializer(serializers.ModelSerializer):
    # custom fields
    post_name = serializers.CharField(source='get_post_name', label='Название должности')
    role = serializers.CharField(label='Роль в ИМ')
    get_role_display = serializers.CharField(label='Роль в ИМ (расшифровка)')
    sub_users = SubUserSerializer(many=True)
    fio = serializers.CharField(source='get_fio', label='ФИО (В приоритете из потока)')
    email = serializers.CharField(source='get_email', label='Email (В приоритете из потока)')
    staff_group_name = serializers.CharField(label='Наименование группы должностей', source='get_staff_group_name')
    phone = serializers.SerializerMethodField(label='Телефон (В приоритете из потока)')
    role_hr = serializers.SerializerMethodField(label='Роль из потока')
    categories = serializers.SerializerMethodField(label='Категории где он администратор')
    enterprise_struct = UserEnterpriseStructureSerializer(many=True, source='userenterprisestruct_set')
    functions = UserFunctionsSerializer(many=True)
    permissions = serializers.ListSerializer(source='get_permissions', child=serializers.CharField())
    leader_type = serializers.CharField(read_only=True)
    leader_type_display = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            # user fields
            'id',
            'username',
            'email',
            'subscribe_info_message',
            'edit_subscribe_info_message',
            'subscribe_bz',
            'im_staff',
            'get_im_staff_display',
            'role',
            'get_role_display',
            # custom fields
            'post_name',
            'photo',
            'leader_type',
            'leader_type_display',
            'sub_users',
            'staff_group_name',
            'fio',
            'phone',
            'role_hr',
            'categories',
            'enterprise_struct',
            'functions',
            'permissions',
            'distribution_channel_codes',
        )

    def get_phone(self, user: User):
        main_leader = user.get_main_leader()
        if main_leader:
            return main_leader.phone
        return user.phone

    def get_role_hr(self, user: User):
        main_leader = user.get_main_leader()
        if main_leader:
            return main_leader.role

    def get_categories(self, user: User):
        user_categories = Category.objects.filter(
            category_users__user=user,
            category_users__type=CategoryUserType.ADMIN,
        ).all()
        if not user_categories:
            return []

        paths = [x.path for x in user_categories]
        q_filters = Q()
        # Фильтры вниз (по детям и самому себе)
        for path in paths:
            q_filters |= Q(path__startswith=path)

        categories = Category.objects.filter(q_filters).order_by('depth')
        tree = SerializeTree(categories).run()
        return tree


class ProfileEditSerializer(serializers.ModelSerializer):
    functions = serializers.PrimaryKeyRelatedField(
        queryset=Function.objects.all(), many=True, required=False, write_only=True
    )
    enterprise_struct = serializers.PrimaryKeyRelatedField(
        queryset=EnterpriseStructure.objects.all(), many=True, required=False, write_only=True
    )
    sub_users = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, required=False, write_only=True
    )

    class Meta:
        model = User
        fields = (
            'subscribe_info_message',
            'edit_subscribe_info_message',
            'subscribe_bz',
            'im_staff',

            'functions',
            'enterprise_struct',

            'distribution_channel_codes',
            'sub_users',
            'photo',
        )

    @transaction.atomic()
    def update(self, instance, validated_data):
        functions = validated_data.pop('functions', None)
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        sub_users = validated_data.pop('sub_users', None)
        user = super().update(instance, validated_data)
        save_nested(FunctionUser, functions, user.id, uniq_reverse=True)
        user.save_subusers(sub_users)
        user.save_enterprise_structs(enterprise_structs=enterprise_struct, type_=UserEnterpriseStructType.SUBSCRIPTION)
        return user


class WelcomeSerializer(ProfileEditSerializer):

    def validate(self, attrs):

        subscribe_info_message = attrs['subscribe_info_message']
        subscribe_bz = attrs['subscribe_bz']
        im_staff = attrs['im_staff']

        if not (subscribe_info_message or subscribe_bz):
            raise ValidationError(
                'Не выбран ни один из вариантов "Подписаться на информационные письма" или "Подписаться на изменения '
                'в базу знаний"'
            )

        if im_staff == UserImStaff.TS:
            attrs['enterprise_struct'] = []

        return super().validate(attrs)


class SetFunctionsSerializer(serializers.Serializer):
    add_functions = serializers.PrimaryKeyRelatedField(queryset=Function.objects.all(), many=True)
    delete_functions = serializers.PrimaryKeyRelatedField(queryset=Function.objects.all(), many=True)
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    def run(self):
        user = self.validated_data['user']
        self._add_functions(self.validated_data['add_functions'], user)
        self._delete_function(self.validated_data['delete_functions'], user)

    def _add_functions(self, functions, user):
        if not functions:
            return
        for function in functions:
            FunctionUser.objects.get_or_create(user=user, function=function)

    def _delete_function(self, functions, user):
        if not functions:
            return
        FunctionUser.objects.filter(user=user, function__in=functions).delete()


class SetSubUsersSerializer(serializers.Serializer):
    add_sub_users = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), many=True)
    delete_sub_users = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), many=True)
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    def run(self):
        user = self.validated_data['user']
        self._add_sub_users(self.validated_data['add_sub_users'], user)
        self._delete_sub_users(self.validated_data['delete_sub_users'], user)

    def _add_sub_users(self, sub_users, user):
        if not sub_users:
            return
        for sub_user in sub_users:
            SubUser.objects.get_or_create(user=user, sub=sub_user)

    def _delete_sub_users(self, sub_users, user):
        if not sub_users:
            return
        SubUser.objects.filter(user=user, sub__in=sub_users).delete()


class UserEnterpriseStructSerializer(serializers.Serializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    enterprise_struct = serializers.PrimaryKeyRelatedField(queryset=EnterpriseStructure.objects.all(), many=True)


class CheckEmailsSerializer(serializers.Serializer):
    emails = serializers.ListField(child=serializers.CharField())


class AuthorFields(serializers.Serializer):
    author_fio = serializers.CharField()
    author_email = serializers.CharField()


class UsersInfoArticlesSerializer(serializers.Serializer):
    status = serializers.CharField()
    get_status_display = serializers.SerializerMethodField(method_name='status_display')
    id = serializers.IntegerField()
    name = serializers.CharField()
    type = serializers.CharField(source="object_type")
    plan_public_date = serializers.DateTimeField()
    create_dt = serializers.DateTimeField()
    is_publish_immediately = serializers.BooleanField()
    first_category_id = serializers.SerializerMethodField()
    unpublished_changes = serializers.BooleanField(read_only=True)

    def status_display(self, obj):
        if obj.get('object_type') == 'info':
            status = dict(InfoMessageStatus.CHOICES)[obj['status']]
        else:
            status = dict(ArticleStatus.CHOICES)[obj['status']]
        return status

    def get_first_category_id(self, obj):
        """Так как аннотация при операции value(), не позволяет сохранить
         гарантированный порядок столбцов(особенность ORM), а это вызывает ошибку
         при операции UNIT, то извлекаю first_category_id таким способом."""
        object_type = obj.get('object_type')
        object_id = obj.get('id')
        q_filter = Q(articles__id=object_id)
        if object_type == 'info':
            q_filter = Q(articles__info_messages__id=object_id)
        category = Category.objects.filter(q_filter).first()
        if category:
            return category.id


class ShortUserSerializer(serializers.ModelSerializer):
    """
    Используется в других модулях
    """
    fio = serializers.CharField(source='get_fio')
    email = serializers.CharField(source='get_email')

    class Meta:
        model = User
        fields = (
            'id',
            'fio',
            'username',
            'email',
        )
