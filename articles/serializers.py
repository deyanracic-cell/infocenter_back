from django.db import transaction
from rest_framework import serializers
from rest_framework.generics import get_object_or_404

from approvals.choices import ApprovalRole
from approvals.models import Approval
from articles.choices import ArticleAccess
from articles.models import Article, ArticleComment, ArticleAttachment, New, TestAnswer, TestQuestion
from articles.models import ArticleCourse, ArticleLocking
from dictionaries.models import Function, CategoryUser, Category
from info_messages.models import InfoMessage
from notifications.models import Notification
from sap_hr.choices import NodeTypeEnterprise
from sap_hr.models import EnterpriseStructure
from users.serializers import AuthorMixin, CommonFullUserSerializer, AuthorFields, CommonUserSerializer
from users.serializers import ShortUserSerializer
from utils.permission_objects import ArticleCommentPermissions
from utils.serializers import RecursiveField, get_write_only_extra, FavouriteFields, ViewFields, CommentFields, \
    LikeFields


class ArticleEnterpriseStructureSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnterpriseStructure
        fields = ['id', 'name', 'sap_code', 'type', 'get_type_display']


class ArticlePostGroupSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='postgroup.id')
    name = serializers.CharField(source='postgroup.name')


class ApprovalSerializer(serializers.ModelSerializer):
    user = CommonFullUserSerializer()
    author = CommonFullUserSerializer()

    class Meta:
        model = Approval
        fields = (
            'id',
            'role',
            'get_role_display',
            'status',
            'get_status_display',
            'user',
            'author',
            'create_dt',
            'need_approval',
        )


class ApprovalEditSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    role = serializers.ChoiceField(choices=ApprovalRole.ARTICLE_CHOICES)

    class Meta:
        model = Approval
        fields = (
            'id',
            'user',
            'role',
            'need_approval',
        )


class ArticleCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name', )


class ArticleFunction(serializers.ModelSerializer):
    class Meta:
        model = Function
        fields = ('id', 'name', )


class ArticleAttachmentSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = ArticleAttachment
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


class CoursesAuthorSerializer(CommonUserSerializer):
    class Meta(CommonUserSerializer.Meta):
        fields = [
            'fio',
            'id'
        ]


class ArticleCourseSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source='name')
    author = CoursesAuthorSerializer(read_only=True)
    link = serializers.URLField(max_length=500)

    class Meta:
        model = ArticleCourse
        fields = [
            'id',
            'title',
            'link',
            'create_dt',
            'author'
        ]


class TestAnswerEditSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = TestAnswer
        fields = (
            'id',
            'is_true',
            'answer',
            'order_num',
        )


class ArticleTestQuestionListSerializer(serializers.ModelSerializer):
    answers = TestAnswerEditSerializer(many=True, read_only=True, source='test_answers')
    postgroup = serializers.ListSerializer(
        source='post_group_ids', child=serializers.IntegerField(),
        read_only=True
    )
    author = CoursesAuthorSerializer(read_only=True)

    class Meta:
        model = TestQuestion
        fields = (
            'id',
            'create_dt',
            'author',
            'question',
            'type',
            'postgroup',
            'answer_type',
            'answers'
        )


class TestQuestionListSerializer(ArticleTestQuestionListSerializer):
    class Meta:
        model = TestQuestion
        fields = (
            'id',
            'article_id',
            'create_dt',
            'author',
            'question',
            'type',
            'postgroup',
            'answer_type',
            'answers'
        )


class TestQuestionCreateEditSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)
    answers = TestAnswerEditSerializer(many=True, write_only=True)
    postgroup = serializers.ListSerializer(
        required=False, write_only=True, child=serializers.IntegerField()
    )

    class Meta:
        model = TestQuestion
        fields = (
            'id',
            'question',
            'type',
            'postgroup',
            'answer_type',
            'answers',
        )


class ArticleListSerializer(serializers.ModelSerializer):
    first_category_id = serializers.IntegerField()
    first_category_name = serializers.CharField()
    unpublished_changes = serializers.BooleanField(read_only=True)

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'type',
            'status',
            'get_status_display',
            'first_category_id',
            'change_dt',
            'first_category_name',
            'unpublished_changes'
        )


