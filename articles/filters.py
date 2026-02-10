from django.db.models import F
from django.utils import timezone as tz
from django_filters import rest_framework as filters
from django_filters.rest_framework import FilterSet, ChoiceFilter

from approvals.models import Approval
from articles.choices import ArticleType, ArticleAttachmentType
from articles.models import New, Article, ArticleComment, NewQuerySet, TestQuestion, ArticleAttachment
from info_messages.filters import MsgTypeFilterMixin
from utils.filterset import SearchFilterSet
import re


class NewFilter(SearchFilterSet):
    """
    Фильтр новостей
    """
    search_fields = ('title',)

    class Meta:
        model = New
        fields = (
            'article',
        )

    def filter_queryset(self, queryset):
        qs: NewQuerySet = super().filter_queryset(queryset)
        qs = qs.annotate_views_count()
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.select_related('author')
        return qs


class NewDetailFilter(FilterSet):
    class Meta:
        model = New
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)  # type: NewQuerySet
        qs = qs.annotate_views_count()
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.select_related('author').prefetch_related('functions')
        return qs


class NewTapeViewChoices:
    INFO = 'info'
    BASE = 'base'
    NEWS = 'news'
    PROJECT = 'project'

    CHOICES = (
        (INFO, 'Инфо-письма'),
        (BASE, 'База знаний'),
        (NEWS, 'Новости'),
        (PROJECT, 'Проекты'),
    )


class NewTapeFilter(FilterSet):
    view = ChoiceFilter(method='filter_view', choices=NewTapeViewChoices.CHOICES)
    is_favorite = filters.BooleanFilter(method='filter_is_favorite')

    class Meta:
        model = New
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter(
            plan_public_date__lte=tz.now(),
            is_view=True,
            is_delete=False,
        ).filter_permission(self.request.user)
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_views_count()
        qs = qs.select_related('author')
        return qs.order_by('-plan_public_date')

    def filter_view(self, qs, name, value):
        """
        Инф. письма (для новостей, у которых заполнен параметр Новость.Инфописьмо)
        База знаний (для новостей, у которых заполнен параметр Новость.Статья и Статья.Тип = “Статья“)
        Новости (для новостей, у которых параметры Новость.Инфомисьмо = NULL и Новость.Статья = NULL)
        Проекты (для новостей, у которых заполнен параметр Новость.Статья и Статья.Тип = “Проект“)
        """
        if value == NewTapeViewChoices.INFO:
            return qs.filter(info_message_id__isnull=False)
        elif value == NewTapeViewChoices.BASE:
            return qs.filter(article__type=ArticleType.ARTICLE)
        elif value == NewTapeViewChoices.PROJECT:
            return qs.filter(article__type=ArticleType.PROJECT)
        elif value == NewTapeViewChoices.NEWS:
            return qs.filter(
                article_id__isnull=True,
                info_message_id__isnull=True,
            )
        return qs

    def filter_is_favorite(self, qs, name, value):
        if value:
            qs = qs.filter(favourites=self.request.user)
        return qs


class ArticleTrashFilter(SearchFilterSet):
    """
    Фильтр статей
    """
    search_fields = ('title',)

    class Meta:
        model = Article
        fields = (
            'type',
        )

    def filter_queryset(self, queryset):
        user = self.request.user
        qs = super().filter_queryset(queryset)
        qs = qs.filter_delete_permission(user)
        return qs


class ArticleFilter(SearchFilterSet):
    """
    Фильтр статей
    """
    search_method = 'icontains'
    search_params = {
        'q': ['title'],
        'q_content': ['content_html']
    }
    is_delete = filters.BooleanFilter()
    change_date_gte = filters.DateFilter(field_name='change_dt__date', lookup_expr='gte')
    change_date_lte = filters.DateFilter(field_name='change_dt__date', lookup_expr='lte')
    q_content = filters.CharFilter(method='filter_content_search', help_text='Поиск по контенту')
    q = filters.CharFilter(method='filter_search', help_text='Поиск')

    class Meta:
        model = Article
        fields = (
            'type',
        )

    def filter_content_search(self, queryset, name, value):
        return queryset

    def filter_search(self, queryset, name, value):
        return queryset

    def search_query(self, queryset):
        search_fields = []
        search_value = None
        for field_name, fields in self.search_params.items():
            value = self.data.get(field_name, None)
            if not value:
                continue
            search_value = value
            search_fields.extend(self.search_params[field_name])
        if search_value:
            queryset = queryset.t_search(fields=search_fields, search_text=search_value)
        return queryset

    def filter_queryset(self, queryset):
        user = self.request.user
        is_local = self.request.is_local_environment
        qs = super().filter_queryset(queryset)
        if not self.data.get('is_delete', None):
            qs = qs.filter_permission(user).filter(is_delete=False)
        else:
            qs = qs.filter_delete_permission(user)
        qs = qs.annotate_unpublished_changes()
        qs = self.search_query(qs)
        return qs.secret_filter(is_local)


