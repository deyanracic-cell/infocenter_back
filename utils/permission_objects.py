import operator
from functools import reduce
from typing import List

from django.db import models
from django.db.models import ExpressionWrapper, Q, Exists, OuterRef
from rest_framework.exceptions import PermissionDenied

from approvals.models import Approval
from articles.models import Article, ArticleCategory, ArticleComment
from dictionaries.choices import CategoryUserType
from dictionaries.models import Category, CategoryUser
from info_messages.models import (
    InfoMessage, InfoMessageComment, InfoMessageStatus, RequestInfoMessage
)
from users.choices import UserRole
from users.models import User
from utils.permissions import RolePermissions
from info_messages.choices import RequestInfoMessageStatus


class BasePermission:
    """
    Базовый класс получения прав на сущности

    Пример:
    permissions = ObjectsPermissions(request.user)
    permissions.get_permissions(ids=[1,2,3])
    # output: {1: ['can_create', 'can_edit', 'can_delete'], 2: ['can_edit'], 3: []}
    """
    def __init__(self, user) -> None:
        self.user: User = user

    def get_permissions(self, ids):
        user = self.user
        if user.role == UserRole.SUPER_ADMIN:
            return self.super_admin_permissions(ids)
        elif user.role == UserRole.ADMIN:
            return self.admin_permissions(ids)
        elif user.role == UserRole.STAFF:
            return self.staff_permissions(ids)
        return {}

    def can_permission(self, permission, id_):
        """
        Проверка права на конкретное действие

        Использовать только для единичных объектов. Для массивов, лучше использовать get_permissions
        """
        permissions = self.get_permissions([id_])
        if permission not in permissions[id_]:
            raise PermissionDenied('Не достаточно прав на выполнение')

    def super_admin_permissions(self, ids):
        """Права суперадмина"""
        raise NotImplementedError

    def admin_permissions(self, ids):
        """Права админа"""
        raise NotImplementedError

    def staff_permissions(self, ids):
        """Права сотрудника"""
        raise NotImplementedError


class CategoryPermissions(BasePermission):
    # Все права которые можно получить
    ALL_PERMISSIONS = [
        RolePermissions.CAN_INFO_MESSAGE_CREATE,
        RolePermissions.CAN_ARTICLE_CREATE,
        RolePermissions.CAN_CATEGORY_CREATE,
        RolePermissions.CAN_CATEGORY_EDIT,
        RolePermissions.CAN_CATEGORY_DELETE,
    ]

    def super_admin_permissions(self, ids):
        """
        Права суперадмина по категориям
        """
        return {category_id: self.ALL_PERMISSIONS for category_id in ids}

    def admin_permissions(self, ids):
        """
        Права админа по категориям
        """
        qs = self.get_qs(self.user, ids)
        result = {}
        for item in qs:
            permissions = [
                RolePermissions.CAN_INFO_MESSAGE_CREATE,
                RolePermissions.CAN_ARTICLE_CREATE,
            ]
            if item['is_admin_cat']:
                permissions.extend([
                    RolePermissions.CAN_CATEGORY_CREATE,
                    RolePermissions.CAN_CATEGORY_EDIT,
                    RolePermissions.CAN_CATEGORY_DELETE,
                ])
            result[item['id']] = permissions
        return result

    def staff_permissions(self, ids):
        """
        Права сотрудника по категориям
        """
        qs = self.get_qs(self.user, ids)
        result = {}
        for item in qs:
            permissions = []
            if item['is_admin_cat']:
                permissions.extend([
                    RolePermissions.CAN_ARTICLE_CREATE,
                    RolePermissions.CAN_CATEGORY_CREATE,
                    RolePermissions.CAN_CATEGORY_EDIT,
                    RolePermissions.CAN_CATEGORY_DELETE,
                ])
            result[item['id']] = permissions
        return result

    def get_qs(self, user, category_ids):
        # Категории, где пользователь является администратором
        admin_category_paths = list(
            CategoryUser.objects.filter(
                type=CategoryUserType.ADMIN,
                user_id=user.id
            ).values_list('category__path', flat=True)
        )
        # Все дочерние категории включая саму категорию
        if admin_category_paths:
            conditions = reduce(operator.or_, [Q(path__startswith=path) for path in admin_category_paths])
        else:
            conditions = Q(id__in=[])
        return Category.objects.filter(id__in=category_ids).values(
            'id',
            is_admin_cat=ExpressionWrapper(conditions, output_field=models.BooleanField()),
        )


