from django.contrib import admin, messages
from django.http import HttpResponseBadRequest
from treebeard.admin import TreeAdmin
from treebeard.forms import movenodeform_factory

from dictionaries.models import (
    Category, Function, CategoryUser, FunctionUser, Geography
)
from dictionaries.models import AsuzStatus, AsuzRole, AsuzDeviationTypes


@admin.register(Category)
class CategoryAdmin(TreeAdmin):
    form = movenodeform_factory(Category)
    list_display = (
        '__str__',
        'id',
        'name',
        'sort_order',
        'path',
        'author',
    )
    search_fields = ('name', )
    list_select_related = ('author', )
    raw_id_fields = ('author', 'change_last_user', )
    list_per_page = 1000

    def get_inlines(self, request, obj):
        if not obj:
            return []
        return super().get_inlines(request, obj)

    def move_node(self, request):
        self.message_user(request, 'Запрещено перемещать ветви в админке', messages.ERROR)
        return HttpResponseBadRequest('Malformed POST params')


@admin.register(CategoryUser)
class CategoryUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'category')
    search_fields = ('user__fio', 'user__username', 'category__name')
    raw_id_fields = ('user', 'category', 'author')


@admin.register(Function)
class FunctionAdmin(admin.ModelAdmin):
    list_per_page = 25
    list_display = (
        'id',
        'name',
    )


@admin.register(FunctionUser)
class FunctionUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'function')
    search_fields = ('user__fio', 'user__username', 'function__name')
    raw_id_fields = ('user', 'function')


@admin.register(AsuzRole)
class AsuzRoleAdmin(admin.ModelAdmin):
    list_filter = ('is_active', )
    list_display = ('id', 'code', 'value', 'is_active')
    search_fields = ('code', 'value')


@admin.register(AsuzStatus)
class AsuzStatusAdmin(AsuzRoleAdmin):
    """Admin for model AsuzStatus"""


@admin.register(AsuzDeviationTypes)
class AsuzDeviationTypesAdmin(AsuzRoleAdmin):
    """Admin for model AsuzDeviationTypes"""


@admin.register(Geography)
class GeographyAdmin(admin.ModelAdmin):
    """Admin for model Geography"""
    list_filter = ('is_active', )
    list_display = ('id', 'key', 'name', 'short_name', 'is_active', 'count_im')
    search_fields = ('key', 'name')
