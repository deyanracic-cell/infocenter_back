from django.contrib import admin
from django.contrib.admin import ModelAdmin, TabularInline

from approvals.models import Approval
from articles.models import (
    Article, New, ArticleComment, ArticleLike, NewLike, TestQuestion, TestAnswer, ArticleCourse,
    ArticleAttachment, NewView, ArticleCategory, ArticleEnterpriseStruct
)
from utils.admin import AtLeastOneFormSet

# region inlines


class ArticleCategoryInline(TabularInline):
    verbose_name_plural = 'Категории статьи'
    raw_id_fields = ('category', )
    model = ArticleCategory
    extra = 0


class TestAnswerInline(TabularInline):
    verbose_name_plural = 'Ответы на вопрос'
    model = TestAnswer
    extra = 1
    formset = AtLeastOneFormSet


class ArticleAttachmentInline(TabularInline):
    verbose_name_plural = 'Вложения статьи'
    model = ArticleAttachment
    extra = 0


class ApprovalInline(TabularInline):
    verbose_name_plural = 'Эксперты статьи'
    raw_id_fields = ('user', 'author', 'info_message')
    model = Approval
    readonly_fields = ('create_dt', )
    extra = 0


class ArticleFunctionInline(TabularInline):
    verbose_name_plural = 'Функции статьи'
    raw_id_fields = ('function', )
    model = Article.functions.through
    extra = 0


class ArticleFavouritesInline(TabularInline):
    verbose_name_plural = 'В избранном'
    raw_id_fields = ('user', )
    model = Article.favourites.through
    extra = 0

# endregion


@admin.register(Article)
class ArticleAdmin(ModelAdmin):
    inlines = (
        ArticleCategoryInline,
        ApprovalInline,
        ArticleFunctionInline,
        ArticleFavouritesInline,
        ArticleAttachmentInline,
    )
    exclude = ('functions', 'favourites')
    list_display = (
        'id',
        'title',
        'type',
        'status',
        'author',
        'is_delete',
    )
    list_display_links = ('title', )
    search_fields = ('id', 'title', )
    list_filter = ('type', 'status', )
    raw_id_fields = ('author', 'change_last_user', 'controller', 'delete_user')


@admin.register(New)
class NewAdmin(ModelAdmin):
    list_display = (
        'id',
        'title',
        'is_view',
        'author',
        'article',
        'info_message',
        'is_delete',
    )
    readonly_fields = ('create_dt', 'change_dt')
    search_fields = ('id', )
    list_filter = ('is_view', )
    filter_horizontal = ('functions',)
    raw_id_fields = ('author', 'article', 'change_last_user', 'expert', 'info_message')
    autocomplete_fields = ('info_message', )


@admin.register(ArticleComment)
class ArticleCommentAdmin(ModelAdmin):
    raw_id_fields = ('parent', 'user', 'article')
    list_display = ('id', 'comment', 'parent', )
    search_fields = ('id', 'comment', )


@admin.register(TestQuestion)
class TestQuestionAdmin(ModelAdmin):
    inlines = (TestAnswerInline, )
    raw_id_fields = ('article', )


@admin.register(ArticleLike)
class ArticleLikeAdmin(ModelAdmin):
    raw_id_fields = ('user', 'article')


@admin.register(NewLike)
class NewLikeAdmin(ModelAdmin):
    raw_id_fields = ('user', 'new')


@admin.register(NewView)
class NewViewAdmin(ModelAdmin):
    raw_id_fields = ('user', 'new')


@admin.register(ArticleCourse)
class ArticleCourseAdmin(ModelAdmin):
    list_display = (
        'name',
        'link',
        'article',
        'author',
    )

    search_fields = ('name', 'link')
    raw_id_fields = ('author', 'article')
    list_select_related = ('author', 'article')


@admin.register(ArticleEnterpriseStruct)
class ArticleEnterpriseStructAdmin(admin.ModelAdmin):
    list_display = ('id', 'article', 'enterprise_struct')
    search_fields = ('article', 'enterprise_struct',)
    raw_id_fields = ('article', 'enterprise_struct',)
    list_select_related = ('article', 'enterprise_struct',)
