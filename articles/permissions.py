from rest_framework.permissions import BasePermission, SAFE_METHODS

from dictionaries.models import Category, CategoryUser


class ArticlePermission(BasePermission):

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        category_ids = Category.objects.filter(articles__id=obj.pk).values_list('id', flat=True)
        CategoryUser.check_admin_all_categories(category_ids, request.user)
        return True