class ArticlePermissions(BasePermission):
    # Все права которые можно получить
    ALL_PERMISSIONS = [
        RolePermissions.CAN_ARTICLE_EDIT,
        RolePermissions.CAN_ARTICLE_DELETE,
        RolePermissions.CAN_ARTICLE_RECOVER,
        RolePermissions.CAN_ARTICLE_ON_APPROVAL,
        RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
        RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
        RolePermissions.CAN_ARTICLE_REJECTED_BY_USER,
        RolePermissions.CAN_ARTICLE_AGREED,
        RolePermissions.CAN_ARTICLE_REJECTED,
        RolePermissions.CAN_ADMIN_COMMENT_CREATE,
        RolePermissions.CAN_COMMENT_REPLY,
        RolePermissions.CAN_ADMIN_COMMENT_REPLY,
        RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,

    ]

    def super_admin_permissions(self, ids):
        """
        Права суперадмина по статьям
        """

        result = {}
        for article_id in ids:
            permissions = [
                RolePermissions.CAN_ARTICLE_CREATE,
                RolePermissions.CAN_ARTICLE_EDIT,
                RolePermissions.CAN_ARTICLE_DELETE,
                RolePermissions.CAN_ARTICLE_ON_APPROVAL,
                RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
                RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
                RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
            ]

            result[article_id] = permissions
        return result

    def admin_permissions(self, ids):
        """
        Права админа по статьям
        """
        query = self.__get_qs(ids)
        result = {}
        for item in query:
            permissions = [
                RolePermissions.CAN_ARTICLE_CREATE,
                RolePermissions.CAN_ARTICLE_EDIT,
                RolePermissions.CAN_ARTICLE_DELETE,
                RolePermissions.CAN_ARTICLE_ON_APPROVAL,
                RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
                RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
                RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
            ]
            result[item['id']] = permissions
        return result

    def staff_permissions(self, ids):
        """
        Права сотрудника по статьям
        """
        qs = self.__get_qs(ids)
        article_ids_by_approval = self.__get_article_ids_by_approval(ids)
        result = {}
        for item in qs:
            permissions = set()
            if item['is_admin_category']:
                permissions.update([
                    RolePermissions.CAN_ARTICLE_EDIT,
                    RolePermissions.CAN_ARTICLE_DELETE,
                    RolePermissions.CAN_ARTICLE_ON_APPROVAL,
                    RolePermissions.CAN_ARTICLE_AGREED_BY_USER,
                    RolePermissions.CAN_ARTICLE_ON_ACTUALIZATION,
                    RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
                ])
            if item['id'] in article_ids_by_approval:
                permissions.update([
                    RolePermissions.CAN_ARTICLE_ADMIN_CHAT_VIEW,
                ])
            result[item['id']] = list(permissions)
        return result

    def __get_qs(self, ids):
        admin_categories_ids = CategoryUser.objects.filter(
            type=CategoryUserType.ADMIN,
            user_id=self.user.id
        ).values_list('category_id', flat=True)

        return Article.objects.filter(id__in=ids).values(
            'id',
            'status',
            is_author=ExpressionWrapper(Q(author_id=self.user.id), output_field=models.BooleanField()),
            # Согласующий / эксперт
            is_agreed_expert=Exists(Approval.objects.filter(article_id=OuterRef('id'), need_approval=True)),
            # Администратор одной из категорий статьи
            is_admin_category=Exists(ArticleCategory.objects.filter(
                article_id=OuterRef('id'),
                category_id__in=admin_categories_ids,
            )),
        )

    def __get_article_ids_by_approval(self, ids):
        """
        Статьи где пользователь является согласующим
        """
        return Approval.objects.filter(
            user=self.user,
            article_id__in=ids,
        ).values_list('article_id', flat=True)


