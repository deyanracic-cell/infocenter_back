from django.urls import path
from . import views

app_name = 'approvals'

urlpatterns = [
    path('', views.ApprovalViewSet.as_view({'get': 'list'}), name='list'),
    path('for_approval/', views.ForApprovalViewSet.as_view({'get': 'list'}), name='for_approval'),
    path('for_approval/counts/', views.ForApprovalViewSet.as_view({'get': 'counts'}), name='for_approval_counts'),
    path('<int:pk>/agreed', views.ApprovalChangeStatusViewSet.as_view({'post': 'agreed'}), name='agreed'),
    path('<int:pk>/on_revision',
         views.ApprovalChangeStatusViewSet.as_view({'post': 'on_revision'}), name='on_revision'),
]
