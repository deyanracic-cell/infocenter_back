from datetime import datetime

from django.core.cache import cache
from django.db import transaction
from django.db.models import Prefetch
from django.http import HttpResponse
from django.utils.encoding import escape_uri_path
from django.utils.timezone import now as tz_now
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.serializers import AuthTokenSerializer
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from articles.choices import ArticleStatus
from articles.models import Article
from dictionaries.models import FunctionUser
from info_messages.choices import InfoMessageStatus
from integrations.utils import CreateX5Users
from sap_hr.choices import NodeTypeEnterprise
from sap_hr.models import EnterpriseStructure
from users.choices import UserImStaff, UserEnterpriseStructType
from users.excel import ExportUsers
from users.filters import (
    UserAutoCompleteFilter, UserFilter, UsersInfoArticlesFilter, ExportUserListFilter
)
from users.models import User, UserEnterpriseStruct
from users.permissions import UserEditPermission
from users.serializers import (
    UserAutoCompleteSerializer, UserSerializer, ProfileSerializer, SetFunctionsSerializer,
    SetSubUsersSerializer, UserEnterpriseStructSerializer, ProfileEditSerializer,
    UserEditSerializer, WelcomeSerializer, CheckEmailsSerializer, UsersInfoArticlesSerializer
)
from users.tasks import update_available_data
from users.utils import check_user_emails
from utils.authentications import TokenAuthSupportQueryString, AdfsAuthSupportQueryString
from utils.models import save_nested
from utils.views import MultiSerializerViewSet
from security.models import Events


class UserAutoCompleteView(ListAPIView):
    """
    Список пользователей для автокомплита
    """
    queryset = User.objects.filter(is_active=True).all()
    filterset_class = UserAutoCompleteFilter
    serializer_class = UserAutoCompleteSerializer