class InfoMessagePermissions(BasePermission):
    # Все права которые можно получить
    ALL_PERMISSIONS = [
        RolePermissions.CAN_INFO_MESSAGE_CREATE,
        RolePermissions.CAN_INFO_MESSAGE_EDIT,
        RolePermissions.CAN_INFO_MESSAGE_DELETE,
        RolePermissions.CAN_INFO_MESSAGE_COPY,
        RolePermissions.CAN_INFO_MESSAGE_ON_REVISION,
        RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
        RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
        RolePermissions.CAN_INFO_MESSAGE_REJECTED_BY_USER,
        RolePermissions.CAN_INFO_MESSAGE_RECOVER,
        RolePermissions.CAN_INFO_MESSAGE_AGREED,
        RolePermissions.CAN_INFO_MESSAGE_REJECTED,
        RolePermissions.CAN_ADMIN_COMMENT_CREATE,
        RolePermissions.CAN_COMMENT_REPLY,
        RolePermissions.CAN_ADMIN_COMMENT_REPLY,
        RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,
    ]

    def super_admin_permissions(self, ids):
        """
        Права суперадмина по инфописьмам
        """
        im_ids_by_approval = self.__get_im_ids_by_approval(ids)
        im_ids_is_published = self.__get_published_im_ids(ids)
        result = {}
        for im_id in ids:
            permissions = [
                RolePermissions.CAN_INFO_MESSAGE_CREATE,
                RolePermissions.CAN_INFO_MESSAGE_DELETE,
                RolePermissions.CAN_INFO_MESSAGE_COPY,
                RolePermissions.CAN_INFO_MESSAGE_ON_REVISION,
                RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
                RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
                RolePermissions.CAN_INFO_MESSAGE_REJECTED_BY_USER,
                RolePermissions.CAN_INFO_MESSAGE_RECOVER,
                RolePermissions.CAN_ADMIN_COMMENT_CREATE,
                RolePermissions.CAN_COMMENT_REPLY,
                RolePermissions.CAN_ADMIN_COMMENT_REPLY,
                RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,
            ]
            # если является согласующим
            if im_id in im_ids_by_approval:
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_AGREED)
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_REJECTED)
            if im_id not in im_ids_is_published:
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_EDIT)
            result[im_id] = permissions
        return result

    def admin_permissions(self, ids):
        """
        Права админа по инфописьмам
        """
        query = InfoMessage.objects.filter(id__in=ids).values(
            'id',
            'status',
            is_author=ExpressionWrapper(Q(author_id=self.user.id), output_field=models.BooleanField()),
        )
        im_ids_by_approval = self.__get_im_ids_by_approval(ids)
        result = {}
        for item in query:
            permissions = [

                RolePermissions.CAN_INFO_MESSAGE_CREATE,
                RolePermissions.CAN_INFO_MESSAGE_DELETE,
                RolePermissions.CAN_INFO_MESSAGE_ON_APPROVAL,
                RolePermissions.CAN_INFO_MESSAGE_AGREED_BY_USER,
                RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,

                # legacy permissions
                RolePermissions.CAN_ADMIN_COMMENT_CREATE,
                RolePermissions.CAN_COMMENT_REPLY,
                RolePermissions.CAN_ADMIN_COMMENT_REPLY,
            ]

            if item['status'] != InfoMessageStatus.PUBLISHED:
                permissions.extend([
                    RolePermissions.CAN_INFO_MESSAGE_EDIT,
                ])

            if item['id'] in im_ids_by_approval:
                permissions.extend([
                    RolePermissions.CAN_INFO_MESSAGE_AGREED,
                    RolePermissions.CAN_INFO_MESSAGE_REJECTED,
                ])
            # если имеет права на удаление этого ИП
            if RolePermissions.CAN_INFO_MESSAGE_DELETE in permissions:
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_RECOVER)
            result[item['id']] = permissions
        return result

    def staff_permissions(self, ids):
        """
        Права сотрудника по инфописьмам
        """
        im_ids_by_approval = self.__get_im_ids_by_approval(ids)
        im_ids_by_initiator = self.__get_im_ids_by_initiator(ids)
        result = {}
        for im_id in ids:
            permissions = [
                RolePermissions.CAN_COMMENT_REPLY,
            ]
            # если является согласующим
            if im_id in im_ids_by_approval:
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,)
            elif im_id in im_ids_by_initiator:
                permissions.append(RolePermissions.CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW,)
            result[im_id] = permissions
        return result

    def __get_im_ids_by_approval(self, ids):
        """
        Письма где пользователь является согласующим
        """
        return Approval.objects.filter(
            user=self.user,
            info_message_id__in=ids,
        ).values_list('info_message_id', flat=True)

    def __get_im_ids_by_initiator(self, ids):
        """
        Письма где пользователь является согласующим
        """
        return InfoMessage.objects.filter(
            initiator=self.user,
            id__in=ids,
        ).values_list('id', flat=True)

    def __get_published_im_ids(self, ids):
        """
        Опубликованные письма
        """
        return InfoMessage.objects.filter(
            status=InfoMessageStatus.PUBLISHED,
            id__in=ids,
        ).values_list('id', flat=True)