class RelatedInfoMessage(serializers.ModelSerializer):
    class Meta:
        model = InfoMessage
        fields = [
            'id',
            'about'
        ]


class NextPrevSerializer(serializers.ModelSerializer):
    first_category_id = serializers.IntegerField()

    class Meta:
        model = Article
        fields = (
            'id',
            'first_category_id'
        )


class ArticleDetailSerializer(
    LikeFields,
    CommentFields,
    ViewFields,
    FavouriteFields,
    serializers.ModelSerializer
):
    author = CommonFullUserSerializer()
    change_last_user = CommonFullUserSerializer()
    experts = ApprovalSerializer(many=True, source='approvals')
    functions = ArticleFunction(many=True)
    attachments = serializers.SerializerMethodField(method_name='get_attachments')
    categories = ArticleCategorySerializer(many=True)
    enterprise_struct = ArticleEnterpriseStructureSerializer(many=True, source='enterprise_structures')
    postgroup = serializers.SerializerMethodField()

    controller = CommonFullUserSerializer()
    courses = ArticleCourseSerializer(many=True)
    questions = ArticleTestQuestionListSerializer(many=True, source='test_questions', )
    first_category_id = serializers.IntegerField()
    unpublished_changes = serializers.BooleanField(read_only=True)
    related_info_messages = RelatedInfoMessage(many=True)
    next = NextPrevSerializer(read_only=True)
    prev = NextPrevSerializer(read_only=True)

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'type',
            'content_html',
            'status',
            'get_status_display',
            'access',
            'distribution_channel_codes',

            'author',
            'change_last_user',
            'controller',
            'date_check',

            'experts',
            'functions',
            'categories',
            'attachments',
            'enterprise_struct',
            'postgroup',

            'create_dt',
            'change_dt',

            'views_count',
            'likes_count',
            'dislikes_count',
            'comments_count',
            'my_like',
            'my_dislike',
            'my_favourite',
            'courses',
            'questions',
            'is_director_encyclopedia',
            'is_salesman_encyclopedia',
            'first_category_id',
            'is_secret',
            'unpublished_changes',
            'related_info_messages',
            'next',
            'prev'
        )

    def get_postgroup(self, instance: Article):
        post_groups = instance.articlepostgroup_set.all().order_by(
            'postgroup__sort_order'
        ).prefetch_related('postgroup')
        return ArticlePostGroupSerializer(post_groups, many=True).data

    def get_attachments(self, instance: InfoMessage):
        user = self.context['request'].user
        qs = instance.attachments.available(
            user=user,
            is_admin_category=user.is_admin_article_categories(instance)
        )
        return ArticleAttachmentSerializer(qs, many=True).data


class FunctionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')


class ArticleFavouritesListSerializer(
    serializers.ModelSerializer,
    LikeFields,
    ViewFields,
    FavouriteFields,
    AuthorFields
):
    functions = FunctionSerializer(read_only=True, many=True)
    author = CommonFullUserSerializer()
    type_name = serializers.SerializerMethodField()
    plan_public_date = serializers.SerializerMethodField()
    article = serializers.SerializerMethodField()
    info_message = serializers.SerializerMethodField()
    first_category_id = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'type',
            'type_name',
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

    def get_first_category_id(self, article: Article):
        category = article.categories.first()
        if category:
            return category.id

    def get_plan_public_date(self, article):
        return ''

    def get_article(self, article):
        return ''

    def get_info_message(self, article):
        return ''

    def get_type_name(self, article):
        if not article.is_project():
            return 'Изменения в базе знаний'
        else:
            return 'Проект'


class NewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = New
        fields = (
            'access_type',
            'content_html',
            'geography',
            'is_send_my_work',
            'is_view',
            'plan_public_date',
            'recipient',
            'title',
            'functions',
        )


