import io
import uuid
import zipfile
from datetime import datetime

from django.conf import settings
from django.core.exceptions import BadRequest
from django.db import transaction
from django.db.models import Count, Max
from django.forms import BooleanField
from django.http import HttpResponse, Http404
from django.utils.encoding import escape_uri_path
from django.utils.timezone import now as tz_now
from django.views import generic
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.generics import ListAPIView, GenericAPIView
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet
from utils.views import ChoicesViewMixin

from approvals.choices import ApprovalStatus
from approvals.models import Approval
from articles.models import New
from dictionaries.choices import CategoryUserType
from info_messages.choices import InfoMessageStatus, InfoMessageChainType
from info_messages.excel import ExportInfoMessage, ExportInfoMessageSubTasks, ExportRecipients
from info_messages.filters import (
    InfoMessageListFilter, InfoMessageDetailFilter, InfoMessageDateListFilter,
    InfoMessageCommentFilter, InfoMessageTitleListFilter, InfoMessageApprovalsFilter,
    InfoMessageTasksListFilter, InfoMessageAutoCompleteFilter, InfoMessageRecipientFilter,
    InfoMessageFavouritesListFilter, InfoMessageRestoreFromTrashDetailFilter,
    InfoMessageTrashListFilter, ExportInfoMessageListFilter, RequestInfoMessageFilter
)
from info_messages.models import (
    InfoMessage, InfoMessageLike, InfoMessageComment, InfoMessageAttachment,
    InfoMessageTask, InfoMessageLocking, RequestInfoMessage
)
from info_messages.models import InfoMessageRecipient
from info_messages.serializers import (
    InfoMessageListSerializer, InfoMessageDetailSerializer, InfoMessageManyDeleteSerializer,
    InfoMessageDateListSerializer, InfoMessageCommentSerializer, InfoMessageRecipientSerializer,
    InfoMessageCommentCreateSerializer, InfoMessageTitleListSerializer, InfoMessageCreateEditSerializer,
    InfoMessageChainSerializer, InfoMessageCopySerializer, InfoMessageAgreedSerializer, ApprovalSerializer,
    InfoMessageTasksListSerializer, InfoMessageTasksCreate, InfoMessageTasksReject, InfoMessageAutoCompleteSerializer,
    InfoMessagePermissionsSerializer, InfoMessageFavouritesListSerializer, InfoMessageCommentUpdateSerializer,
    InfoMessageSubTasksSerializer, InfoMessageLockingSerializer, InfoMessagePosStockSerializer,
    RequestInfoMessageCreateEditSerializer, RequestInfoMessageListSerializer, RequestInfoMessageDetailSerializer
)
from info_messages.tasks import (
    get_and_create_subtasks_from_asuz, get_subtasks_from_asuz_and_send_to_email
)
from sap_hr.excel import ExportEnterpriseStruct, ExportFullEnterpriseStruct
from utils.authentications import TokenAuthSupportQueryString, AdfsAuthSupportQueryString
from utils.paginations import LargeResultsSetPagination
from utils.permission_objects import (
    InfoMessagePermissions, InfoMessageCommentPermissions, RequestInfoMessagePermissions)
from utils.utils import set_permissions_to_comment
from utils.views import MultiSerializerViewSet, BaseLikeFavouriteView
from utils.wkhtmltopdf_toc.views import PDFTemplateResponse
from info_messages.choices import InfoMessageAccess, NotificationAccess, RequestInfoMessageStatus


class InfoMessageViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(is_delete=False)
    filtersets = {
        'list': InfoMessageListFilter,
        'retrieve': InfoMessageDetailFilter,
    }
    serializers = {
        'list': InfoMessageListSerializer,
        'retrieve': InfoMessageDetailSerializer,
        'create': InfoMessageCreateEditSerializer,
        'update': InfoMessageCreateEditSerializer,
        'partial_update': InfoMessageCreateEditSerializer,
        'many_delete': InfoMessageManyDeleteSerializer,
    }
    objects_permission_class = InfoMessagePermissions

    def list(self, request, *args, **kwargs):
        """
        Список инфописем
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание инфописьма
        """
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр инфописьма
        """
        # Засчитать просмотр
        info_message = self.get_object()  # type: InfoMessage
        info_message.add_view(self.request.user)
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование инфописьма
        """
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактироание инфописьма
        """
        return super().partial_update(request, *args, **kwargs)

    @transaction.atomic()
    def destroy(self, request, *args, **kwargs):
        """
        Удаление инфописьма
        """
        instance = self.get_object()  # type: InfoMessage
        instance.destroy()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @transaction.atomic()
    def many_delete(self, request, *args, **kwargs):
        """
        Удаление множества инфописем
        """
        serializer = self.get_serializer(data=request.data)  # type: InfoMessageManyDeleteSerializer
        serializer.is_valid(raise_exception=True)
        info_message_ids = serializer.validated_data['ids']
        for info_message in InfoMessage.objects.filter(pk__in=info_message_ids):
            info_message.destroy()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_object(self):
        instance = super().get_object()
        instance.check_secret(self.request.is_local_environment)
        instance.check_permission(user=self.request.user)
        return instance


class InfoMessageTrashViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(is_delete=True)

    filtersets = {
        'trash': InfoMessageTrashListFilter,
    }
    serializers = {
        'trash': InfoMessageListSerializer,
    }

    def trash(self, request, *args, **kwargs):
        """
        Список инфописем в корзине
        """
        return super().list(request, *args, **kwargs)


class InfoMessageRestoreFromTrashViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(is_delete=True)
    filtersets = {
        'restore_from_trash': InfoMessageRestoreFromTrashDetailFilter,
    }

    def restore_from_trash(self, request, *args, **kwargs):
        info_message = self.get_object()  # type: InfoMessage
        info_message.is_delete = False
        info_message.save()
        New.objects.filter(info_message_id=info_message.id).update(is_delete=False)
        return Response(status=status.HTTP_200_OK)


class ExportInfoMessageView(MultiSerializerViewSet):
    filtersets = {
        'export_to_excel': ExportInfoMessageListFilter,
    }

    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    queryset = InfoMessage.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        info_messages = self.filter_queryset(self.get_queryset())
        info_messages = info_messages.prefetch_related(
            'articles',
            'functions',
        )
        info_messages = info_messages.order_by('id')
        info_messages = info_messages.annotate_views_count()
        info_messages = info_messages.annotate_likes_count()
        info_messages = info_messages.annotate_comments_count()
        info_messages = info_messages.annotate_initiator_fio()
        info_messages = info_messages.annotate_author_fio()
        info_messages = info_messages.annotate(attachments_count=Count('attachments'))
        info_messages = info_messages.annotate(status_create_dt=Max('history_status__create_dt'))

        file_bytes = ExportInfoMessage().export_to_excel(info_messages)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список инфописем от")} ' \
                                          f'{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        return response


class RecipientsExportViewSet(MultiSerializerViewSet):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    queryset = InfoMessage.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        info_message = self.get_object()
        recipients = info_message.infomessagerecipient_set.all()
        file_bytes = ExportRecipients().export_to_excel(recipients)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список получателей письма")} ' \
                                          f'{escape_uri_path(info_message.get_number())}.xlsx'
        return response


class InfoMessageFavouritesViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(is_delete=False)
    filtersets = {
        'list': InfoMessageFavouritesListFilter,
    }
    serializers = {
        'list': InfoMessageFavouritesListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список избранных инфописем
        """
        return super().list(request, *args, **kwargs)


class InfoMessageLikeViewSet(BaseLikeFavouriteView, MultiSerializerViewSet):
    object_name = 'info_message'
    model_like = InfoMessageLike
    queryset = InfoMessage.objects.filter(is_delete=False)


class InfoMessageDateListViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(
        is_delete=False,
        plan_public_date__isnull=False
    )
    filtersets = {
        'list': InfoMessageDateListFilter,
    }
    serializers = {
        'list': InfoMessageDateListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список дат инфо писем
        """
        return super().list(request, *args, **kwargs)


class InfoMessageTitleListViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.filter(is_delete=False)
    filtersets = {
        'list': InfoMessageTitleListFilter,
    }
    serializers = {
        'list': InfoMessageTitleListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список заголовков инфо писем
        """
        return super().list(request, *args, **kwargs)


class InfoMessageCommentViewSet(MultiSerializerViewSet):
    queryset = InfoMessageComment.objects.all()

    filtersets = {
        'list': InfoMessageCommentFilter,
    }
    serializers = {
        'list': InfoMessageCommentSerializer,
        'create': InfoMessageCommentCreateSerializer,
        'update': InfoMessageCommentUpdateSerializer,
    }
    objects_permission_class = InfoMessageCommentPermissions

    def list(self, request, *args, **kwargs):
        """
        Список комментариев инфописем
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание комментария инфописем
        """
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """
        Редактирование комментария
        """
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление комментария
        """
        return super().destroy(request, *args, **kwargs)

    def get_object(self):
        comment = super().get_object()  # type: InfoMessageComment
        is_admin_category = InfoMessageComment.objects.filter(
            info_message__articles__categories__category_users__user_id=self.request.user,
            info_message__articles__categories__category_users__type=CategoryUserType.ADMIN,
        ).exists()
        if (
                comment.user_id != self.request.user and
                not is_admin_category and
                not self.request.user.is_role_super_admin()
        ):
            raise PermissionError(
                'Редактировать и удалять может только автор комментария ИЛИ'
                ' администратор категории ИЛИ пользователь '
                'с ролью супер админ'
            )
        return comment

    def set_permission_result_many(self, response):
        set_permissions_to_comment(response, self.objects_permission_class, self.request.user)


class InfoMessageChainViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.all()
    serializers = {
        'list': InfoMessageChainSerializer,
    }

    def list(self, request, *args, **kwargs):
        info_message = self.get_object()  # type: InfoMessage
        parent_id = info_message.parent_id or info_message.id
        chain_qs = InfoMessage.objects.chain(parent_id).order_by('create_dt')
        serializer = InfoMessageChainSerializer(chain_qs, many=True, context=self.get_serializer_context())
        return Response(dict(
            results=serializer.data,
            count=len(serializer.data),
        ))


class InfoMessageCopyViewSet(GenericViewSet):
    queryset = InfoMessage.objects.filter(is_delete=False)
    serializer_class = InfoMessageCopySerializer

    def copy(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        chain_type = serializer.validated_data.get('chain_type')
        is_copy_attachments = serializer.validated_data['is_copy_attachments']
        if chain_type:
            copy = self.create_chain(chain_type, is_copy_attachments)
        else:
            copy = self.create_copy(is_copy_attachments)
        return Response({
            'id': copy.pk,
        })

    def create_copy(self, is_copy_attachments):
        info_message: InfoMessage = self.get_object()
        # Выполняем тут. Следующей строкой info_message.pk обнуляется
        return info_message.make_copy(
            is_copy_attachments,
            request_user=self.request.user
        )

    @transaction.atomic(durable=True)
    def create_chain(self, chain_type, is_copy_attachments):
        info_message = self.get_object()  # type: InfoMessage
        copy = self.copy_chain_message(info_message, chain_type)
        copy.save()
        info_message.copy_approvals(copy, user=self.request.user)  # Копирование согласующих
        copy.copy_tasks(info_message, user=self.request.user)  # Копирование задач
        copy.save_enterprise_struct(
            list(info_message.enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_postgroup(
            list(info_message.post_groups.all().values_list('id', flat=True))
        )
        copy.save_notification_enterprise_structures(
            list(info_message.notification_enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_notification_post_groups(
            list(info_message.notification_post_groups.all().values_list('id', flat=True))
        )
        copy.posts.add(*info_message.posts.all())  # Копирование должностей
        copy.articles.add(*info_message.articles.all())  # Копирование статей
        copy.functions.add(*info_message.functions.all())  # Копирование функций
        # Копирование вложений
        if is_copy_attachments:
            info_message.copy_attachments(copy)
        return copy

    def copy_chain_message(self, info_message, chain_type):
        parent = info_message.parent if info_message.parent_id else info_message
        copy = InfoMessage(
            chain_type=chain_type,
            initiator_id=info_message.initiator_id,
            author=self.request.user,
            change_last_user=self.request.user,
            title_img=info_message.title_img,
            to=info_message.to,
            geography_id=info_message.geography_id,
            recipient=info_message.recipient,
            about=info_message.about,
            control=info_message.control,
            content_html=info_message.content_html,
            access_type=info_message.access_type,
            plan_public_date=info_message.plan_public_date,
            need_send_my_work=info_message.need_send_my_work,
            is_email=info_message.is_email,
            is_secret=info_message.is_secret,
            status=InfoMessageStatus.DRAFT,
            is_delete=False,
            recipient_count=0,
            is_stock=info_message.is_stock,
            is_pos=info_message.is_pos,
            stock_pos_valid_from_date=info_message.stock_pos_valid_from_date,
            stock_pos_valid_to_date=info_message.stock_pos_valid_to_date,
            init_function_id=info_message.init_function_id,
            distribution_channel_codes=info_message.distribution_channel_codes,
            notification_access=info_message.notification_access,
            notification_distribution_channel_codes=info_message.notification_distribution_channel_codes,
            copy_emails=info_message.copy_emails,
            copy_participant=info_message.copy_participant,
            number='draft'
        )
        if chain_type != InfoMessageChainType.NEW:
            copy.parent_id = parent.id
        if copy.is_chain_addition():
            copy.content_html = ''
        return copy


class InfoMessageApprovalsView(MultiSerializerViewSet):
    queryset = Approval.objects.all()
    filtersets = {
        'list': InfoMessageApprovalsFilter,
    }
    serializers = {
        'list': ApprovalSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список согласований инфописем
        """
        return super().list(request, *args, **kwargs)


class InfoMessageAttachmentsGetZipView(MultiSerializerViewSet):
    authentication_classes = [TokenAuthSupportQueryString, AdfsAuthSupportQueryString]

    def list(self, request, *args, **kwargs):
        """
        Архив вложений к информационному письму
        """

        # создадим ZIP
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
            article = InfoMessage.objects.filter(pk=kwargs['pk']).prefetch_related('attachments').first()
            if not article:
                raise Http404

            for i in article.attachments.all():
                filename = i.get_filename()
                data = i.get_file_data()
                # добавим файл в архив
                zip_file.writestr(filename, data.getvalue())

        #  вернём ZIP
        response = HttpResponse(buffer.getvalue())
        response['Content-Type'] = 'application/x-zip-compressed'
        response['Content-Disposition'] = 'attachment; filename=attachments.zip'
        return response

    def get_file_url(self, attachment: InfoMessageAttachment):
        if settings.AWS_PROXY_DOWNLOAD:
            return settings.AWS_PROXY_DOWNLOAD + attachment.url
        if 'http' in attachment.url:
            return attachment.url
        raise BadRequest('Не удалось получить ссылки на файлы')


class InfoMessageChangeStatusView(MultiSerializerViewSet):
    queryset = InfoMessage.objects.all()
    serializers = {
        'agreed': InfoMessageAgreedSerializer,
        'agreed_for': InfoMessageAgreedSerializer,
    }

    def on_approval(self, request, *args, **kwargs):
        """
        Отправить на согласование
        """
        info_message: InfoMessage = self.get_object()
        self._check_permissions(info_message)
        info_message.on_approval(request_user=request.user)
        return Response(dict(status=info_message.status))

    def agreed_for(self, request, *args, **kwargs):
        """
        Список "Согласовать за"
        """
        info_message = self.get_object()
        self._check_permissions(info_message)
        self._check_status(info_message, [InfoMessageStatus.ON_APPROVAL])

        approvals = Approval.objects.filter(info_message=info_message, need_approval=True).all()
        serializer = ApprovalSerializer(approvals, many=True)
        context = []
        if approvals:
            context = [dict(item) for item in serializer.data]
        return Response(context)

    def agreed(self, request, *args, **kwargs):
        """
        Согласовать за
        """
        info_message = self.get_object()
        self._check_permissions(info_message)
        self._check_status(info_message, [InfoMessageStatus.ON_APPROVAL])
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        approval_id = serializer.validated_data['approval_id']

        # согласуем текущую запись
        approval = get_object_or_404(Approval, pk=approval_id)
        approval.valid_plan_public_date()
        info_message = approval.make_im_agreed(request_user=request.user)
        return Response(dict(status=info_message.status))

    def published(self, request, *args, **kwargs):
        """
        Опубликовать
        """
        info_message = self.get_object()
        self._check_permissions(info_message)
        self._check_status(info_message, [InfoMessageStatus.AGREED], True)
        info_message.status = InfoMessageStatus.PUBLISHED
        info_message.change_last_user = self.request.user
        info_message.save()
        if info_message.creation_request:
            info_message.creation_request.set_status_done()
        info_message.create_history_status(create_user=self.request.user)
        info_message.create_comment(request.user)
        return Response(dict(status=info_message.status))

    def on_revision(self, request, *args, **kwargs):
        """
        Требуется доработка инфописьма
        """
        info_message = self.get_object()
        self._check_permissions(info_message)
        if info_message.status != InfoMessageStatus.PUBLISHED or not info_message.is_relevant:
            raise ValidationError(
                {'user': [
                    f'Дополнить/исправить можно только письмо в статусе '
                    f'"{InfoMessageStatus.PUBLISHED}“ или “Исходное письмо удалено“'
                ]},
                code='invalid'
            )

        serializer = InfoMessageCopySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        chain_type = serializer.validated_data.get('chain_type')
        is_copy_attachments = serializer.validated_data['is_copy_attachments']
        if chain_type:
            if chain_type == InfoMessageChainType.CORRECTION:
                children = InfoMessage.objects.chain(info_message.parent_id or info_message.id)
                for child in children:
                    child.is_relevant = False
                    child.save()
                    child.create_history_status(comment='Исправление цепочки писем')
            copy = self.create_chain(chain_type, is_copy_attachments)
        else:
            copy = self.create_copy(is_copy_attachments)
        return Response({
            'id': copy.pk,
        })

    @transaction.atomic()
    def create_copy(self, is_copy_attachments):
        info_message = self.get_object()  # type: InfoMessage
        # Выполняем тут. Следующей строкой info_message.pk обнуляется
        copy = InfoMessage(
            initiator_id=info_message.initiator_id,
            author=self.request.user,
            change_last_user=self.request.user,
            title_img=info_message.title_img,
            number='КОПИЯ!!!',  # todo: X5IS-263 Логику пока не сделать. блокируется другой задачей.
            to=info_message.to,
            geography_id=info_message.geography_id,
            recipient=info_message.recipient,
            about=info_message.about,
            control=info_message.control,
            content_html=info_message.content_html,
            access_type=info_message.access_type,
            plan_public_date=info_message.plan_public_date,
            need_send_my_work=info_message.need_send_my_work,
            is_email=info_message.is_email,
            is_secret=info_message.is_secret,
            status=InfoMessageStatus.DRAFT,
            is_delete=False,
            recipient_count=0,
            is_stock=info_message.is_stock,
            is_pos=info_message.is_pos,
            stock_pos_valid_from_date=info_message.stock_pos_valid_from_date,
            stock_pos_valid_to_date=info_message.stock_pos_valid_to_date,
            init_function_id=info_message.init_function_id,
            distribution_channel_codes=info_message.distribution_channel_codes,
            notification_access=info_message.notification_access,
            notification_distribution_channel_codes=info_message.notification_distribution_channel_codes,
        )
        copy.save()
        self.copy_approvals(info_message, copy)  # Копирование согласующих
        self.copy_tasks(info_message, copy)  # Копирование согласующих
        copy.posts.add(*info_message.posts.all())  # Копирование должностей
        copy.categories.add(*info_message.categories.all())  # Копирование категорий
        copy.functions.add(*info_message.functions.all())  # Копирование функций
        # Копирование вложений
        if is_copy_attachments:
            self.copy_attachments(info_message, copy)
        return copy

    @transaction.atomic()
    def create_chain(self, chain_type, is_copy_attachments):
        info_message = self.get_object()  # type: InfoMessage
        copy = self.copy_chain_message(info_message, chain_type)
        copy.save()
        self.copy_approvals(info_message, copy)  # Копирование согласующих
        copy.copy_tasks(info_message, user=self.request.user)  # Копирование задач
        copy.save_enterprise_struct(
            list(info_message.enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_postgroup(
            list(info_message.post_groups.all().values_list('id', flat=True))
        )
        copy.save_notification_enterprise_structures(
            list(info_message.notification_enterprise_structures.all().values_list('id', flat=True))
        )
        copy.save_notification_post_groups(
            list(info_message.notification_post_groups.all().values_list('id', flat=True))
        )
        copy.posts.add(*info_message.posts.all())  # Копирование должностей
        copy.articles.add(*info_message.articles.all())  # Копирование статей
        copy.functions.add(*info_message.functions.all())  # Копирование функций
        # Копирование вложений
        if is_copy_attachments:
            self.copy_attachments(info_message, copy)
        return copy

    def copy_chain_message(self, info_message, chain_type):
        parent = info_message.parent if info_message.parent_id else info_message
        chain_count = InfoMessage.objects.chain(parent.id).count()
        return InfoMessage(
            parent_id=parent.id,
            chain_type=chain_type,
            initiator_id=info_message.initiator_id,
            author=self.request.user,
            change_last_user=self.request.user,
            title_img=info_message.title_img,
            number=f'{parent.number}/{chain_count + 1}',
            to=info_message.to,
            geography_id=info_message.geography_id,
            recipient=info_message.recipient,
            about=info_message.about,
            control=info_message.control,
            content_html=info_message.content_html,
            access_type=info_message.access_type,
            plan_public_date=info_message.plan_public_date,
            need_send_my_work=info_message.need_send_my_work,
            is_email=info_message.is_email,
            is_secret=info_message.is_secret,
            status=InfoMessageStatus.DRAFT,
            is_delete=False,
            recipient_count=info_message.recipient_count,
        )

    def copy_approvals(self, info_message, copy):
        approvals = Approval.objects.filter(info_message=info_message)
        approvals_for_create = []
        for approval in approvals:
            approvals_for_create.append(
                Approval(
                    info_message=copy,
                    status=ApprovalStatus.DRAFT,
                    user_id=approval.user_id,
                    status_dt=tz_now(),
                    author=self.request.user,
                )
            )
        if approvals_for_create:
            Approval.objects.bulk_create(approvals_for_create)

    def copy_attachments(self, info_message, copy):
        objects = InfoMessageAttachment.objects.filter(info_message=info_message)
        for_create = []
        for item in objects:
            item.pk = None
            item.info_message = copy
            for_create.append(item)
        if for_create:
            InfoMessageAttachment.objects.bulk_create(for_create)

    def copy_tasks(self, info_message, copy):
        objects = info_message.info_tasks.all()
        for_create = []
        user = self.request.user
        for item in objects:
            item.id = None
            item.guid = uuid.uuid4()
            item.info_message = copy
            item.create_dt = tz_now()
            item.change_dt = tz_now()
            item.create_to_asuz_dt = None
            item.rejected_dt = None
            item.create_user = user
            item.change_last_user = user
            item.is_create_asuz = False
            item.is_rejected = False

            for_create.append(item)
        if for_create:
            InfoMessageTask.objects.bulk_create(for_create)

    def _check_permissions(self, info_message: 'InfoMessage'):
        user = self.request.user
        if not user.is_role_admin_or_super_admin():
            raise ValidationError(
                {'author': ['Действие доступно только администратору портала или суперадмину']},
                code='invalid'
            )

    def _check_status(self, info_message: 'InfoMessage', accept_statuses: list, is_publication=False):
        if info_message.status not in accept_statuses:
            if is_publication:
                raise ValidationError(
                    {'status': ['Публикация информационного письма не доступна']},
                    code='invalid'
                )
            else:
                raise ValidationError(
                    {'status': [f'Статус информационного письма = {info_message.get_status_display()}']},
                    code='invalid'
                )

    def on_draft(self, request, *args, **kwargs):
        info_message: InfoMessage = self.get_object()
        self._check_permissions(info_message)
        self._check_status(
            info_message,
            [
                InfoMessageStatus.ON_APPROVAL,
                InfoMessageStatus.ON_REVISION,
                InfoMessageStatus.AGREED,
                InfoMessageStatus.REJECTED
            ]
        )

        # Бэк находит все записи согласования для данного ИП
        approvals = info_message.approvals.all()
        approvals.change_to_draft()
        # Бэк для всех найденных записей создает новые записи в сущности История статусов
        approvals.create_im_history_status(create_user=request.user)
        # Бэк присваивает ИП статус = “Черновик“
        info_message.status = InfoMessageStatus.DRAFT
        info_message.save()
        # Бэк создает запись в таблице комментариев
        info_message.create_comment(request.user)
        # Бэк создает новую запись в сущности История статусов
        info_message.create_history_status(create_user=request.user)
        # Бэк инициирует отправку email автору ИП с текстом ниже.
        info_message.email_event_notification(InfoMessageStatus.DRAFT, request_user=request.user)
        # Бек инициирует отправку email согласующим ИП с текстом ниже.
        approvals.email_event_notification('to_draft', request_user=request.user)

        return Response(dict(status=info_message.status))


class InfoMessageTasksListViewSet(MultiSerializerViewSet):
    queryset = InfoMessageTask.objects.all()
    filtersets = {
        'list': InfoMessageTasksListFilter,
    }
    serializers = {
        'list': InfoMessageTasksListSerializer,
        'retrieve': InfoMessageTasksListSerializer,
        'create': InfoMessageTasksCreate,
        'partial_update': InfoMessageTasksCreate,
        'update': InfoMessageTasksCreate,
        'reject': InfoMessageTasksReject,
    }
    objects_permission_class = InfoMessagePermissions

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.annotate_days_to_deadline()
        qs = qs.select_related(
            'create_user',
            'create_user__leader',
            'create_user__leader__post',
            'info_message',
            'asuz_deviation_type',
            'asuz_role'
        )
        qs = qs.prefetch_related(
            'enterprise_structures',
            'asuz_role_control',

        )
        return qs.order_by('-create_dt')

    def reject(self, request, *args, **kwargs):
        """
        Отклонить задачу
        """
        return self.partial_update(request, *args, **kwargs)

    def set_permission_result(self, response):
        id_ = response.data['info_message']['id']
        permissions = self.objects_permission_class(user=self.request.user).get_permissions([id_])
        response.data['permissions'] = permissions.get(id_, [])

    def set_permission_result_many(self, response):
        ids = [item['info_message']['id'] for item in response.data['results']]
        permissions = self.objects_permission_class(user=self.request.user).get_permissions(ids)
        for item in response.data['results']:
            item['permissions'] = permissions.get(item['info_message']['id'], [])

    def get_object(self):
        task: InfoMessageTask = super().get_object()
        task.check_secret(
            is_local_environment=self.request.is_local_environment
        )
        return task


class ExportInfoMessageSubTasksView(MultiSerializerViewSet):
    serializers = {
        'sub_tasks_to_email': InfoMessageSubTasksSerializer,
    }
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    queryset = InfoMessageTask.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        task: InfoMessageTask = self.get_object()
        if task.check_sub_tasks_update_status():
            get_and_create_subtasks_from_asuz.delay(task_id=task.id)  # ленивое обновление

        file_bytes = task.sub_tasks_list_file
        if not file_bytes:
            # make blank file
            file_bytes = ExportInfoMessageSubTasks().export_to_excel([])
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = 'attachment; filename={} {}.xlsx'.format(
            escape_uri_path("Список задач исполнителей от"),
            datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        )
        return response

    def load_sub_tasks(self, request, *args, **kwargs):
        task: InfoMessageTask = self.get_object()
        if task.check_sub_tasks_update_status():
            get_and_create_subtasks_from_asuz.delay(task_id=task.id)
        data = {
            "task_id": task.id,
            "task_guid": task.guid,
            "status_": task.sub_tasks_update_status,
            "last_sub_tasks_update_dt": task.sub_tasks_update_dt
        }
        return self.get_response(data=data)

    def sub_tasks_to_email(self, request, *args, **kwargs):
        task: InfoMessageTask = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.data['email']
        get_subtasks_from_asuz_and_send_to_email.delay(task.id, email)
        return Response({"status": "success"}, status=200)


class InfoMessagePermissionsViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.none()

    serializers = {
        'permissions': InfoMessagePermissionsSerializer,
    }

    def permissions(self, request, *args, **kwargs):
        """
        Права для инфо писем
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids = serializer.validated_data['ids']
        data = InfoMessagePermissions(user=request.user).get_permissions(ids=ids)
        return self.get_response(data=data)


class PublishImmediatelyViewSet(MultiSerializerViewSet):
    """
    Возвращает количество Информационных писем с
    параметром "Опубликовать немедленно"
    """
    queryset = InfoMessage.objects.filter(is_publish_immediately=True)

    def list(self, request, *args, **kwargs):
        info_messages = self.get_queryset()
        return Response(info_messages.count())


class InfoMessageAutoCompleteView(ListAPIView):
    """
    Список инфо писем для автокомплита
    """
    queryset = InfoMessage.objects.filter(is_delete=False)
    filterset_class = InfoMessageAutoCompleteFilter
    serializer_class = InfoMessageAutoCompleteSerializer
    pagination_class = LargeResultsSetPagination

    def get_queryset(self):
        return super().get_queryset().annotate_combo_about_text()


class InfoMessagePreviewView(GenericAPIView, generic.DetailView):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    context_object_name = 'info_message'
    template_name = 'distributions/info_messages_pdf.html'
    queryset = InfoMessage.objects.all()


class InfoMessageEmailPreviewView(InfoMessagePreviewView):
    template_name = 'distributions/info_messages_email.html'


class InfoMessagePDFView(InfoMessagePreviewView):

    def get(self, request, *args, **kwargs):
        info_messages = self.get_object()
        context = {'info_message': info_messages}

        response = PDFTemplateResponse(
            request=request,
            template=self.template_name,
            filename='Preview.pdf',
            context=context,
            show_content_in_browser=True,
            cmd_options={'margin-top': 10, }
        )
        return response


class InfoMessageRecipientsView(ListAPIView):
    """
    Список пользователей рассылки
    """
    queryset = InfoMessageRecipient.objects.all()
    filterset_class = InfoMessageRecipientFilter
    serializer_class = InfoMessageRecipientSerializer

    def get_queryset(self):
        im = get_object_or_404(InfoMessage.objects.active(), id=self.kwargs.get('pk'))
        qs = super().get_queryset().filter(info_message=im)
        return qs.annotate_search_fields()


class InfoMessageLockingView(MultiSerializerViewSet):
    queryset = InfoMessageLocking.objects.all()
    serializers = {
        'retrieve': InfoMessageLockingSerializer,
        'create': InfoMessageLockingSerializer,

    }

    def get_object(self, *args, **kwargs):
        info_message = get_object_or_404(InfoMessage.objects.active(), id=self.kwargs.get('pk'))
        locked = self.get_queryset().filter(
            info_message=info_message,
            user=self.request.user
        ).first()
        return locked

    def perform_destroy(self, instance):
        if instance:
            instance.delete()


class InfoMessagePosStockViewSet(MultiSerializerViewSet):
    queryset = InfoMessage.objects.all()
    serializers = {
        'partial_update': InfoMessagePosStockSerializer,
    }


class InfoMessageEnterpriseStructToExcelViewSet(MultiSerializerViewSet):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    queryset = InfoMessage.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        info_message: InfoMessage = self.get_object()
        is_notification = BooleanField().to_python(self.request.query_params.get('notification'))
        exporter = ExportEnterpriseStruct
        if is_notification:
            enterprise_structures = info_message.notification_enterprise_structures.all()
            if info_message.notification_access == NotificationAccess.EXCEL:
                exporter = ExportFullEnterpriseStruct
        else:
            enterprise_structures = info_message.enterprise_structures.all()
            if info_message.access == InfoMessageAccess.EXCEL:
                exporter = ExportFullEnterpriseStruct

        file_bytes = exporter().export_to_excel(enterprise_structures)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список оргструктур ИП")} ' \
                                          f'{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        return response


class RequestInfoMessageStatusView(ChoicesViewMixin):
    """List of request statuses."""

    choices_class = RequestInfoMessageStatus


class RequestInfoMessageViewSet(MultiSerializerViewSet):
    queryset = RequestInfoMessage.objects.all()
    filtersets = {
        'list': RequestInfoMessageFilter,
    }
    serializers = {
        'list': RequestInfoMessageListSerializer,
        'retrieve': RequestInfoMessageDetailSerializer,
        'create': RequestInfoMessageCreateEditSerializer,
        'update': RequestInfoMessageCreateEditSerializer,
        'partial_update': RequestInfoMessageCreateEditSerializer,
    }
    objects_permission_class = RequestInfoMessagePermissions

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.prefetch_related('info_message')
        return qs

    def perform_destroy(self, instance):
        exception = PermissionDenied(
            'Удаление запросов с созданным на его основании '
            'информационным письмом запрещено.'
        )
        if not instance.is_available_to_delete(self.request.user):
            raise exception
        super().perform_destroy(instance)