class UserPermissions(BasePermission):
    # Все права которые можно получить
    ALL_PERMISSIONS = [
        RolePermissions.CAN_NEW_CREATE,
        RolePermissions.CAN_NEW_EDIT,
        RolePermissions.CAN_NEW_DELETE,
        RolePermissions.CAN_NEW_RECOVER,
        RolePermissions.CAN_APPROVAL_PAGE_VIEW,
        RolePermissions.CAN_USER_PAGE_VIEW,
        RolePermissions.CAN_INFO_MESSAGE_CREATE,
        RolePermissions.CAN_TASK_PAGE_VIEW,
        RolePermissions.CAN_REPORT_PAGE_VIEW,
        RolePermissions.CAN_FUNCTION_PAGE_VIEW,
        RolePermissions.CAN_TRASH_PAGE_VIEW,
        RolePermissions.CAN_BAG_REPORT_PAGE_VIEW,
    ]

    def get_permissions(self, ids=None) -> List[str]:
        permissions = super().get_permissions(ids) or []
        return permissions

    def can_permission(self, permission, id_):
        if permission not in self.get_permissions():
            raise PermissionDenied('Не достаточно прав на выполнение')

    def super_admin_permissions(self, ids):
        permissions = [
            RolePermissions.CAN_USER_PAGE_EDIT,
            RolePermissions.CAN_NEW_CATEGORY_CREATE
        ]
        permissions.extend(self.ALL_PERMISSIONS)
        return permissions

    def admin_permissions(self, ids):
        return self.ALL_PERMISSIONS

    def staff_permissions(self, ids):
        permissions = []
        if self.user.is_approvals:
            permissions.extend(self.__approval_permissions(ids))
        if self.user.is_admin_any_categories():
            permissions.append(
                RolePermissions.CAN_TRASH_PAGE_VIEW,
            )
        return permissions

    def __approval_permissions(self, ids):
        return [RolePermissions.CAN_APPROVAL_PAGE_VIEW]


