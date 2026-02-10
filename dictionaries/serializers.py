from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from dictionaries.choices import CategoryUserType
from dictionaries.models import Category, Function
from info_messages.models import InfoMessage
from temp_storage.models import S3File
from temp_storage.serializers import S3FileSerializer
from users.models import User
from users.serializers import AuthorMixin, ChangeUserMixin, CommonFullUserSerializer
from utils.serializers import RecursiveField
from utils.utils import SerializeTree


class CategoryParentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = (
            'id',
            'name',
            'change_dt',
            'create_dt',
        )


class CategoryArticleSerializer(serializers.Serializer):
    id = serializers.IntegerField(source='article.id')
    type = serializers.CharField(source='article.type')
    name = serializers.CharField(source='article.title')
    create_dt = serializers.CharField(source='article.create_dt')
    change_dt = serializers.CharField(source='article.change_dt')
    sort_order = serializers.IntegerField()


class CategoryInfoMessage(serializers.ModelSerializer):

    class Meta:
        model = InfoMessage
        fields = (
             'id',
             'title_img',
             'about',
        )


class CategoryDataSerializer(serializers.Serializer):
    id = serializers.CharField(required=False)
    name = serializers.CharField()
    type = serializers.CharField(default='category')
    create_dt = serializers.DateTimeField()
    change_dt = serializers.DateTimeField()
    sort_order = serializers.IntegerField()


class CategoryListSerializer(serializers.Serializer):
    data = CategoryDataSerializer()
    id = serializers.IntegerField()
    children = RecursiveField(many=True, required=False)


class CategoryTreeSerializer(serializers.Serializer):
    data = CategoryDataSerializer()
    id = serializers.IntegerField()
    children = RecursiveField(many=True, required=False)
    # articles = CategoryArticleSerializer(many=True)


class CategoryFlatListSerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ('id', 'name')


class CategoryCreateSerializer(AuthorMixin, serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    parent_category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), many=False, write_only=True, required=False
    )
    name = serializers.CharField()
    administrators = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, allow_empty=True, required=False
    )
    experts = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, allow_empty=True, required=False
    )

    def create(self, validated_data):
        parent_category = validated_data.pop('parent_category', None)
        administrators = validated_data.pop('administrators', None)
        experts = validated_data.pop('experts', None)
        if parent_category:
            category = parent_category.add_child(**validated_data)
        else:
            category = Category.add_root(**validated_data)
        category.update_category_users(administrators, CategoryUserType.ADMIN, self.get_request_user())
        category.update_category_users(experts, CategoryUserType.EXPERT, self.get_request_user())
        return category

    def validate(self, attrs):
        if 'parent_category' in attrs:
            parent_category = attrs['parent_category']  # type: Category
            is_valid_name = not Category.objects.filter(
                depth=parent_category.depth + 1,
                name=attrs['name'],
                path__startswith=parent_category.path,
            ).exists()
        else:
            is_valid_name = not Category.objects.filter(depth=1, name=attrs['name']).exists()

        if not is_valid_name:
            raise ValidationError(dict(name='Название категории уже существует'))

        return super().validate(attrs)


class CategoryDetailSerializer(AuthorMixin, serializers.ModelSerializer):
    author = CommonFullUserSerializer()
    change_last_user = CommonFullUserSerializer()
    articles = serializers.SerializerMethodField()
    parent_category = CategoryParentSerializer(source='get_parent')
    administrators = serializers.SerializerMethodField()
    experts = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = (
            'id',
            'name',
            'change_dt',
            'create_dt',
            'author',
            'change_last_user',
            'parent_category',

            'articles',
            'administrators',
            'experts',
        )

    def get_articles(self, category: Category):
        user = self.get_request_user()
        qs = category.active_category_articles.filter_permission(user).distinct()
        return CategoryArticleSerializer(qs, many=True).data

    def get_info_messages(self, category: Category):
        user = self.get_request_user()
        qs = category.active_info_messages.filter_permission(user).distinct()
        return CategoryInfoMessage(qs, many=True).data

    def get_administrators(self, category: Category):
        return [
            CommonFullUserSerializer(item.user).data
            for item in category.category_users.all()
            if item.type == CategoryUserType.ADMIN
        ]

    def get_experts(self, category: Category):
        return [
            CommonFullUserSerializer(item.user).data
            for item in category.category_users.all()
            if item.type == CategoryUserType.EXPERT
        ]


