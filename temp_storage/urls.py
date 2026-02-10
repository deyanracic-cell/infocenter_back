from django.urls import path

from . import views

app_name = 'temp_storage'

urlpatterns = [
    path('aws/', views.S3UrlViewSet.as_view({'post': 'post'}), name='aws'),
    path('drafts/', views.DraftListCreateView.as_view(), name='drafts'),
    path('drafts/<int:pk>/', views.DraftRUDView.as_view(), name='drafts-rud'),
]