class ArticleDetailFilter(FilterSet):
    """
    Фильтр просмотра
    """
    is_delete = filters.BooleanFilter()

    class Meta:
        model = Article
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.annotate_views_count()
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_comments_count()
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_unpublished_changes()
        qs = qs.select_related(
            'author',
            'author__leader__post__staff_group',
            'change_last_user',
            'change_last_user__leader__post__staff_group',
        )
        qs = qs.prefetch_related(
            'functions',
            'approvals',
            'approvals__author',
            'approvals__user',
            'categories',
        )
        if not self.data.get('is_delete', None):
            qs = qs.filter_permission(self.request.user).active()
        else:
            qs = qs.filter_delete_permission(self.request.user)
        return qs


class ArticleRestoreFromTrashDetailFilter(FilterSet):
    """
    Фильтр восстановления из корзины
    """
    class Meta:
        model = Article
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.filter_permission(self.request.user)
        return qs


class ArticleFavouritesListFilter(MsgTypeFilterMixin, SearchFilterSet):

    class Meta:
        model = Article
        fields = (
            'type',
        )

    def filter_queryset(self, queryset):
        queryset = queryset.order_by('-id')
        qs = super().filter_queryset(queryset)
        qs = qs.filter(favourites=self.request.user)
        qs = qs.annotate(author_fio=F('author__fio'))
        qs = qs.annotate(author_email=F('author__email'))
        qs = qs.annotate_my_favourite(self.request.user)
        qs = qs.annotate_my_like(self.request.user)
        qs = qs.annotate_my_dislike(self.request.user)
        qs = qs.prefetch_related(
            'functions',
            'views',
        )
        qs = qs.annotate_likes_count()
        qs = qs.annotate_dislikes_count()
        qs = qs.annotate_views_count()
        return qs


class ArticleAutoCompleteFilter(SearchFilterSet):
    """
    Фильтр автокомлита статей
    """
    search_fields = ('title',)
    is_delete = filters.BooleanFilter()

    class Meta:
        model = Article
        fields = (
        )

    def filter_queryset(self, queryset):
        user = self.request.user
        qs = super().filter_queryset(queryset)
        if not self.data.get('is_delete', None):
            qs = qs.filter_permission(user).filter(is_delete=False)
        else:
            qs = qs.filter_delete_permission(user)
        return qs


class ArticleCommentFilter(SearchFilterSet):
    search_fields = ('comment',)

    class Meta:
        model = ArticleComment
        fields = (
            'is_admin_chat',
            'is_system',
        )

    @property
    def qs(self):
        qs = super().qs
        qs = qs.filter(
            article=self.request.parser_context['kwargs']['pk'],
            parent__isnull=True
        ).select_related('user').prefetch_related('comments')
        return qs


class ArticleApprovalsFilter(SearchFilterSet):
    search_fields = ()

    class Meta:
        model = Approval
        fields = (
            'need_approval',
        )

    @property
    def qs(self):
        qs = super().qs
        qs = qs.filter(article=self.request.parser_context['kwargs']['pk'])
        return qs


class ArticleTestQuestionFilter(SearchFilterSet):

    class Meta:
        model = TestQuestion
        fields = (
        )

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        qs = qs.order_by('-create_dt')
        qs = qs.filter(article_id=self.request.parser_context['kwargs']['article_id'])
        qs = qs.annotate(author_fio=F('author__fio'))
        return qs


class TestQuestionFilter(SearchFilterSet):
    article_id = filters.ModelChoiceFilter(queryset=Article.objects.all())
    random = filters.BooleanFilter(method='get_random')

    class Meta:
        model = TestQuestion
        fields = (
        )

    def get_random(self, queryset, field_name, value):
        return queryset.order_by('?')

    def filter_queryset(self, queryset):
        user = self.request.user
        staff_group_id = user.get_staff_group_id()
        qs = super().filter_queryset(queryset)
        if staff_group_id:
            qs = qs.by_posts([staff_group_id])
        if not self.data.get('random', None):
            qs = qs.order_by('-create_dt')
        qs = qs.annotate(author_fio=F('author__fio'))
        return qs


class ArticleMediaFilter(SearchFilterSet):
    search_fields = ('name', )
    type = ChoiceFilter(field_name='type', choices=ArticleAttachmentType.CHOICES)

    class Meta:
        model = ArticleAttachment
        fields = []


class ExportArticleListFilter(FilterSet):
    article_id = filters.NumberFilter(field_name='id')
    type = ChoiceFilter(field_name='type', choices=ArticleType.CHOICES)
    change_date_gte = filters.DateFilter(field_name='change_dt__date', lookup_expr='gte')
    change_date_lte = filters.DateFilter(field_name='change_dt__date', lookup_expr='lte')
    status = filters.CharFilter(method='filter_status')
    approvals_id = filters.CharFilter(method='filter_approvals_id')
    functions_id = filters.CharFilter(method='filter_functions_id')

    class Meta:
        model = Article
        fields = [
            'is_secret',
            'is_delete'
        ]

    def filter_status(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(status__in=values)

    def filter_approvals_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(approvals__user_id__in=values)

    def filter_functions_id(self, queryset, name, value):
        values = set(re.split(r',\s?|\s|\s?&\s?|;\S?', value))
        return queryset.filter(functions__id__in=values)
