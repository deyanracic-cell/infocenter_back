from rest_framework import serializers

from articles.models import New, Article
from dictionaries.models import Function
from dictionaries.models import Geography
from dictionaries.serializers import GeographySerializer
from info_messages.models import InfoMessage
from sap_hr.models import EnterpriseStructure, PostGroup
from temp_storage.serializers import S3FileSerializer
from users.serializers import AuthorMixin, ChangeUserMixin, CommonFullUserSerializer
from utils.serializers import LikeFields, ViewFields, FavouriteFields


class TypeNameMixin(serializers.Serializer):
    """
    Тип новости, кастомный

    # todo: вынести в модель и указать source!!
    """
    type_name = serializers.SerializerMethodField()

    def get_type_name(self, new: New):
        """
        Тип новости

        Текст = “Изменения в базе знаний“ (если новость привязана к статье типа “Статья“)
        Текст = “Проект“ (если новость привязана к статье типа “Проект“)
        Текст = “Информационное письмо“ (если новость привязана к инф. письму)
        Текст = “Новость“ (если новость не привязана ни к статье, ни к инф. письму)
        """

        if new.article_id:
            if not new.article.is_project():
                return 'Изменения в базе знаний'
            else:
                return 'Проект'

        if new.info_message_id:
            return 'Информационное письмо'

        return 'Новость'


class NewArticleSerializer(serializers.ModelSerializer):
    """
    Статья (для новости)
    """
    categories = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'type',
            'categories',
        )

    def get_categories(self, article: Article):
        return [x.category_id for x in article.article_categories.all()]


class InfoMessageSerializer(serializers.ModelSerializer):
    """
    Инфо-сообщение (для списка новостей)
    """
    class Meta:
        model = InfoMessage
        fields = (
            'id',
            'about',
            'content_html',
        )


class NewFunction(serializers.ModelSerializer):
    file = S3FileSerializer()

    class Meta:
        model = Function
        fields = (
            'id',
            'name',
            'file',
        )


class NewListSerializer(TypeNameMixin, LikeFields, ViewFields, serializers.ModelSerializer):
    author = CommonFullUserSerializer()
    geography = serializers.CharField(source='get_geography_key')

    class Meta:
        model = New
        fields = (
            'id',
            'author',
            'title',
            'create_dt',
            'plan_public_date',
            'is_view',
            'access_type',
            'content_html',
            'type_name',
            'geography',
            'likes_count',
            'dislikes_count',
            'views_count',
            'my_like',
            'my_dislike',
        )


class NewCreateSerializer(AuthorMixin, serializers.ModelSerializer):
    # todo: address и is_view_my_work не хватает
    functions = serializers.PrimaryKeyRelatedField(many=True, queryset=Function.objects.all(), required=False)
    geography_id = serializers.PrimaryKeyRelatedField(
        queryset=Geography.objects.active(), required=False, source='geography')
    geography = serializers.CharField(source='get_geography_key', read_only=True)
    enterprise_struct = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(), source='enterprise_structures')
    postgroup = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(), source='post_groups')

    class Meta:
        model = New
        fields = (
            'id',
            'title',
            'article',
            'recipient',
            'content_html',
            'is_view',
            'is_send_my_work',
            'geography',
            'geography_id',
            'access_type',
            'functions',
            'plan_public_date',
            'access',
            'distribution_channel_codes',
            'enterprise_struct',
            'postgroup'
        )
        extra_kwargs = {
            'title': {'help_text': 'Заголовок'},
            'article': {'help_text': 'Статья'},
            'content_html': {'help_text': 'Описание'},
            'geography': {'help_text': 'География'},
            'access_type': {'help_text': 'Тип доступа'},
            'is_view': {'help_text': 'Отображать в ленте новостей'},
            'plan_public_date': {'help_text': 'Дата и время публикации'},
        }

    def create(self, validated_data):
        enterprise_struct = validated_data.pop('enterprise_structures', None)
        post_groups = validated_data.pop('post_groups', None)
        instance = super().create(validated_data)
        instance._save_enterprise_struct(enterprise_struct)
        instance._save_postgroup(post_groups)
        return instance

    def to_representation(self, instance):
        self.fields['enterprise_struct'] = NewsEnterpriseStructureSerializer(
            many=True, source='enterprise_structures'
        )
        self.fields['postgroup'] = NewsPostGroupSerializer(
            many=True, source='post_groups'
        )
        obj = super().to_representation(instance)
        return obj


class NewsEnterpriseStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnterpriseStructure
        fields = ['id', 'name', 'sap_code', 'type', 'get_type_display']


class NewsPostGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostGroup
        fields = ['id', 'name',]


class NewDetailSerializer(serializers.ModelSerializer, LikeFields, ViewFields):
    author = CommonFullUserSerializer()
    change_last_user = CommonFullUserSerializer()
    article = NewArticleSerializer()
    functions = NewFunction(many=True)
    geography_full = GeographySerializer(source='geography')
    geography = serializers.CharField(source='get_geography_key')
    enterprise_struct = NewsEnterpriseStructureSerializer(many=True, source='enterprise_structures')
    postgroup = NewsPostGroupSerializer(many=True, source='post_groups')

    class Meta:
        model = New
        fields = (
            'id',
            'article',
            'title',
            'content_html',
            'recipient',
            'is_view',
            'is_send_my_work',
            'geography',
            'geography_full',
            'access_type',
            'author',
            'change_last_user',
            'plan_public_date',
            'create_dt',
            'change_dt',
            'functions',
            'likes_count',
            'dislikes_count',
            'views_count',
            'my_like',
            'my_dislike',
            'access',
            'distribution_channel_codes',
            'enterprise_struct',
            'postgroup'
        )


class NewEditSerializer(ChangeUserMixin, serializers.ModelSerializer):
    functions = serializers.PrimaryKeyRelatedField(many=True, queryset=Function.objects.all(), required=False)
    enterprise_struct = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(),
        source='enterprise_structures',
    )
    postgroup = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField(),
        source='post_groups'
    )

    class Meta:
        model = New
        fields = (
            'id',
            'title',
            'article',
            'recipient',
            'content_html',
            'is_view',
            'is_send_my_work',
            'geography',
            'plan_public_date',
            'access_type',
            'functions',
            'access',
            'distribution_channel_codes',
            'enterprise_struct',
            'postgroup'
        )
        extra_kwargs = NewCreateSerializer.Meta.extra_kwargs

    def update(self, instance, validated_data):
        enterprise_struct = validated_data.pop('enterprise_structures', None)
        post_groups = validated_data.pop('post_groups', None)
        instance = super().update(instance, validated_data)
        if not self.partial:
            instance._save_enterprise_struct(enterprise_struct)
            instance._save_postgroup(post_groups)
        return instance

    def to_representation(self, instance):
        self.fields['enterprise_struct'] = NewsEnterpriseStructureSerializer(
            many=True, source='enterprise_structures'
        )
        self.fields['postgroup'] = NewsPostGroupSerializer(
            many=True, source='post_groups'
        )
        obj = super().to_representation(instance)
        return obj


class NewTapeSerializer(TypeNameMixin, LikeFields, ViewFields, FavouriteFields, serializers.ModelSerializer):
    functions = NewFunction(many=True)
    article = NewArticleSerializer()
    info_message = InfoMessageSerializer()
    author = CommonFullUserSerializer()
    geography_full = GeographySerializer(source='geography')
    geography = serializers.CharField(source='get_geography_key')

    class Meta:
        model = New
        fields = (
            'id',
            'title',
            'type_name',
            'access_type',
            'geography',
            'geography_full',
            'recipient',
            'create_dt',
            'change_dt',
            'content_html',
            'plan_public_date',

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


class FunctionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')
