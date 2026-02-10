from django.urls import path

from . import views

app_name = 'storage'

urlpatterns = [
    path('file/', views.FileStorageView.as_view(), name='file_create'),
]