class CategoryEditSerializer(ChangeUserMixin, serializers.ModelSerializer):
    parent_category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), write_only=True, required=False, allow_null=True
    )
    name = serializers.CharField()
    administrators = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, allow_empty=True, required=False
    )
    experts = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), many=True, write_only=True, allow_empty=True, required=False
    )

    class Meta:
        model = Category
        fields = ('name', 'parent_category', 'administrators', 'experts')

    def update(self, category, validated_data):
        administrators = validated_data.pop('administrators', None)
        experts = validated_data.pop('experts', None)
        category = self.move_instance(category, validated_data)
        category = super().update(category, validated_data)
        category.update_category_users(administrators, CategoryUserType.ADMIN, self.get_request_user())
        category.update_category_users(experts, CategoryUserType.EXPERT, self.get_request_user())
        return category

    def move_instance(self, instance, validated_data):
        if 'parent_category' not in validated_data:
            return instance
        parent_category = validated_data.pop('parent_category')

        query = Category.objects.exclude(path__startswith=instance.path)
        if parent_category and not query.filter(pk=parent_category.pk).exists():
            raise ValidationError('Нельзя указать в качестве родителя дочернюю категорию', 'parent_category')

        if instance.get_parent() != parent_category:
            if parent_category:
                instance.move(parent_category, 'last-child')
            else:
                parent_category = Category.objects.filter(depth=1).first()
                instance.move(parent_category, 'last-sibling')
            instance = Category.objects.filter(pk=instance.pk).first()
        return instance


class FunctionListSerializer(serializers.ModelSerializer):
    file = S3FileSerializer()

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')


class FunctionDetailSerializer(FunctionListSerializer):
    pass


class FunctionCreateEditSerializer(serializers.ModelSerializer):
    file = S3FileSerializer(required=False, allow_null=True)

    class Meta:
        model = Function
        fields = ('id', 'name', 'file')

    def create(self, validated_data):
        file_data = validated_data.pop('file', None)
        validated_data['file_id'] = self.get_file_id(file_data)
        function = super().create(validated_data)
        return function

    def update(self, instance, validated_data):
        file_data = validated_data.pop('file', None)
        validated_data['file_id'] = self.get_file_id(file_data)
        function = super().update(instance, validated_data)
        return function

    def get_file_id(self, data):
        if not data:
            return
        if 'id' in data:
            return data['id']
        file = S3File(**data)
        file.save()
        return file.id


class FunctionAutoCompleteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Function
        fields = ('id', 'name')


class CategorySerializeTree(SerializeTree):

    def __init__(self, items, articles_by_category_id, permissions_by_category) -> None:
        self.articles_by_category_id = articles_by_category_id
        self.permissions_by_category = permissions_by_category
        super().__init__(items)

    def get_new_object(self, item):
        new_object = super().get_new_object(item)
        new_object['children'] += self.articles_by_category_id.get(item.pk, [])
        new_object['permissions'] = self.permissions_by_category.get(item.id, [])
        return new_object


class CategoryChangeSortSerializer(serializers.Serializer):
    category_id = serializers.IntegerField(min_value=1)
    article_id = serializers.IntegerField(required=False, min_value=1, allow_null=True)
    sort_order = serializers.IntegerField(min_value=0)


class CategoryPermissionsSerializer(serializers.Serializer):
    ids = serializers.ListSerializer(child=serializers.IntegerField())


class AsuzDictSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    value = serializers.CharField()


class GeographySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    key = serializers.CharField()
    name = serializers.CharField()
    short_name = serializers.CharField()
