import io
import zipfile
from datetime import datetime

from django.db import transaction
from django.db.models import Count, Max, F, Q
from django.http import HttpResponse, Http404
from django.utils.encoding import escape_uri_path
from django.utils.timezone import now as tz_now
from django.views import generic
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView, get_object_or_404, GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from approvals.choices import ApprovalStatus
from approvals.models import Approval
from articles.choices import ArticleStatus
from articles.excel import ExportArticle
from articles.filters import (
    ArticleFilter, ArticleAutoCompleteFilter, ArticleCommentFilter, ArticleTrashFilter,
    ArticleDetailFilter, ArticleApprovalsFilter, ArticleFavouritesListFilter,
    ArticleTestQuestionFilter, ArticleRestoreFromTrashDetailFilter, TestQuestionFilter,
    ArticleMediaFilter, ExportArticleListFilter
)
from articles.models import (
    Article, ArticleComment, ArticleLike, TestQuestion, New, ArticleAttachment,
    ArticleCategory, ArticleLocking
)
from articles.permissions import ArticlePermission
from articles.serializers import (
    ArticleCreateEditSerializer, ArticleListSerializer, ArticleAutoCompleteSerializer, ArticleDetailSerializer,
    ArticleCommentSerializer, ArticleCommentCreateSerializer, ArticleAgreedSerializer, ApprovalSerializer,
    ArticleOnActualizationSerializer, ArticlePermissionsSerializer, ArticleFavouritesListSerializer,
    ArticleCommentUpdateSerializer, ArticleTestQuestionListSerializer, TestQuestionCreateEditSerializer,
    TestQuestionDetailSerializer, TestQuestionListSerializer, ArticleMediaSerializer,
    LoadAccessListSerializer, ArticleLockingSerializer
)
from dictionaries.choices import CategoryUserType
from dictionaries.models import CategoryUser
from notifications.models import NotificationType, NotificationChapter, NotificationCategory, Notification
from sap_hr.excel import ExportEnterpriseStruct
from sap_hr.models import EnterpriseStructure
from utils.authentications import TokenAuthSupportQueryString, AdfsAuthSupportQueryString
from utils.excel import ImportExcelAbstract
from utils.permission_objects import ArticlePermissions, ArticleCommentPermissions
from utils.permissions import RolePermissions
from utils.utils import set_permissions_to_comment
from utils.views import MultiSerializerViewSet, BaseLikeFavouriteView
from utils.wkhtmltopdf_toc.views import PDFTemplateResponse
from utils import exceptions as utils_exc


