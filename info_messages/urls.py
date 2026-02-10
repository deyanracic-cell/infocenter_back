from django.urls import path

from . import views

app_name = 'info_messages'
urlpatterns = [
    # Инфо письма
    path('', views.InfoMessageViewSet.as_view({'get': 'list', 'post': 'create', 'delete': 'many_delete'}), name='list'),
    path('export_to_excel/', views.ExportInfoMessageView.as_view({'get': 'export_to_excel'}), name='export_to_excel'),
    path('favourites/', views.InfoMessageFavouritesViewSet.as_view({'get': 'list'}), name='favourites_list'),

    path('tasks/', views.InfoMessageTasksListViewSet.as_view({'get': 'list', 'post': 'create'}), name='tasks_list'),
    path('tasks/<int:pk>/', views.InfoMessageTasksListViewSet.as_view(
        {'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='tasks_manage'),
    path('tasks/<int:pk>/reject/', views.InfoMessageTasksListViewSet.as_view(
        {'post': 'reject'}), name='task_reject'),
    path('tasks/<int:pk>/export_to_excel/', views.ExportInfoMessageSubTasksView.as_view(
        {'get': 'export_to_excel'}), name='task_export_to_excel'),
    path('tasks/<int:pk>/load_sub_tasks/', views.ExportInfoMessageSubTasksView.as_view(
        {'post': 'load_sub_tasks'}), name='load_sub_tasks'),
    path('tasks/<int:pk>/sub_tasks_to_email/', views.ExportInfoMessageSubTasksView.as_view(
        {'post': 'sub_tasks_to_email'}), name='sub_tasks_to_email'),
    path('date_list/', views.InfoMessageDateListViewSet.as_view({'get': 'list', }), name='date_list'),
    path('trash/', views.InfoMessageTrashViewSet.as_view({'get': 'trash'}), name='trash'),
    path('titles/', views.InfoMessageTitleListViewSet.as_view({'get': 'list', }), name='titles'),
    path('publish_immediately/', views.PublishImmediatelyViewSet.as_view({'get': 'list', }), name='publish_immediately'),
    path('autocomplete/', views.InfoMessageAutoCompleteView.as_view(), name='autocomplete'),
    path('<int:pk>/', views.InfoMessageViewSet.as_view(
        {'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}
    ), name='manage'),
    path('<int:pk>/chain/', views.InfoMessageChainViewSet.as_view({'get': 'list'}), name='chain'),
    path('<int:pk>/copy/', views.InfoMessageCopyViewSet.as_view({'post': 'copy'}), name='copy'),
    path('<int:pk>/pos_stock/', views.InfoMessagePosStockViewSet.as_view({'patch': 'partial_update'}), name='pos_stock'),

    path('<int:pk>/like/', views.InfoMessageLikeViewSet.as_view({'post': 'like'}), name='like'),
    path('<int:pk>/dislike/', views.InfoMessageLikeViewSet.as_view({'post': 'dislike'}), name='dislike'),
    path('<int:pk>/remove_like/', views.InfoMessageLikeViewSet.as_view({'post': 'remove_like'})),
    path('<int:pk>/remove_dislike/', views.InfoMessageLikeViewSet.as_view({'post': 'remove_dislike'}), name='remove_dislike'),
    path('<int:pk>/favourite/', views.InfoMessageLikeViewSet.as_view({'post': 'favourite'})),
    path('<int:pk>/remove_favourite/', views.InfoMessageLikeViewSet.as_view({'post': 'remove_favourite'})),
    path('<int:pk>/approvals/', views.InfoMessageApprovalsView.as_view({'get': 'list'}), name='approvals'),
    path('<int:pk>/comments/', views.InfoMessageCommentViewSet.as_view({'get': 'list', 'post': 'create'}), name='comments'),
    path('<int:info_message_id>/comments/<int:pk>/', views.InfoMessageCommentViewSet.as_view({'put': 'update', 'delete': 'destroy'}), name='comments_manage'),
    path('<int:pk>/restore_from_trash/', views.InfoMessageRestoreFromTrashViewSet.as_view({'put': 'restore_from_trash'}), name='restore_from_trash'),

    # Изменения статусов:
    # 1. отправить инфо письмо на согласование
    path('<int:pk>/on_approval/', views.InfoMessageChangeStatusView.as_view({'post': 'on_approval'}), name='on_approval'),
    # 2. согласовать за
    path('<int:pk>/agreed_for/', views.InfoMessageChangeStatusView.as_view({'get': 'agreed_for'}), name='agreed_for'),
    path('<int:pk>/agreed/', views.InfoMessageChangeStatusView.as_view({'post': 'agreed'}), name='agreed'),
    # 3. опубликовать
    path('<int:pk>/published/', views.InfoMessageChangeStatusView.as_view({'post': 'published'}), name='published'),
    # 4. Дополнить/исправить
    path('<int:pk>/on_revision/', views.InfoMessageChangeStatusView.as_view({'post': 'on_revision'}), name='on_revision'),
    path('<int:pk>/on_draft/', views.InfoMessageChangeStatusView.as_view({'post': 'on_draft'}), name='on_draft'),
    path('<int:pk>/recipients/', views.InfoMessageRecipientsView.as_view(), name='recipients'),
    path('<int:pk>/recipients/export_to_excel/', views.RecipientsExportViewSet.as_view({'get': 'export_to_excel'}), name='recipients_export_to_excel'),
    path('<int:pk>/attachments_get_zip/', views.InfoMessageAttachmentsGetZipView.as_view({'get': 'list'}), name='attachments_get_zip'),
    path('<int:pk>/preview/', views.InfoMessagePreviewView.as_view(), name='preview'),
    path('<int:pk>/email_preview/', views.InfoMessageEmailPreviewView.as_view(), name='preview'),
    path('<int:pk>/pdf/', views.InfoMessagePDFView.as_view(), name='preview_pdf'),
    path('<int:pk>/locked/', views.InfoMessageLockingView.as_view({'get': 'retrieve', 'delete': 'destroy', 'post': 'create'}), name='locking'),
    path('<int:pk>/enterprise_struct_to_excel/', views.InfoMessageEnterpriseStructToExcelViewSet.as_view({'get': 'export_to_excel'}), name='enterprise_struct_to_excel'),
    path('permissions/', views.InfoMessagePermissionsViewSet.as_view({'post': 'permissions'}), name='permissions'),
    path('request_infomessages/', views.RequestInfoMessageViewSet.as_view({'post': 'create', 'get': 'list'}), name='request_info_messages'),
    path('request_infomessages/<int:pk>/', views.RequestInfoMessageViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'put': 'update', 'delete': 'destroy'}), name='request_info_messages_edit'),
    path('request_infomessages/status/', views.RequestInfoMessageStatusView.as_view(), name='request_status_list'),

]
