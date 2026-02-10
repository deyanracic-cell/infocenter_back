from django.urls import path, include

from . import views

app_name = 'articles'
urlpatterns = [
    # Статьи
    path('', views.ArticleViewSet.as_view({'get': 'list', 'post': 'create'}), name='list'),
    path('export_to_excel/', views.ExportArticleView.as_view({'get': 'export_to_excel'}), name='export_to_excel'),
    path('favourites/', views.ArticleFavouritesViewSet.as_view({'get': 'list'}), name='favourites_list'),
    path('trash/', views.ArticleTrashViewSet.as_view({'get': 'trash'}), name='trash'),

    path('<int:pk>/', views.ArticleViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='manage'),
    path('<int:pk>/recovery/', views.ArticleViewSet.as_view({'put': 'recovery'}), name='recovery'),
    path('<int:pk>/delete/', views.ArticleViewSet.as_view({'delete': 'full_delete'}), name='full_delete'),
    path('<int:pk>/like/', views.ArticleLikeViewSet.as_view({'post': 'like'}), name='like'),
    path('<int:pk>/dislike/', views.ArticleLikeViewSet.as_view({'post': 'dislike'}), name='dislike'),
    path('<int:pk>/remove_like/', views.ArticleLikeViewSet.as_view({'post': 'remove_like'}), name='remove_like'),
    path('<int:pk>/remove_dislike/', views.ArticleLikeViewSet.as_view({'post': 'remove_dislike'}), name='remove_dislike'),
    path('<int:pk>/favourite/', views.ArticleLikeViewSet.as_view({'post': 'favourite'}), name='favourite'),
    path('<int:pk>/remove_favourite/', views.ArticleLikeViewSet.as_view({'post': 'remove_favourite'}), name='remove_favourite'),
    path('<int:pk>/comments/', views.ArticleCommentViewSet.as_view({'get': 'list', 'post': 'create'}), name='comments'),
    path('<int:pk>/approvals/', views.ArticleApprovalsView.as_view({'get': 'list'}), name='approvals'),
    path('<int:article_id>/comments/<int:pk>/', views.ArticleCommentViewSet.as_view({'put': 'update', 'delete': 'destroy'}), name='comments_manage'),
    path('<int:pk>/restore_from_trash/', views.ArticleRestoreFromTrashViewSet.as_view({'put': 'restore_from_trash'}), name='restore_from_trash'),
    path('<int:pk>/copy/', views.ArticleCopyViewSet.as_view({'post': 'copy'}), name='copy'),
    path('<int:pk>/enterprise_struct_to_excel/', views.ArticleEnterpriseStructToExcelViewSet.as_view({'get': 'export_to_excel'}), name='enterprise_struct_to_excel'),

    # Изменения статусов
    path('<int:pk>/on_approval/', views.ArticleChangeStatusView.as_view({'post': 'on_approval'}), name='on_approval'),
    path('<int:pk>/agreed/', views.ArticleChangeStatusView.as_view({'post': 'agreed'}), name='agreed'),
    path('<int:pk>/published/', views.ArticleChangeStatusView.as_view({'post': 'published'}), name='published'),
    path('<int:pk>/on_actualization/', views.ArticleChangeStatusView.as_view({'post': 'on_actualization'}), name='on_actualization'),
    path('<int:pk>/on_draft/', views.ArticleChangeStatusView.as_view({'post': 'on_draft'}), name='on_draft'),
    path('<int:pk>/locked/', views.ArticleLockingView.as_view({'get': 'retrieve', 'delete': 'destroy', 'post': 'create'}), name='locking'),
    path('<int:pk>/preview/', views.ArticlePreviewView.as_view(), name='preview'),
    path('<int:pk>/pdf/', views.ArticlePDFView.as_view(), name='preview_pdf'),
    path('director_encyclopedia_preview/', views.DirectorEncyclopediaPreviewView.as_view(), name='director_encyclopedia_preview'),
    path('salesman_encyclopedia_preview/', views.SalesmanEncyclopediaPreviewView.as_view(), name='salesman_encyclopedia_preview'),
    path('director_encyclopedia/', views.DirectorEncyclopediaView.as_view(), name='director_encyclopedia'),
    path('salesman_encyclopedia/', views.SalesmanEncyclopediaView.as_view(), name='salesman_encyclopedia'),
    # path('comments/<int:pk>/', views.ArticleCommentListView.as_view({'delete': 'destroy'})),
    path('autocomplete/', views.ArticleAutoCompleteView.as_view(), name='autocomplete'),

    path('<int:pk>/attachments_get_zip/', views.ArticleAttachmentsGetZipView.as_view({'get': 'list'}), name='attachments_get_zip'),

    path('load_access_list_xlsx/', views.ArticleLoadAccessListView.as_view({'post': 'load_access_list'}), name='load_access_list_xlsx'),
    path('permissions/', views.ArticlePermissionsView.as_view({'post': 'permissions'}), name='permissions'),
    path('test_questions/', views.TestQuestionsViewSet.as_view({'get': 'list'}), name='test_questions_list'),
    path('media/', views.ArticleMediaViewSet.as_view(), name='article_media'),
    path('attachments/', views.ArticleAttachmentsViewSet.as_view(), name='article_attachments'),
    path('<int:article_id>/test_questions/', views.ArticleTestQuestionsViewSet.as_view({'get': 'list', 'post': 'edit'}), name='article_test_questions_list'),

    path('<int:article_id>/test_questions/<int:pk>/', views.ArticleTestQuestionsViewSet.as_view({'get': 'retrieve'}), name='article_test_questions_manage'),


    # Новости
    path('news/', include('articles.news.urls')),
]
