import re
from datetime import datetime
from typing import List

from django.conf import settings
from django.db import models
from django.db.models import Q, Exists, OuterRef, Subquery, Count

from articles.choices import LikeType
from utils.utils import get_parent_paths

NULLIFIED = dict(null=True, default=None, blank=True)


class CreateModelMixin(models.Model):
    create_dt = models.DateTimeField('Создание записи', auto_now_add=True)

    class Meta:
        abstract = True


class DateModelMixin(CreateModelMixin, models.Model):

    change_dt = models.DateTimeField('Изменение записи', auto_now=True)

    class Meta:
        abstract = True


class PermissionQuerySetMixin(models.QuerySet):

    @classmethod
    def _enterprise_filters(cls, object_):
        parent_paths = []
        q_objects = Q()
        for enterprise_structure in object_.enterprise_structures.all():
            path = enterprise_structure.path
            # Ветви детей
            q_objects |= Q(enterprise_struct__path__startswith=path)
            # Пути родителей
            parent_paths.extend(get_parent_paths(path))
        if parent_paths:
            q_objects |= Q(enterprise_struct__path__in=set(parent_paths))
        return q_objects


class SubqueryAggregate:
    """
    Класс для агрегаций в подзапросах
    """
    def __init__(self, sub_model, aggregate, name, filters=None) -> None:
        self.sub_model = sub_model
        self.aggregate = aggregate
        self.name = name
        self.filters = filters or Q()
        super().__init__()

    def subquery(self):
        """
        # todo: Надо попробовать переделать на .values(annotate_value=self.aggregate('pk'))
        """
        query = self.sub_model.objects.filter(
            self.filters,
            **{self.name: OuterRef('pk')},
        ).values(self.name).annotate(annotate_value=self.aggregate('pk')).values('annotate_value')
        return Subquery(query)


class CounterQuerySetMixin(models.QuerySet):

    def annotate_likes_count(self):
        """
        Аннотация количества лойков
        """
        field = self.model.likes.field
        sub_class = SubqueryAggregate(field.model, Count, field.name, Q(type=LikeType.LIKE))
        return self.annotate(likes_count=sub_class.subquery())

    def annotate_dislikes_count(self):
        """
        Аннотация количества дизлайков
        """
        field = self.model.likes.field
        sub_class = SubqueryAggregate(field.model, Count, field.name, Q(type=LikeType.DISLIKE))
        return self.annotate(dislikes_count=sub_class.subquery())

    def annotate_my_like(self, user):
        """
        Мой лайк
        """
        field = self.model.likes.field
        my_like_qs = field.model.objects.filter(**{field.name: OuterRef('pk'), 'user': user}).only_likes()
        return self.annotate(my_like=Exists(my_like_qs))

    def annotate_my_dislike(self, user):
        """
        Мой дизлайк
        """
        field = self.model.likes.field
        my_like_qs = field.model.objects.filter(**{field.name: OuterRef('pk'), 'user': user}).only_dislikes()
        return self.annotate(my_dislike=Exists(my_like_qs))

    def annotate_views_count(self):
        field = self.model.views.field
        sub_class = SubqueryAggregate(field.model, Count, field.name)
        return self.annotate(views_count=sub_class.subquery())

    def annotate_comments_count(self):
        """
        Анотация количества комментариев
        """
        field = self.model.comments.field
        sub_class = SubqueryAggregate(field.model, Count, field.name)
        return self.annotate(comments_count=sub_class.subquery())

    def annotate_my_favourite(self, user):
        favourite_model = self.model.favourites.through
        model_name = self.model._meta.model_name
        my_favourite_qs = favourite_model.objects.filter(**{model_name: OuterRef('pk'), 'user_id': user.id})
        return self.annotate(my_favourite=Exists(my_favourite_qs))


def save_nested(model, nested_ids: List[int], obj_id: int, uniq_reverse=False, delete_filter=None):
    """
    Сохранение связанных объектов

    model: Модель связующей таблицы
    nested_ids: Список ид связаных данных
    obj_id: Ид основной сущности
    uniq_reverse: Зависит от unique_together в связующей таблице
    delete_qs: Фильтр для удаления. Например удалять орг. структуры можно только по подписке

    Примеры когда между User и Function, связующая таблица FunctionUser(Many-to-many):
    # Привязка пользователей к функцие
    save_nested(FunctionUser, user_ds, function.id)
    # Привязка функций к пользователю
    save_nested(FunctionUser, function_ids, user.id, uniq_reverse=True)

    """
    # Если пришло None (такое может быть например в patch). Тогда ничего не делаем
    if nested_ids is None:
        return nested_ids
    # Получаем поля связки. Для обратной связки используем uniq_reverse
    uniq_together, = model._meta.unique_together
    if uniq_reverse:
        nested_name, obj_name = uniq_together
    else:
        obj_name, nested_name = uniq_together
    obj_field, nested_field = f'{obj_name}_id', f'{nested_name}_id'
    # Создание новых связок
    for id_ in nested_ids:
        id_ = id_ if isinstance(id_, int) else id_.pk
        model.objects.get_or_create(**{obj_field: obj_id, nested_field: id_})
    # Удаляем всё что не пришло
    delete_qs = model.objects.filter(**{obj_field: obj_id}).exclude(**{f'{nested_field}__in': nested_ids})
    if delete_filter:
        # Иногда удалять нужно не всё
        delete_qs = delete_qs.filter(delete_filter)
    delete_qs.delete()
    return nested_ids


def split_extension(filename: str):
    query = r'^(.*?)(?:\.(\w+))?$'
    name, extension = re.match(query, filename).groups()
    return name, extension


def generate_filename(filename: str):
    name, extension = split_extension(filename)
    timestamp = datetime.now().timestamp().as_integer_ratio()[1]
    filename = f'{name}_{timestamp}'
    if extension:
        filename = f'{filename}.{extension}'
    return filename


def clean_filename(filename: str):
    bad_chars_replace_map = {
        '.': '',
        '/': '-'
    }
    filename, extension = split_extension(filename)
    filename = filename.strip()
    for old, new in bad_chars_replace_map.items():
        filename = filename.replace(old, new)
    if extension:
        filename = f'{filename}.{extension}'
    return filename


def file_path(instance, filename):
    """Determine avatar path method."""
    filename = generate_filename(clean_filename(filename))
    return 'documents/%s/%s/%s' % (
        instance._meta.model_name,
        datetime.now().strftime(settings.REST_DATE_FORMAT),
        filename)


def dictfetchall(cursor):
    """
    Return all rows from a cursor as a dict.
    Assume the column names are unique.
    """
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]
