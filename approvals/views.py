from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from approvals.choices import ApprovalStatus
from approvals.filters import ApprovalListFilter, ForApprovalListFilter
from approvals.models import Approval
from approvals.serializers import (
    ApprovalListSerializer, ApprovalAgreedSerializer, ForApprovalSerializer
)
from articles.choices import ArticleStatus
from info_messages.choices import InfoMessageStatus
from info_messages.models import InfoMessage
from utils.views import MultiSerializerViewSet


class ApprovalViewSet(MultiSerializerViewSet):
    queryset = Approval.objects.all()
    filtersets = {
        'list': ApprovalListFilter,
    }
    serializers = {
        'list': ApprovalListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список согласований
        """
        return super().list(request, *args, **kwargs)


class ApprovalChangeStatusViewSet(MultiSerializerViewSet):
    queryset = Approval.objects.all()
    serializers = {
        'agreed': ApprovalAgreedSerializer,
        'on_revision': ApprovalAgreedSerializer,
    }

    def agreed(self, request, *args, **kwargs):
        """
        Согласовать (согласование)
        """
        approval: Approval = self.get_approval()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.validated_data.get('comment', '')
        plan_public_date = serializer.validated_data.get('plan_public_date')
        is_publish_immediately = serializer.validated_data.get('is_publish_immediately')
        info_message = approval.info_message
        if info_message and approval.is_role_fin_im():
            info_message.check_tasks_dates(
                plan_public_date=plan_public_date,
                is_publish_immediately=is_publish_immediately)
        approval.agreed(request.user, comment)
        self.change_status(approval, comment, plan_public_date, is_publish_immediately)
        return Response(dict(status=approval.status))

    def on_revision(self, request, *args, **kwargs):
        approval = self.get_approval()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.validated_data.get('comment', '')
        plan_public_date = serializer.validated_data.get('plan_public_date')
        is_publish_immediately = serializer.validated_data.get('is_publish_immediately')
        approval.to_draft(self.request.user, comment)
        self.change_status(approval, comment, plan_public_date, is_publish_immediately)
        return Response(dict(status=approval.status))

    def get_approval(self):
        approval = self.get_object()
        is_admin = self.request.user.is_role_admin_or_super_admin()
        if not (approval.user_id == self.request.user.pk or is_admin):
            raise PermissionDenied('Действие доступно только согласующему, администратору портала или суперадмину')
        if approval.status != ApprovalStatus.ON_APPROVAL:
            raise PermissionDenied('Статус должен быть "На согласовании"')
        return approval

    def change_status(self, approval, comment, plan_public_date=None, is_publish_immediately=None):
        main_obj = approval.article or approval.info_message
        if isinstance(main_obj, InfoMessage):
            if is_publish_immediately is not None:
                main_obj.is_publish_immediately = is_publish_immediately
            if plan_public_date:
                main_obj.plan_public_date = plan_public_date
            main_obj.check_publish_immediately(save=True)

            if approval.status == ApprovalStatus.AGREED:
                approval.make_im_agreed(self.request.user, comment)
            else:
                approval.make_im_on_revision(self.request.user, comment)
        else:
            if approval.status == ApprovalStatus.AGREED:
                approval.make_article_agreed(self.request.user, comment)
            else:
                approval.make_article_on_revision(self.request.user, comment)


class ForApprovalViewSet(MultiSerializerViewSet):
    queryset = Approval.objects.get_for_approval()
    filtersets = {
        'list': ForApprovalListFilter,
        'counts': None,
    }
    serializers = {
        'list': ForApprovalSerializer,
        'counts': None
    }

    def list(self, request, *args, **kwargs):
        """
        Список согласований
        """
        return super().list(request, *args, **kwargs)

    def counts(self, request, *args, **kwargs):
        """
        Просмотр счетчиков
        """
        user_id = request.query_params.get('user_id', None)
        qs = Approval.objects.get_for_approval_counts(user_id)
        status_list = list(InfoMessageStatus.FOR_APPROVAL_LIST)
        status_list.append(ArticleStatus.ON_ACTUALIZATION)
        data = {i: 0 for i in status_list}
        data.update({i['common_status']: i['status_count'] for i in qs})
        data['all'] = sum(data.values())
        return Response(data)