class ProfileViewSet(MultiSerializerViewSet):
    serializers = {
        'get': ProfileSerializer,
        'update': ProfileEditSerializer,
        'partial_update': ProfileEditSerializer,
        'set_welcome_settings': WelcomeSerializer,
    }

    def get(self, request, *args, **kwargs):
        """
        Профиль пользователя
        """
        serializer = self.get_serializer(self.request.user)
        return self.get_response(serializer.data)

    def update(self, request, *args, **kwargs):
        """
        Редактирование профиля
        """
        partial = kwargs.pop('partial', False)
        serializer = self.get_serializer(self.request.user, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def set_welcome_settings(self, request, *args, **kwargs):
        """
        Сохранить настройки из окна приветствия
        """
        # сериализуем и проверим входящие данные
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        im_staff = serializer.validated_data['im_staff']
        functions = serializer.validated_data['functions']
        enterprise_struct = serializer.validated_data['enterprise_struct']

        # обработаем структуру предприятия
        if im_staff == UserImStaff.TS:   # если это сотрудник и у него есть подписка на инфописьма или базу знаний
            retail_chain = EnterpriseStructure.objects.filter(type=NodeTypeEnterprise.RETAIL_CHAIN).first()
            if retail_chain not in request.user.enterprise_structures.all():
                enterprise_struct.append(retail_chain)

        save_nested(FunctionUser, functions, request.user.id, uniq_reverse=True)

        request.user.save_enterprise_structs(
            enterprise_structs=enterprise_struct,
            type_=UserEnterpriseStructType.SUBSCRIPTION
        )

        return Response(status=status.HTTP_200_OK)


class UserViewSet(MultiSerializerViewSet):
    queryset = User.objects.filter(is_active=True).all()
    filtersets = {
        'list': UserFilter,
    }
    serializers = {
        'list': UserSerializer,
        'retrieve': UserSerializer,
        'update': UserEditSerializer,
        'partial_update': UserEditSerializer,
        'set_functions': SetFunctionsSerializer,
        'set_sub_users': SetSubUsersSerializer,
    }
    permission_classes = [IsAuthenticated, UserEditPermission]

    def get_queryset(self):
        queryset = super().get_queryset().annotate_search_fields()
        return queryset.select_related(
            'leader',
        ).prefetch_related(
            'categories',
            'categories__category_users',
            'userenterprisestruct_set',
            'enterprise_structures',
            'sub_users',
            'user_functions'
        )

    def list(self, request, *args, **kwargs):
        """
        Список пользователей
        """
        return super().list(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр пользователя
        """
        user = request.user
        user.update_last_login()
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование пользователя
        """
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактироание пользователя
        """
        return super().partial_update(request, *args, **kwargs)

    def set_functions(self, request, *args, **kwargs):
        """
        Задать функции
        """
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        serializer.run()
        return self.get_response(None)

    def set_sub_users(self, request, *args, **kwargs):
        """
        Задать заместителей
        """
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        serializer.run()
        return self.get_response(None)


class SetFunctions(MultiSerializerViewSet):
    queryset = User.objects.filter(is_active=True).all()


class UserEnterpriseStructureSet(MultiSerializerViewSet):
    serializers = {     # тут я указываю сериализаторы для эндпоинтов. клюем является название функции
        'set_enterprise_struct': UserEnterpriseStructSerializer,
        'destroy': UserEnterpriseStructSerializer,
    }

    def set_enterprise_struct(self, request, *args, **kwargs):
        """
        Создание привязки пользователя к оргструктуре
        """

        serializer = self.get_serializer(data=request.data)  # передадим данные в сериализатор
        serializer.is_valid(raise_exception=True)  # проверка корректности данных
        current_user = serializer.validated_data['user']  # получим значение атрибута класса сериализатора
        enterprise_structs = serializer.validated_data['enterprise_struct']  # получим значение атрибута сериализатора

        for enterprise_struct in enterprise_structs:
            UserEnterpriseStruct.objects.update_or_create(user=current_user, enterprise_struct=enterprise_struct)

        return Response(status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление привязки пользователя к оргструктуре
        """
        # return super().destroy(request, *args, **kwargs)
        serializer = self.get_serializer(data=request.data)  # передадим данные в сериализатор
        serializer.is_valid(raise_exception=True)  # проверка корректности данных
        current_user = serializer.validated_data['user']  # получим значение атрибута класса сериализатора
        enterprise_structs = serializer.validated_data[
            'enterprise_struct']  # получим значение атрибута класса сериализатора

        for enterprise_struct in enterprise_structs:
            UserEnterpriseStruct.objects.filter(user=current_user, enterprise_struct=enterprise_struct).delete()

        return Response(status=status.HTTP_200_OK)


class SetLoginViewSet(MultiSerializerViewSet):
    queryset = User.objects.none()

    def set_login(self, request):
        """
        Отметка логина пользователя
        """
        user = request.user
        is_linked_to_enterprise = user.enterprise_structures.all().exists()
        is_first_login = not user.last_login or not is_linked_to_enterprise
        with transaction.atomic(durable=True):
            user.last_login = tz_now()
            user.save()
        # Проверяем как давно выполнялось последне обновление
        # Если более часа, то назначаем задачу
        last_update = cache.get(f'{user.id}_last_update', None)
        if not last_update:
            # Обновляем плоские списки узлов оргструктуры
            transaction.on_commit(lambda: update_available_data.delay(user.id))

        return self.get_response({
            'is_first_login': is_first_login,
            'user_profile': ProfileSerializer(user).data
        })


class LoginTokenView(MultiSerializerViewSet):
    serializers = {
        'login': AuthTokenSerializer,
    }
    authentication_classes = []
    permission_classes = []

    def login(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token, created = Token.objects.get_or_create(user=user)
        return Response({'token': token.key})


class CheckEmailsViewSet(MultiSerializerViewSet):
    serializers = {
        'check_emails': CheckEmailsSerializer,
    }

    def check_emails(self, request):
        data = self.get_valid_data()
        emails = [email.lower() for email in data['emails']]
        exists_emails = check_user_emails(emails)
        not_found_emails = set(emails).difference(exists_emails)
        return Response(dict(emails=not_found_emails), status=200)


class CreateX5UsersViewSet(MultiSerializerViewSet):

    def create_users_by_leaders(self, request):
        """
        Создание пользователей по руководителям
        """
        result = CreateX5Users().run()
        return Response(result)


class UsersInfoArticles(ListAPIView):
    queryset = Article.objects.all()
    serializer_class = UsersInfoArticlesSerializer
    filterset_class = UsersInfoArticlesFilter


class UsersInfoArticlesCounts(ListAPIView):
    queryset = Article.objects.all()
    serializer_class = UsersInfoArticlesSerializer
    filterset_class = UsersInfoArticlesFilter

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        data = dict(info=0, article=0)
        data.update({k: 0 for k in ArticleStatus.ITEMS})
        data.update({k: 0 for k in InfoMessageStatus.ITEMS})
        for item in qs:
            data[item.get('status')] += 1
            data[item.get('object_type')] += 1
        return Response(data)


class ExportUsersView(MultiSerializerViewSet):
    filtersets = {
        'export_to_excel': ExportUserListFilter,
    }

    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]

    queryset = User.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        users: User = self.filter_queryset(self.get_queryset())
        users = users.select_related(
            'leader__post',
            'leader__post__staff_group',
        ).prefetch_related(
            Prefetch(
                'userenterprisestruct_set',
                queryset=UserEnterpriseStruct.objects.targets(
                ).select_related('enterprise_struct'),
                to_attr='targets'
            ),
            Prefetch(
                'userenterprisestruct_set',
                queryset=UserEnterpriseStruct.objects.subscriptions(
                ).select_related('enterprise_struct'),
                to_attr='subscriptions'
            )
        )

        file_bytes = ExportUsers().export_to_excel(users)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список пользователей от")} ' \
                                          f'{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        Events.register_user_export_event(request)
        return response
