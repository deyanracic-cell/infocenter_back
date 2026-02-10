from django.urls import path
from . import views

app_name = 'sap_hr'

urlpatterns = [
    path('enterprise_structure/', views.EnterpriseStructureViewSet.as_view({'get': 'list'}), name='enterprise_structure'),
    path('post_group/', views.PostGroupViewSet.as_view({'get': 'list'}), name='post_group'),
]
