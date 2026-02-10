from django.db.models import Q
from django_filters import rest_framework as filters

from approvals.models import Approval
from articles.choices import ArticleType
from users.models import User
from utils.filterset import SearchFilterSet


class ApprovalListViewChoices:
    PROJECT = 'project'
    ARTICLE = 'article'
    INFO = 'info'

    CHOICES = (
        (PROJECT, 'Проекты'),
        (ARTICLE, 'Статьи'),
        (INFO, 'ИП'),
    )


class ApprovalListUserTypeChoices:
    IM_APPROVAL = 'im_approval'
    AUTHOR = 'author'

    CHOICES = (
        (IM_APPROVAL, 'Я согласующий'),
        (AUTHOR, 'Автор'),
    )


class FilterViewMixin:
    def filter_view(self, qs, name, values):
        filters = Q()
        for item in values.split(','):
            item = item.strip()
            if item == ApprovalListViewChoices.INFO:
                filters |= Q(info_message_id__isnull=False)
            elif item == ApprovalListViewChoices.ARTICLE:
                filters |= Q(article__type=ArticleType.ARTICLE)
            elif item == ApprovalListViewChoices.PROJECT:
                filters |= Q(article__type=ArticleType.PROJECT)
            else:
                return qs.none()
        return qs.filter(filters)


class ApprovalListFilter(FilterViewMixin, SearchFilterSet):
    search_fields = (
        'info_message__number',
        'info_message__about',
        'article__title',
    )
    view = filters.CharFilter(method='filter_view')
    user_type = filters.ChoiceFilter(method='filter_user_type', choices=ApprovalListUserTypeChoices.CHOICES)

    class Meta:
        model = Approval
        fields = (
            'user',
            'status',
            'need_approval',
        )

    def filter_user_type(self, qs, name, value):
        if not value:
            return qs
        if value == ApprovalListUserTypeChoices.IM_APPROVAL:
            return qs.filter(user=self.request.user)
        if value == ApprovalListUserTypeChoices.AUTHOR:
            return qs.filter(Q(info_message__author=self.request.user.pk) | Q(article__author=self.request.user.pk))
        return qs.none()


class ForApprovalListFilter(FilterViewMixin, SearchFilterSet):
    search_fields = (
        'name',
    )
    status = filters.CharFilter(field_name='common_status')
    view = filters.CharFilter(method='filter_view')
    user_id = filters.ModelChoiceFilter(queryset=User.objects.all())
