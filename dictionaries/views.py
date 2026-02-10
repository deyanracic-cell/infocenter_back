from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.settings import api_settings

from articles.choices import ArticleType
from articles.models import ArticleCategory, Article
from dictionaries.filters import FunctionAutoCompleteFilter, FunctionListFilter, DictionaryListFilter, \
    CategoryTreeFilter, GeographyFilter
from dictionaries.models import Category, Function, AsuzStatus, AsuzRole, AsuzDeviationTypes, Geography
from dictionaries.serializers import (
    CategoryListSerializer, CategoryEditSerializer, CategoryCreateSerializer, FunctionListSerializer,
    FunctionDetailSerializer, FunctionAutoCompleteSerializer, CategoryDetailSerializer, CategoryFlatListSerializer,
    FunctionCreateEditSerializer, CategoryArticleSerializer, CategorySerializeTree, CategoryChangeSortSerializer,
    CategoryPermissionsSerializer, AsuzDictSerializer, GeographySerializer
)
from sap_hr.models import Store
from utils.permission_objects import CategoryPermissions, ArticlePermissions
from utils.utils import get_paths
from utils.views import MultiSerializerViewSet


class CategoryViewSet(MultiSerializerViewSet):
    queryset = Category.objects.all()
    serializers = {
        'list': CategoryListSerializer,
        'retrieve': CategoryDetailSerializer,
        'create': CategoryCreateSerializer,
        'update': CategoryEditSerializer,
        'partial_update': CategoryEditSerializer,
    }
    objects_permission_class = CategoryPermissions

    def list(self, request, *args, **kwargs):
        """
        Список категорий
        """
        serializer = self.get_serializer(Category.dump_bulk(), many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        """
        Создание категории
        """
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр категории
        """
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование категории
        """
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактироание категории
        """
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление категории
        """
        instance = self.get_object()
        if instance.numchild:
            self.permission_denied(request, 'Есть дочерние категории')
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoryTreeViewSet(MultiSerializerViewSet):
    queryset = Category.objects.all()
    filtersets = {
        'flat': DictionaryListFilter,
        'article_tree': CategoryTreeFilter,
    }
    serializers = {
        'flat': CategoryFlatListSerializer,
    }

    def flat(self, request, *args, **kwargs):
        """
        Список категорий (плоский вид)
        """
        return super().list(request, *args, **kwargs)

    def article_tree(self, request, *args, **kwargs):
        """
        Список категорий (дерево со статьями)
        """
        article_type = self.valid_article_type()
        article_categories_qs = self.get_article_categories_qs(article_type)
        # Группировка статей и извлечение путей до родителей
        article_by_categories = {}
        paths = set()
        article_ids = [item.article_id for item in article_categories_qs]
        permissions_by_article = ArticlePermissions(user=self.request.user).get_permissions(article_ids)
        for article_category in article_categories_qs:
            data = self.get_article_tree_data(article_category)
            data['permissions'] = permissions_by_article.get(article_category.article_id, [])
            # Собираем инфо по статьям и группируем по категориям.
            # Потом это позволить делась вставку в дерево категорий
            article_by_categories.setdefault(article_category.category_id, []).append(data)
            # Собираем пути. Чтобы отобразить родительские категории
            paths.update(
                get_paths(
                    article_category.category.path,
                    article_category.category.depth,
                    article_category.category.steplen,
                    exclude_self=False
                )
            )
        # Категории.
        queryset = self.filter_queryset(self.get_queryset())  # models Category
        categories_qs = queryset.order_by('depth')
        if article_type:
            categories_qs = categories_qs.filter(path__in=paths)
        category_ids = [item.id for item in categories_qs]
        permissions_by_category = CategoryPermissions(user=self.request.user).get_permissions(category_ids)
        # Сериализация дерева
        tree = CategorySerializeTree(categories_qs, article_by_categories, permissions_by_category).run()
        return Response(tree)

    def get_article_categories_qs(self, article_type):
        """
        Возвращает связку статей и категорий

        так же определяет какие статьи доступны пользователю
        """
        article_categories_qs = ArticleCategory.objects.filter(
            article__is_delete=False,
            # В дереве отображать только доступные статьи
            article_id__in=Article.objects.filter_permission(self.request.user).values_list('id', flat=True),
        ).select_related('article', 'category')
        if article_type:
            article_categories_qs = article_categories_qs.filter(article__type=article_type)
        return article_categories_qs

    def get_article_tree_data(self, article_category: 'ArticleCategory'):
        return {
            'id': article_category.article_id,
            'data': CategoryArticleSerializer(article_category).data,
            'children': []
        }

    def valid_article_type(self):
        article_type = self.request.GET.get('article_type')
        if article_type and article_type not in ArticleType.ITEMS:
            raise ValidationError({'article_type': ['Нет среди допустимых значений']}, code='invalid')
        return article_type


class FunctionViewSet(MultiSerializerViewSet):
    queryset = Function.objects.all()
    filtersets = {
        'list': FunctionListFilter,
    }
    serializers = {
        'list': FunctionListSerializer,
        'retrieve': FunctionDetailSerializer,
        'create': FunctionCreateEditSerializer,
        'update': FunctionCreateEditSerializer,
        'partial_update': FunctionCreateEditSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список функций
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание функции
        """
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр функции
        """
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование функции
        """
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактироание функции
        """
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление функции
        """
        instance = self.get_object()
        error_msg = None
        if instance.articles.exists():
            error_msg = 'Есть привязка к статьям'
        if instance.news.exists():
            error_msg = 'Есть привязка к новостям'
        if instance.info_messages.exists():
            error_msg = 'Есть привязка к инфо письмам'

        if error_msg:
            raise ValidationError({api_settings.NON_FIELD_ERRORS_KEY: [error_msg]}, code='invalid')

        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FunctionAutoCompleteView(ListAPIView):
    """
    Список функция для автокомплита
    """
    queryset = Function.objects.all()
    filterset_class = FunctionAutoCompleteFilter
    serializer_class = FunctionAutoCompleteSerializer


class CategoryChangeSortViewSet(MultiSerializerViewSet):
    queryset = Category.objects.none()

    serializers = {
        'change_sort': CategoryChangeSortSerializer,
    }

    def change_sort(self, request, *args, **kwargs):
        serializer = CategoryChangeSortSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        self._save_sorts(serializer.validated_data)
        return Response('ok')

    def _save_sorts(self, items):
        category_list = []
        for item in items:
            if not item.get('article_id'):
                qs = Category.objects.filter(pk=item['category_id'])
                category_list.append(item['category_id'])
            else:
                qs = ArticleCategory.objects.filter(article_id=item['article_id'], category_id=item['category_id'])
            qs.update(sort_order=item['sort_order'])
        Category.objects.make_sort(category_list)


class CategoryPermissionsViewSet(MultiSerializerViewSet):
    queryset = Category.objects.none()

    serializers = {
        'permissions': CategoryPermissionsSerializer
    }

    def permissions(self, request, *args, **kwargs):
        """
        Права для категорий
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids = serializer.validated_data['ids']
        data = CategoryPermissions(user=request.user).get_permissions(ids=ids)
        return self.get_response(data=data)


class DistributionChannelCodesView(MultiSerializerViewSet):
    queryset = Store.objects.all()

    def list(self, request, *args, **kwargs):
        """
        Справочник кодов канала сбыта
        """
        results = list(Store.objects.distinct().values_list(
            'distribution_channel_code', flat=True
        ).order_by('distribution_channel_code'))
        return Response(dict(results=results))


class CategoryFixTreeViewSet(MultiSerializerViewSet):
    queryset = Category.objects.all()

    def fix_tree(self, request, *args, **kwargs):
        """
        Пофиксить пути дерева категорий
        """
        Category.fix_tree(fix_paths=True)
        return Response()


class AsuzRoleViewSet(MultiSerializerViewSet):
    serializers = {
        'list': AsuzDictSerializer,
    }
    queryset = AsuzRole.objects.active()


class AsuzDeviationTypesViewSet(MultiSerializerViewSet):
    serializers = {
        'list': AsuzDictSerializer,
    }
    queryset = AsuzDeviationTypes.objects.active()


class AsuzStatusViewSet(MultiSerializerViewSet):
    serializers = {
        'list': AsuzDictSerializer,
    }
    queryset = AsuzStatus.objects.active()


class GeographyViewSet(MultiSerializerViewSet):
    filterset_class = GeographyFilter
    serializers = {
        'list': GeographySerializer,
    }
    queryset = Geography.objects.active()
