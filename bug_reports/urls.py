from django.urls import path

from . import views

app_name = 'bug_reports'

urlpatterns = [
    path('', views.PageBugReportViewSet.as_view({'get': 'list', 'post': 'create'}), name='list_create'),
    path('<int:pk>/', views.PageBugReportViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update'}), name='retrieve_update'),
]
