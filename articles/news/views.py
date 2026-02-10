from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response

from articles.filters import NewFilter, NewDetailFilter, NewTapeFilter
from articles.models import New, NewLike
from articles.news.filters import NewRestoreFromTrashDetailFilter, NewFavouritesListFilter
from articles.news.serializers import NewCreateSerializer, NewListSerializer, NewDetailSerializer, NewEditSerializer, \
    NewTapeSerializer
from articles.utils import set_new_views
from articles.views import BaseLikeFavouriteView
from utils.views import MultiSerializerViewSet


class NewViewSet(MultiSerializerViewSet):
    queryset = New.objects.active().order_by('-create_dt')
    filtersets = {
        'list': NewFilter,
        'retrieve': NewDetailFilter,
    }
    serializers = {
        'list': NewListSerializer,
        'retrieve': NewDetailSerializer,
        'create': NewCreateSerializer,
        'update': NewEditSerializer,
        'partial_update': NewEditSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список новостей
        """
        response = super().list(request, *args, **kwargs)
        set_new_views(response.data['results'], request.user)
        return response

    def create(self, request, *args, **kwargs):
        """
        Создание новости
        """
        if request.user.is_role_admin_or_super_admin():
            return super().create(request, *args, **kwargs)
        raise PermissionDenied()

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр новости
        """
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование новости
        """
        if request.user.is_role_admin_or_super_admin():
            return super().update(request, *args, **kwargs)
        raise PermissionDenied()

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактироание новости
        """
        if request.user.is_role_admin_or_super_admin():
            return super().partial_update(request, *args, **kwargs)
        raise PermissionDenied()

    def destroy(self, request, *args, **kwargs):
        """
        Удаление новости
        """
        if request.user.is_role_admin_or_super_admin():
            new = self.get_object()
            new.destroy()
            return Response(status=status.HTTP_204_NO_CONTENT)
        raise PermissionDenied()


class NewTapeViewSet(MultiSerializerViewSet):
    queryset = New.objects.all().order_by('-create_dt')
    filtersets = {
        'tape': NewTapeFilter,
    }
    serializers = {
        'tape': NewTapeSerializer,
    }

    def tape(self, request, *args, **kwargs):
        """
        Лента новостей
        """
        response = super().list(request, *args, **kwargs)
        set_new_views(response.data['results'], request.user)
        return response


class NewTrashViewSet(MultiSerializerViewSet):
    queryset = New.objects.all().filter(is_delete=True).order_by('-create_dt')
    filtersets = {
        'trash': NewFilter,
    }
    serializers = {
        'trash': NewListSerializer,
    }

    def trash(self, request, *args, **kwargs):
        """
        Список новостей в корзине
        """
        response = super().list(request, *args, **kwargs)
        set_new_views(response.data['results'], request.user)
        return response


class NewLikeViewSet(BaseLikeFavouriteView, MultiSerializerViewSet):
    object_name = 'new'
    model_like = NewLike
    queryset = New.objects.all()


class NewFavouritesViewSet(MultiSerializerViewSet):
    queryset = New.objects.filter(is_delete=False)
    filtersets = {
        'list': NewFavouritesListFilter,
    }
    serializers = {
        'list': NewTapeSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список избранных новостей
        """
        return super().list(request, *args, **kwargs)


class NewRestoreFromTrashViewSet(MultiSerializerViewSet):
    queryset = New.objects.filter(is_delete=True)
    filtersets = {
        'restore_from_trash': NewRestoreFromTrashDetailFilter,
    }

    def restore_from_trash(self, request, *args, **kwargs):
        new = self.get_object()  # type: New
        new.is_delete = False
        new.save()

        return Response(status=status.HTTP_200_OK)