class ArticleCreateEditSerializer(AuthorMixin, serializers.ModelSerializer):
    attachments = ArticleAttachmentSerializer(many=True, required=False, write_only=True)
    experts = ApprovalEditSerializer(many=True, required=False, write_only=True)
    categories = serializers.ListSerializer(required=False, write_only=True, child=serializers.IntegerField())
    news_create = NewCreateSerializer(many=True, required=False, write_only=True)
    enterprise_struct = serializers.ListSerializer(required=False, write_only=True, child=serializers.IntegerField())
    postgroup = serializers.ListSerializer(required=False, write_only=True, child=serializers.IntegerField())
    courses = ArticleCourseSerializer(many=True, write_only=True, required=False)
    questions = TestQuestionCreateEditSerializer(many=True, source='test_questions', write_only=True, required=False)
    is_director_encyclopedia = serializers.BooleanField(write_only=True)
    is_salesman_encyclopedia = serializers.BooleanField(write_only=True)

    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'content_html',
            'type',
            'access',
            'distribution_channel_codes',

            'categories',
            'functions',

            'experts',
            'attachments',
            'news_create',
            'enterprise_struct',
            'postgroup',
            'courses',
            'questions',
            'is_director_encyclopedia',
            'is_salesman_encyclopedia',
            'is_secret'
        )
        extra_kwargs = get_write_only_extra(fields)

    @transaction.atomic()
    def create(self, validated_data):
        user = self.get_request_user()
        courses = validated_data.pop('courses', None)
        questions = validated_data.pop('test_questions', None)
        attachments = validated_data.pop('attachments', None)
        experts = validated_data.pop('experts', None)
        news_create = validated_data.pop('news_create', None)
        categories = validated_data.pop('categories', None)
        # Извлечение оргструктуры из данных запроса, т.к. их нет в модели
        # и сериализация не пройдет
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        postgroup = validated_data.pop('postgroup', None)
        if not postgroup:
            raise serializers.ValidationError(dict(postgroup='Хотябы одна должность должна быть заполнена'))
        # Администратор всех категорий статьи
        CategoryUser.check_admin_all_categories(categories, user)
        article = super().create(validated_data)
        self._create_news(news_create, article, user)
        article._save_objects(ArticleAttachment, attachments)
        article._save_categories(categories)
        article.save_approvals(experts, user)
        article._save_courses(courses, user)
        article._save_questions(questions, user)

        # Костыль. Автоподставление верхнего уровня. Когда выбрано доступно всем
        if validated_data.get('access') == ArticleAccess.ALL:
            enterprise_struct = EnterpriseStructure.objects.filter(
                type=NodeTypeEnterprise.RETAIL_CHAIN
            ).values_list('id', flat=True)
        article._save_enterprise_struct(enterprise_struct)  # привязка текущей статьи к орг. структуре
        article._save_postgroup(postgroup)
        article.create_history_status(create_user=user)
        return article

    @transaction.atomic()
    def update(self, instance, validated_data):
        user = self.get_request_user()
        validated_data.pop('author', None)  # Автора не обновляем
        courses = validated_data.pop('courses', None)
        questions = validated_data.pop('test_questions', None)
        attachments = validated_data.pop('attachments', None)
        experts = validated_data.pop('experts', None)
        categories = validated_data.pop('categories', None)
        enterprise_struct = validated_data.pop('enterprise_struct', None)
        postgroup = validated_data.pop('postgroup', None)
        if isinstance(postgroup, list) and len(postgroup) == 0:
            raise serializers.ValidationError(dict(postgroup='Хотя бы одна должность должна быть заполнена'))
        # Администратор всех категорий статьи
        CategoryUser.check_admin_all_categories(categories, user)
        article = super().update(instance, validated_data)
        article._save_objects(ArticleAttachment, attachments)
        article.save_approvals(experts, user)
        article._save_categories(categories)
        article._save_courses(courses, user)
        article._save_questions(questions, user)
        # Костыль. Автоподставление верхнего уровня. Когда выбрано доступно всем
        if validated_data.get('access') == ArticleAccess.ALL:
            enterprise_struct = EnterpriseStructure.objects.filter(
                type=NodeTypeEnterprise.RETAIL_CHAIN
            ).values_list('id', flat=True)
        article._save_enterprise_struct(enterprise_struct)
        article._save_postgroup(postgroup)
        return article

    def _create_news(self, new_data_list, article, user):
        """
        Создание новостей
        """
        if new_data_list is None:
            return
        for new_data in new_data_list:
            new_functions = new_data.pop('functions')
            new_data['article'] = article
            new_data['author'] = user
            new_data['change_last_user'] = user
            new = New(**new_data)
            new.save()
            new.functions.set(new_functions)


class ArticleAutoCompleteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = ('id', 'title', )


class ArticleCommentSerializer(serializers.ModelSerializer):
    user = CommonFullUserSerializer()
    comments = RecursiveField(many=True, required=False)
    is_edit = serializers.BooleanField(source='get_is_edit')

    class Meta:
        model = ArticleComment
        fields = (
            'id',
            'comment',
            'create_dt',
            'parent_id',
            'is_admin_chat',
            'is_system',

            'is_edit',
            'user',
            'comments',
        )


class ArticleCommentCreateSerializer(serializers.ModelSerializer):
    create_dt = serializers.DateTimeField(read_only=True)
    user = CommonFullUserSerializer(read_only=True)
    is_edit = serializers.BooleanField(source='get_is_edit', read_only=True)
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = ArticleComment
        fields = (
            'id',
            'comment',
            'is_admin_chat',
            'parent',
            'create_dt',
            'user',
            'is_edit',
            'permissions'
        )

    def get_permissions(self, obj):
        user = self.context['request'].user
        permissions = ArticleCommentPermissions(user).get_permissions([obj.id])
        return permissions.get(obj.id)

    def validate(self, attrs):
        article = get_object_or_404(Article, pk=self.context['request'].parser_context['kwargs']['pk'])
        parent = attrs.get('parent')
        if parent and parent.article_id != article.id:
            raise serializers.ValidationError(dict(parent='Новость родителя отличается'))
        attrs.update(
            dict(
                user=self.context['request'].user,
                article=article,
            )
        )
        return super().validate(attrs)

    def create(self, validated_data):
        user = self.context['request'].user
        instance: ArticleComment = super().create(validated_data)
        Notification.objects.notify_about_comment(
            instance, request_user_id=user.id
        )
        if instance.is_admin_chat and instance.article_id:
            instance.send_comment_email_notification(user)
        return instance


class ArticleCommentUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArticleComment
        fields = (
            'comment',
        )


class ArticleAgreedSerializer(serializers.Serializer):
    approval_id = serializers.IntegerField(min_value=1, label='Ид согласования')


class ArticleOnActualizationSerializer(serializers.Serializer):
    comment = serializers.CharField()


class ArticlePermissionsSerializer(serializers.Serializer):
    ids = serializers.ListSerializer(child=serializers.IntegerField())


class TestAnswerDetailSerializer(serializers.ModelSerializer):

    class Meta:
        model = TestAnswer
        fields = (
            'id',
            'is_true',
            'answer',
            'order_num',
        )


class TestQuestionDetailSerializer(serializers.ModelSerializer):
    author_fio = serializers.CharField()
    answers = TestAnswerDetailSerializer(many=True, source='test_answers')

    class Meta:
        model = TestQuestion
        fields = (
            'id',
            'article_id',
            'question',
            'type',
            'answer_type',
            'test_seconds',
            'create_dt',

            'author_fio',
            'answers',
        )


class ArticleShortSerializer(serializers.ModelSerializer):
    first_category_id = serializers.IntegerField()

    class Meta:
        model = Article
        fields = ('id', 'title', 'first_category_id')


class ArticleMediaSerializer(serializers.ModelSerializer):
    """Article media serializer"""

    article = ArticleShortSerializer()

    class Meta:
        model = ArticleAttachment
        fields = (
            'id',
            'url',
            'name',
            'format',
            'size',
            'article',
        )


class LoadAccessListSerializer(serializers.Serializer):
    codes = serializers.ListField(child=serializers.CharField(max_length=15), allow_null=True, allow_empty=True)


class ArticleLockingSerializer(serializers.ModelSerializer):
    user = ShortUserSerializer(read_only=True)

    class Meta:
        model = ArticleLocking
        fields = [
            'user',
            'create_dt',
        ]

    def create(self, validated_data):
        user = self.context['request'].user
        article = get_object_or_404(Article.objects.active(), id=self.context['view'].kwargs.get('pk'))
        lockers = article.lockers.select_for_update().all()
        with transaction.atomic():
            lockers.delete()
            instance = ArticleLocking.objects.create(
                user=user,
                article=article
            )
        return instance
