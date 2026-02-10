from django.urls import path

from . import views

app_name = 'periodicals'

urlpatterns = [
    path('', views.InfoMessagePeriodicalsViewSet.as_view({'get': 'list', 'post': 'create'}), name='schedule'),
    path('<int:pk>/', views.InfoMessagePeriodicalsViewSet.as_view({'get': 'retrieve', 'put': 'update', 'delete': 'destroy'}), name='schedule_manage'),
]
