from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView, status
from rest_framework.viewsets import ModelViewSet

from articles.choices import LikeType
from utils.permission_objects import CategoryPermissions, ArticlePermissions, InfoMessagePermissions, UserPermissions


class SetPermissionViewMixin:
    # Класс для получения прав на объекты
    objects_permission_class = None  # type: BasePermission
    # Кастомные права. Проверяются при событии
    custom_permissions = {}

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        if self.objects_permission_class is not None:
            self.set_permission_result_many(response)
        return response

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        if self.objects_permission_class is not None:
            self.set_permission_result(response)
        return response

    def set_permission_result(self, response):
        id_ = response.data['id']
        permissions = self.objects_permission_class(user=self.request.user).get_permissions([id_])
        response.data['permissions'] = permissions.get(id_, [])

    def set_permission_result_many(self, response):
        ids = [item['id'] for item in response.data['results']]
        permissions = self.objects_permission_class(user=self.request.user).get_permissions(ids)
        for item in response.data['results']:
            item['permissions'] = permissions.get(item['id'], [])

    def check_permissions(self, request):
        """
        Проверка прав глобальная
        """
        if self.objects_permission_class and self.action in self.custom_permissions:
            permission = self.custom_permissions[self.action]
            self.__can_permission(permission)
        super().check_permissions(request)

    def check_object_permissions(self, request, obj):
        """
        Проверка прав относительно объекта
        """
        if self.objects_permission_class and self.action in self.custom_permissions:
            permission = self.custom_permissions[self.action]
            self.__can_permission(permission, obj)
        super().check_object_permissions(request, obj)

    def __can_permission(self, permission, obj=None):
        if permission in CategoryPermissions.ALL_PERMISSIONS and obj:
            CategoryPermissions(user=self.request.user).can_permission(permission, obj.id)
        elif permission in ArticlePermissions.ALL_PERMISSIONS and obj:
            ArticlePermissions(user=self.request.user).can_permission(permission, obj.id)
        elif permission in InfoMessagePermissions.ALL_PERMISSIONS and obj:
            InfoMessagePermissions(user=self.request.user).can_permission(permission, obj.id)
        elif permission in UserPermissions.ALL_PERMISSIONS:
            UserPermissions(user=self.request.user).can_permission(permission, self.request.id)


class MultiSerializerViewSet(SetPermissionViewMixin, ModelViewSet):
    filtersets = {
        'default': None,
    }
    serializers = {
        'default': Serializer,
    }

    @property
    def filterset_class(self):
        return self.filtersets.get(self.action) or self.filtersets.get('default')

    @property
    def serializer_class(self):
        return self.serializers.get(self.action) or self.serializers.get('default', Serializer)

    def get_response(self, data=None):
        return Response(data)

    def get_valid_data(self, many=False):
        serializer = self.get_serializer(data=self.request.data, many=many)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class BaseLikeFavouriteView:
    """
    Базовый класс действий лайков
    """

    # Обязательные поля. Моель лайка + имя параметра объекта
    model_like = None
    object_name = ''

    @action(detail=True, methods=['post'])
    def like(self, request, *args, **kwargs):
        """
        Поставить лайк
        """
        instance = self.get_object()
        exists_like = instance.likes.filter(user=self.request.user).first()
        # Если стоит дизлайк. Меняем тип
        if exists_like and exists_like.is_dislike():
            exists_like.type = LikeType.LIKE
            exists_like.save()
        # Если нет оценки. Создается лайк
        elif not exists_like:
            like = self.model_like(user=self.request.user, type=LikeType.LIKE, **{self.object_name: instance})
            like.save()
        return Response('ok')

    @action(detail=True, methods=['post'])
    def dislike(self, request, *args, **kwargs):
        """
        Поставить дизлайк
        """
        instance = self.get_object()
        exists_like = instance.likes.filter(user=self.request.user).first()
        # Если стоит лайк. Меняем тип
        if exists_like and exists_like.is_like():
            exists_like.type = LikeType.DISLIKE
            exists_like.save()
        # Если нет оценки. Создается дизлайк
        elif not exists_like:
            like = self.model_like(user=self.request.user, type=LikeType.DISLIKE, **{self.object_name: instance})
            like.save()
        return Response('ok')

    @action(detail=True, methods=['post'])
    def remove_like(self, request, *args, **kwargs):
        """
        Убрать лайк
        """
        instance = self.get_object()
        instance.likes.filter(user=self.request.user).only_likes().delete()
        return Response('ok')

    @action(detail=True, methods=['post'])
    def remove_dislike(self, request, *args, **kwargs):
        """
        Убрать дизлайк
        """
        instance = self.get_object()
        instance.likes.filter(user=self.request.user).only_dislikes().delete()
        return Response('ok')

    @action(detail=True, methods=['post'])
    def favourite(self, request, *args, **kwargs):
        """
        Добавить в избранное
        """
        instance = self.get_object()
        instance.favourites.add(self.request.user)
        instance.save()
        return Response('ok')

    @action(detail=True, methods=['post'])
    def remove_favourite(self, request, *args, **kwargs):
        """
        Удалить из избранного
        """
        instance = self.get_object()
        instance.favourites.remove(self.request.user)
        instance.save()
        return Response('ok')


class ChoicesViewMixin(APIView):

    choices_class = None

    def get(self, request):
        assert self.choices_class is not None
        choices = []
        choice_dict = dict(self.choices_class.CHOICES)

        for k, v in choice_dict.items():
            value = {'key': k, 'value': v}
            choices.append(value)
        return Response(choices, status=status.HTTP_200_OK)