class BaseCommentPermissions(BasePermission):
    ALL_PERMISSIONS = [
        RolePermissions.CAN_COMMENT_EDIT,
        RolePermissions.CAN_COMMENT_DELETE,
        RolePermissions.CAN_ADMIN_COMMENT_EDIT,
        RolePermissions.CAN_ADMIN_COMMENT_DELETE,
    ]
    ARTICLE_TYPE = 'article_type'
    INFO_MESSAGE_TYPE = 'info_message_type'

    def super_admin_permissions(self, ids):
        """
        Права суперадмина по комментариям ИП/Статьи
        """
        return {id_: self.ALL_PERMISSIONS for id_ in ids}

    def admin_permissions(self, ids):
        """
        Права админа по инфописьмам
        """
        author_ids = set(self.__get_author_ids(ids))

        if self.is_article():
            comments = ArticleComment.objects.filter(id__in=ids)
            article_ids = set([x.article_id for x in comments])
            parent_permissions = ArticlePermissions(user=self.user).get_permissions(ids=article_ids)
            edit_permission = RolePermissions.CAN_ARTICLE_EDIT
            object_id_name = 'article_id'
        else:
            comments = InfoMessageComment.objects.filter(id__in=ids)
            im_ids = set([x.info_message_id for x in comments])
            parent_permissions = InfoMessagePermissions(user=self.user).get_permissions(ids=im_ids)
            edit_permission = RolePermissions.CAN_INFO_MESSAGE_EDIT
            object_id_name = 'info_message_id'

        result = {}
        for comment in comments:
            permissions = []
            if edit_permission in parent_permissions[getattr(comment, object_id_name)]:
                permissions.extend([
                    RolePermissions.CAN_COMMENT_EDIT,
                    RolePermissions.CAN_COMMENT_DELETE,
                ])
            if comment.id in author_ids:
                permissions.extend([
                    RolePermissions.CAN_ADMIN_COMMENT_EDIT,
                    RolePermissions.CAN_ADMIN_COMMENT_DELETE,
                ])
            result[comment.id] = permissions
        return result

    def staff_permissions(self, ids):
        """
        Права сотрудника по инфописьмам
        """
        author_ids = set(self.__get_author_ids(ids))
        result = {}
        for id_ in ids:
            permissions = []
            if id_ in author_ids:
                permissions.extend([
                    RolePermissions.CAN_COMMENT_EDIT,
                    RolePermissions.CAN_COMMENT_DELETE,
                    RolePermissions.CAN_ADMIN_COMMENT_EDIT,
                    RolePermissions.CAN_ADMIN_COMMENT_DELETE,
                ])
            result[id_] = permissions
        return result

    def __get_author_ids(self, ids):
        if self.is_article():
            return ArticleComment.objects.filter(id__in=ids, user=self.user).values_list('id', flat=True)
        else:
            return InfoMessageComment.objects.filter(id__in=ids, user=self.user).values_list('id', flat=True)

    def is_article(self):
        return self.object_type == self.ARTICLE_TYPE

    def is_im(self):
        return self.object_type == self.INFO_MESSAGE_TYPE


class ArticleCommentPermissions(BaseCommentPermissions):
    object_type = BaseCommentPermissions.ARTICLE_TYPE


class InfoMessageCommentPermissions(BaseCommentPermissions):
    object_type = BaseCommentPermissions.ARTICLE_TYPE


class RequestInfoMessagePermissions(BasePermission):
    # Все права которые можно получить
    ALL_PERMISSIONS = [
        RolePermissions.CAN_REQUEST_INFO_ADMIN,
        RolePermissions.CAN_REQUEST_INFO_EDIT,
        RolePermissions.CAN_REQUEST_INFO_DELETE,
    ]

    def super_admin_permissions(self, ids):
        """
        Права суперадмина по запросу создания ИП
        """
        query = self.__get_qs(ids)
        result = {}
        for item in query:
            permissions = [

                RolePermissions.CAN_REQUEST_INFO_ADMIN,
            ]

            if item['status'] == RequestInfoMessageStatus.NEW:
                permissions.extend([
                    RolePermissions.CAN_REQUEST_INFO_EDIT,
                    RolePermissions.CAN_REQUEST_INFO_DELETE,
                ])

            result[item['id']] = permissions
        return result

    def admin_permissions(self, ids):
        """
        Права админа по запросу создания ИП
        """
        return self.super_admin_permissions(ids)

    def staff_permissions(self, ids):
        """
        Права админа по запросу создания ИП
        """
        query = self.__get_qs(ids)
        result = {}
        for item in query:
            permissions = [

                RolePermissions.CAN_REQUEST_INFO_ADMIN,
            ]

            if item['status'] == RequestInfoMessageStatus.NEW:
                permissions.extend([
                    RolePermissions.CAN_REQUEST_INFO_EDIT,

                ])

            if item['is_initiator']:
                permissions.extend([
                    RolePermissions.CAN_REQUEST_INFO_DELETE,
                ])

            result[item['id']] = permissions
        return result

    def __get_qs(self, ids):
        return RequestInfoMessage.objects.filter(id__in=ids).values(
            'id',
            'status',
            is_initiator=ExpressionWrapper(Q(initiator=self.user.id), output_field=models.BooleanField()),
        )