class ArticleViewSet(MultiSerializerViewSet):
    queryset = Article.objects.all()
    filtersets = {
        'list': ArticleFilter,
        'retrieve': ArticleDetailFilter,
    }
    serializers = {
        'list': ArticleListSerializer,
        'retrieve': ArticleDetailSerializer,
        'create': ArticleCreateEditSerializer,
        'update': ArticleCreateEditSerializer,
        'partial_update': ArticleCreateEditSerializer,
    }
    permission_classes = [IsAuthenticated, ArticlePermission]
    objects_permission_class = ArticlePermissions
    custom_permissions = {
        'create': RolePermissions.CAN_ARTICLE_CREATE,
    }

    def list(self, request, *args, **kwargs):
        """
        Список статей
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание статьи
        """
        return super().create(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """
        Просмотр статьи
        """
        # Засчитать просмотр
        article = self.get_object()  # type: Article
        article.add_view(self.request.user)
        # Вычисляем next_id и prev_id
        queryset = self.filter_queryset(self.get_queryset())
        queryset = queryset.annotate_next_prev(
            is_local_environment=self.request.is_local_environment
        )
        queryset = list(queryset.filter(
            Q(id=article.id) | Q(next_id=article.id) | Q(prev_id=article.id))
        )
        next_prev_values = {q.id: q for q in queryset}
        article.next = next_prev_values.get(next_prev_values[article.id].next_id)
        article.prev = next_prev_values.get(next_prev_values[article.id].prev_id)
        serializer = self.get_serializer(article)
        response = Response(serializer.data)
        if self.objects_permission_class is not None:
            self.set_permission_result(response)
        return response

    def update(self, request, *args, **kwargs):
        """
        Полное редактирование статьи
        """
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        """
        Частичное редактирование статьи
        """
        return super().partial_update(request, *args, **kwargs)

    def recovery(self, request, *args, **kwargs):
        """
        Восстановление статьи из корзины
        """
        user = request.user
        article = self.get_object()
        article.check_recovery_permission(user)
        article.recovery()
        article.create_comment(comment='Статья восстановлена из корзины', user=user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def full_delete(self, request, *args, **kwargs):
        """
        Полное удаление статьи
        """
        user = request.user
        article = self.get_object()
        article.check_delete_permission(user)
        article.full_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def destroy(self, request, *args, **kwargs):
        """
        Удаление статьи
        """
        user = request.user
        article = self.get_object()
        article.check_delete_permission(user)
        article.destroy(user=user)
        article.create_history_status(create_user=self.request.user)
        article.create_comment(comment='Статья перенесена в корзину', user=user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_object(self):
        try:
            instance = super().get_object()
        except Exception:
            raise utils_exc.PageNotFoundOrHasNotPermission()
        instance.check_secret(self.request.is_local_environment)
        return instance


class ArticleTrashViewSet(MultiSerializerViewSet):
    queryset = Article.objects.filter(is_delete=True)
    filtersets = {
        'trash': ArticleTrashFilter,
    }
    serializers = {
        'trash': ArticleListSerializer,
    }

    def trash(self, request, *args, **kwargs):
        """
        Список статей в корзине
        """
        return super().list(request, *args, **kwargs)


class ArticleRestoreFromTrashViewSet(MultiSerializerViewSet):
    queryset = Article.objects.filter(is_delete=True)
    filtersets = {
        'restore_from_trash': ArticleRestoreFromTrashDetailFilter,
    }

    def restore_from_trash(self, request, *args, **kwargs):
        article = self.get_object()  # type: Article
        article.is_delete = False
        article.save()

        New.objects.filter(article_id=article.id).update(is_delete=False)
        return Response(status=status.HTTP_200_OK)


class ArticleFavouritesViewSet(MultiSerializerViewSet):
    queryset = Article.objects.filter(is_delete=False)
    filtersets = {
        'list': ArticleFavouritesListFilter,
    }
    serializers = {
        'list': ArticleFavouritesListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список избранных статей
        """
        return super().list(request, *args, **kwargs)


class ExportArticleView(MultiSerializerViewSet):
    filtersets = {
        'export_to_excel': ExportArticleListFilter,
    }

    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]

    queryset = Article.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        articles = self.filter_queryset(self.get_queryset())
        articles = articles.prefetch_related(
            'functions',
        )
        articles = articles.order_by('id')
        articles = articles.annotate_views_count()
        articles = articles.annotate_likes_count()
        articles = articles.annotate_comments_count()
        articles = articles.annotate(attachments_count=Count('attachments'))
        articles = articles.annotate(news_count=Count('news'))
        articles = articles.annotate(test_questions_count=Count('test_questions'))
        articles = articles.annotate(courses_count=Count('courses'))
        articles = articles.annotate(controller_fio=F('controller__fio'))
        articles = articles.annotate(author_fio=F('author__fio'))
        articles = articles.annotate(status_create_dt=Max('history_status__create_dt'))
        articles = articles.annotate_category_id()

        file_bytes = ExportArticle().export_to_excel(articles)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список статей от")} ' \
                                          f'{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        return response


class ArticleLikeViewSet(BaseLikeFavouriteView, MultiSerializerViewSet):
    object_name = 'article'
    model_like = ArticleLike
    queryset = Article.objects.all()


class ArticleCommentViewSet(MultiSerializerViewSet):
    queryset = ArticleComment.objects.all()
    filtersets = {
        'list': ArticleCommentFilter,
    }
    serializers = {
        'list': ArticleCommentSerializer,
        'create': ArticleCommentCreateSerializer,
        'update': ArticleCommentUpdateSerializer,
    }
    objects_permission_class = ArticleCommentPermissions

    def list(self, request, *args, **kwargs):
        """
        Список комментариев к статье
        """
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """
        Создание комментария к статье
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
        comment = super().get_object()  # type: ArticleComment
        is_admin_category = ArticleComment.objects.filter(
            article__categories__category_users__user_id=self.request.user,
            article__categories__category_users__type=CategoryUserType.ADMIN,
        ).exists()
        if (
                comment.user_id != self.request.user.id and
                not is_admin_category and
                not self.request.user.is_role_super_admin()
        ):
            raise PermissionError(
                'Редактировать и удалять может только автор комментария ИЛИ администратор категории ИЛИ пользователь '
                'с ролью супер админ'
            )
        return comment

    def set_permission_result_many(self, response):
        set_permissions_to_comment(response, self.objects_permission_class, self.request.user)


class ArticleApprovalsView(MultiSerializerViewSet):
    queryset = Approval.objects.all()
    filtersets = {
        'list': ArticleApprovalsFilter,
    }
    serializers = {
        'list': ApprovalSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Согласования статьи
        """
        return super().list(request, *args, **kwargs)


class ArticleAutoCompleteView(ListAPIView):
    """
    Список статей для автокомплита
    """
    queryset = Article.objects.all()
    filterset_class = ArticleAutoCompleteFilter
    serializer_class = ArticleAutoCompleteSerializer


class ArticleAttachmentsGetZipView(MultiSerializerViewSet):

    authentication_classes = [TokenAuthSupportQueryString, AdfsAuthSupportQueryString]

    def list(self, request, *args, **kwargs):
        """
        Архив вложений к статье
        """

        # создадим ZIP
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
            article = Article.objects.filter(pk=kwargs['pk']).prefetch_related('attachments').first()
            if not article:
                raise Http404

            for i in article.attachments.all():
                # получим текущий файл
                filename = i.get_filename()
                data = i.get_file_data()
                # добавим файл в архив
                zip_file.writestr(filename, data.getvalue())

        #  вернём ZIP
        response = HttpResponse(buffer.getvalue())
        response['Content-Type'] = 'application/x-zip-compressed'
        response['Content-Disposition'] = 'attachment; filename=attachments.zip'
        return response


class ArticleChangeStatusView(MultiSerializerViewSet):
    queryset = Article.objects.all()
    serializers = {
        'agreed': ArticleAgreedSerializer,
        'on_actualization': ArticleOnActualizationSerializer,
    }

    def on_approval(self, request, *args, **kwargs):
        """
        Отправить на согласование
        """
        article = self.get_object()
        self._check_author(article)
        self._check_status(
            article,
            [
                ArticleStatus.DRAFT,
                ArticleStatus.ON_REVISION,
                ArticleStatus.ON_ACTUALIZATION,
                ArticleStatus.REJECTED,
            ]
        )
        approvals = Approval.objects.filter(
            Q(article=article, need_approval=True),
            ~Q(status=ApprovalStatus.ON_APPROVAL)
        )
        approvals_ids = list(approvals.values_list('id', flat=True))
        approvals.update(
            status=ApprovalStatus.ON_APPROVAL,
            comment='',
            status_dt=tz_now()
        )
        approvals = Approval.objects.filter(id__in=approvals_ids)
        # Создаем запись в истории для всех согласующих
        approvals.create_article_history_status(create_user=request.user)
        # Рассылаем уведомления для всех согласующих
        approvals.make_notifications(
            type=NotificationType.NEW_TASKS,
            category=NotificationCategory.BASE,
            chapter=NotificationChapter.AWAIT_APPROVAL
        )
        approvals.make_email_notifications()

        article.status = ArticleStatus.ON_APPROVAL
        article.save()
        article.create_comment(user=request.user)
        article.create_history_status(create_user=request.user)

        return Response(dict(status=article.status))

    def agreed(self, request, *args, **kwargs):
        """
        Согласовать за
        """
        article = self.get_object()
        self._check_author(article)
        self._check_status(article, [ArticleStatus.ON_APPROVAL])
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        approval_id = serializer.validated_data['approval_id']
        approval = get_object_or_404(Approval, pk=approval_id, article=article)
        article = approval.make_article_agreed(request_user=self.request.user)
        return Response(dict(status=article.status))

    def published(self, request, *args, **kwargs):
        """
        Опубликовать
        """
        article = self.get_object()
        self._check_author(article)
        self._check_status(
            article,
            [
                ArticleStatus.DRAFT,
                ArticleStatus.ON_ACTUALIZATION
            ]
        )
        if not article.can_published():
            raise ValidationError(
                {
                    'status': ['Публикация статьи не доступна']
                },
                code='invalid'
            )
        article.status = ArticleStatus.PUBLISHED
        article.save()
        article.create_history_status(create_user=request.user)
        article.create_comment(request.user)
        return Response(dict(status=article.status))

    def on_actualization(self, request, *args, **kwargs):
        """
        Требуется актуализация
        """
        article = self.get_object()
        self._check_author(article)
        self._check_status(
            article,
            [ArticleStatus.PUBLISHED, ArticleStatus.AGREED]
        )
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.validated_data['comment']
        Approval.objects.filter(
            Q(article=article,
              need_approval=True),
            ~Q(status=ApprovalStatus.DRAFT)
        ).update(
            status=ApprovalStatus.DRAFT,
            status_dt=tz_now(),
            comment=''
        )
        article.status = ArticleStatus.ON_ACTUALIZATION
        article.date_check = tz_now()
        article.save()
        article.create_history_status(comment=comment, create_user=request.user)
        article.create_comment(request.user)
        article.create_comment(request.user, is_system=False, comment=comment)
        article.email_event_notification(ArticleStatus.ON_ACTUALIZATION, request_user=request.user)
        Notification.objects.notify_about_actualization(article=article)
        return Response(dict(status=article.status))

    def _check_author(self, article: 'Article'):
        user = self.request.user
        # Суперадмина, админа проверка не касается
        if user.is_role_admin_or_super_admin():
            return
        # Проверяем, что пользователь является админом
        is_category_admin = CategoryUser.is_admin_any_categories(
            list(article.categories.values_list('id', flat=True)),
            user
        )

        if not is_category_admin or article.author_id != user.pk:
            raise ValidationError(
                {'author': [
                    'Действие доступно только администратору портала,'
                    ' суперадмину, администратору категории или автору статьи'
                ]
                },
                code='invalid'
            )

    def _check_status(self, article: 'Article', accept_statuses: list):
        if article.status not in accept_statuses:
            raise ValidationError(
                {'status': [f'Статус статьи = {article.get_status_display()}']},
                code='invalid'
            )

    def on_draft(self, request, *args, **kwargs):
        article = self.get_object()
        self._check_author(article)
        self._check_status(
            article,
            [
                ArticleStatus.PUBLISHED,
                ArticleStatus.AGREED,
                ArticleStatus.ON_REVISION,
                ArticleStatus.ON_APPROVAL,
            ]
        )
        approvals = Approval.objects.filter(
            Q(article=article, need_approval=True),
            ~Q(status=ApprovalStatus.DRAFT)
        )
        approvals_ids = list(approvals.values_list('id', flat=True))
        approvals.update(
            status=ApprovalStatus.DRAFT,
            status_dt=tz_now(),
            comment=''
        )
        approvals = Approval.objects.filter(id__in=approvals_ids)
        # Создаем запись в истории для всех согласующих
        approvals.create_article_history_status(create_user=request.user)
        article.status = ArticleStatus.DRAFT
        article.save()
        article.create_history_status(create_user=request.user)
        article.create_comment(request.user)
        article.email_event_notification(ArticleStatus.DRAFT, request_user=request.user)
        # Бек инициирует отправку email согласующим с текстом ниже.
        approvals.email_event_notification('to_draft', request_user=request.user)
        return Response(dict(status=article.status))


class ImportAccessList(ImportExcelAbstract):
    def _import_doc(self, data: dict) -> list:
        sap_codes = [str(cell.value).upper() for cell in self.ws['A']]
        return sap_codes


class ArticleLoadAccessListView(MultiSerializerViewSet):

    serializers = {
        'load_access_list': LoadAccessListSerializer
        }

    def load_access_list(self, request, *args, **kwargs):
        """
        Загрузка списка доступов структуры предприятия
        """
        xls_file = request.FILES.get('file')

        if not xls_file:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            sap_codes = serializer.data['codes']
        else:
            xls = ImportAccessList()
            sap_codes, res = xls.parse_document(xls_file)
        sap_codes = set(sap_codes)  # оставляем только уникальные
        enterprise_structures = dict(
            EnterpriseStructure.objects.filter(
                sap_code__in=sap_codes
            ).values_list('id', 'sap_code')
        )
        data = enterprise_structures.keys()
        number_not_found = len(sap_codes) - len(data)
        sap_codes_not_found = sap_codes ^ set(enterprise_structures.values())

        context = {
            'number_found': len(data),
            'number_not_found': number_not_found,
            'data': data,
            'sap_codes_not_found': sap_codes_not_found
        }
        return Response(context)


class ArticlePermissionsView(MultiSerializerViewSet):
    queryset = Article.objects.all()
    serializers = {
        'permissions': ArticlePermissionsSerializer,
    }

    def permissions(self, request, *args, **kwargs):
        """
        Проверка прав статьи
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ids = serializer.validated_data['ids']
        data = ArticlePermissions(user=request.user).get_permissions(ids=ids)
        return self.get_response(data=data)


class ArticleTestQuestionsViewSet(MultiSerializerViewSet):
    queryset = TestQuestion.objects.all()

    filtersets = {
        'list': ArticleTestQuestionFilter,
        'retrieve': ArticleTestQuestionFilter,
    }

    serializers = {
        'list': ArticleTestQuestionListSerializer,
        'edit': TestQuestionCreateEditSerializer,
        'retrieve': TestQuestionDetailSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список тестовых вопросов
        """
        return super().list(request, *args, **kwargs)

    def edit(self, request, *args, **kwargs):
        """
        Редактирование тестовых вопросов и ответов
        """
        valid_data = self.get_valid_data(many=True)
        article = Article.objects.filter(id=self.kwargs['article_id']).first()  # type: Article
        article._save_questions(valid_data, self.request.user)
        return Response('ok')

    def retrieve(self, request, *args, **kwargs):
        """
        Чтение тестового вопроса
        """
        return super().retrieve(request, *args, **kwargs)


class TestQuestionsViewSet(MultiSerializerViewSet):
    queryset = TestQuestion.objects.all()

    filtersets = {
        'list': TestQuestionFilter
    }

    serializers = {
        'list': TestQuestionListSerializer,
    }

    def list(self, request, *args, **kwargs):
        """
        Список тестовых вопросов
        """
        return super().list(request, *args, **kwargs)


class ArticleCopyViewSet(MultiSerializerViewSet):
    queryset = Article.objects.all()

    def copy(self, request, *args, **kwargs):
        """
        Создание копии Статьи
        """
        copy = self.create_copy()
        return Response({
            'id': copy.pk,
        })

    @transaction.atomic()
    def create_copy(self):
        copy = self.get_object()  # type: Article
        copy.pk = None
        copy.author = self.request.user
        copy.create_dt = None
        copy.save()
        return copy


class ArticleMediaViewSet(ListAPIView):
    queryset = ArticleAttachment.objects.media()
    filterset_class = ArticleMediaFilter
    serializer_class = ArticleMediaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.filter_permission(self.request.user).order_by(
            '-article__change_dt',
            '-id'
        )
        return qs


class ArticleAttachmentsViewSet(ListAPIView):
    queryset = ArticleAttachment.objects.all()
    filterset_class = ArticleMediaFilter
    serializer_class = ArticleMediaSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        qs = qs.filter_permission(self.request.user).order_by(
            '-article__change_dt',
            '-id'
        )
        return qs


class ArticleEncyclopediaPreviewView(GenericAPIView, generic.DetailView):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    context_object_name = 'articles'
    template_name = 'encyclopedia_content.html'
    queryset = ArticleCategory.objects.all()
    cmd_options = {
        'xsl-style-sheet': 'articles/templates/toc.xsl',
        'has_toc': True,
        'page-size': 'A4',
        'margin-right': '0',
        'margin-top': '10',
        'margin-bottom': '10',
        'margin-left': '0',
        'footer-center': '[page]',
        'page-offset': 0,
        'enable-toc-back-links': True
    }

    def get_object(self):
        return None


class DirectorEncyclopediaPreviewView(ArticleEncyclopediaPreviewView):
    """"Энциклопедия директора"""
    queryset = ArticleCategory.objects.director_encyclopedias()


class SalesmanEncyclopediaPreviewView(ArticleEncyclopediaPreviewView):
    """"Энциклопедия продавца-кассира"""
    queryset = ArticleCategory.objects.salesman_encyclopedias()


class DirectorEncyclopediaView(DirectorEncyclopediaPreviewView):
    """"Энциклопедия продавца-кассира"""

    def get(self, request, *args, **kwargs):
        article_categories = self.get_queryset().with_chapters()
        context = {
            'article_categories': article_categories,
        }
        response = PDFTemplateResponse(
            request=request,
            template=self.template_name,
            cover_template='director_encyclopedia_cover.html',
            filename='Director encyclopedia.pdf',
            context=context,
            show_content_in_browser=True,
            cmd_options=self.cmd_options
        )
        return response


class SalesmanEncyclopediaView(SalesmanEncyclopediaPreviewView):
    """"Энциклопедия продавца-кассира"""

    def get(self, request, *args, **kwargs):
        article_categories = self.get_queryset().with_chapters()
        context = {'article_categories': article_categories}

        response = PDFTemplateResponse(
            request=request,
            template=self.template_name,
            cover_template='salesman_encyclopedia_cover.html',
            filename='salesman encyclopedia.pdf',
            context=context,
            show_content_in_browser=True,
            cmd_options=self.cmd_options
        )
        return response


class ArticleLockingView(MultiSerializerViewSet):
    queryset = ArticleLocking.objects.all()
    serializers = {
        'retrieve': ArticleLockingSerializer,
        'create': ArticleLockingSerializer,

    }

    def get_object(self, *args, **kwargs):
        article = get_object_or_404(Article.objects.active(), id=self.kwargs.get('pk'))
        locked = self.get_queryset().filter(
            article=article,
            user=self.request.user
        ).first()
        return locked

    def perform_destroy(self, instance):
        if instance:
            instance.delete()


class ArticleEnterpriseStructToExcelViewSet(MultiSerializerViewSet):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    queryset = Article.objects.all()

    def export_to_excel(self, request, *args, **kwargs):
        article: Article = self.get_object()
        enterprise_structures = article.enterprise_structures.all()
        file_bytes = ExportEnterpriseStruct().export_to_excel(enterprise_structures)
        response = HttpResponse(file_bytes)
        response['Content-Type'] = 'application/vnd.ms-excel'
        response['Content-Disposition'] = f'attachment; filename=' \
                                          f'{escape_uri_path("Список оргструктур статьи")} ' \
                                          f'{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.xlsx'
        return response


class ArticlePreviewView(GenericAPIView, generic.DetailView):
    authentication_classes = [
        TokenAuthSupportQueryString,
        AdfsAuthSupportQueryString,
        SessionAuthentication
    ]
    context_object_name = 'article'
    template_name = 'distributions/article_pdf.html'
    queryset = Article.objects.all()


class ArticlePDFView(ArticlePreviewView):

    def get(self, request, *args, **kwargs):
        article = self.get_object()
        context = {'article': article}

        response = PDFTemplateResponse(
            request=request,
            template=self.template_name,
            filename='Preview.pdf',
            context=context,
            show_content_in_browser=True,
            cmd_options={'margin-top': 10, }
        )
        return response
