from rest_framework import serializers


def get_write_only_extra(fields, exclude_fields: list = None):
    """
    При создании/редактировании будет возвращаться только id (по умолчанию)
    """
    if exclude_fields is None:
        exclude_fields = ['id']
    return {
        field: {'write_only': True}
        for field in fields
        if field not in exclude_fields
    }


class RecursiveField(serializers.Serializer):
    """
    Поле для рекурсивного вывода дерева
    """

    def to_internal_value(self, data):
        return data

    def to_representation(self, value):
        return self.parent.parent.__class__(value, context=self.context).data


class LikeFields(serializers.Serializer):
    likes_count = serializers.IntegerField(label='Количество лайков')
    dislikes_count = serializers.IntegerField(label='Количество дизлайков')
    my_like = serializers.BooleanField(label='Наличие моего лайка')
    my_dislike = serializers.BooleanField(label='Наличие моего дизлайка')


class CommentFields(serializers.Serializer):
    comments_count = serializers.IntegerField(label='Количество комментариев')


class ViewFields(serializers.Serializer):
    views_count = serializers.IntegerField(label='Количество просмотров')


class FavouriteFields(serializers.Serializer):
    my_favourite = serializers.BooleanField(label='В избранном')
