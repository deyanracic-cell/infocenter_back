from django.urls import path

from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.NotificationViewSet.as_view({'get': 'list'}), name='list'),
    path('set_read/', views.NotificationSetReadViewSet.as_view({'post': 'set_read'}), name='set_read'),
    path('set_read/all/', views.NotificationSetReadViewSet.as_view({'post': 'set_read_all'}), name='set_read_all'),
]
