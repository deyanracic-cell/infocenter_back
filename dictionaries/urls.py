from django.urls import path

from . import views

app_name = 'dictionaries'

urlpatterns = [
    path('categories/', views.CategoryViewSet.as_view({'get': 'list', 'post': 'create'}), name='categories-list'),
    path('categories/<int:pk>/', views.CategoryViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='categories-manage'),
    path('categories/flat/', views.CategoryTreeViewSet.as_view({'get': 'flat', }), name='categories-flat'),
    path('categories/article_tree/', views.CategoryTreeViewSet.as_view({'get': 'article_tree', }), name='categories-article_tree'),
    path('categories/change_sort/', views.CategoryChangeSortViewSet.as_view({'post': 'change_sort', }), name='categories-change_sort'),
    path('categories/permissions/', views.CategoryPermissionsViewSet.as_view({'post': 'permissions', }), name='categories-permissions'),
    path('categories/fix_tree/', views.CategoryFixTreeViewSet.as_view({'post': 'fix_tree', }), name='categories-fix_tree'),


    path('functions/', views.FunctionViewSet.as_view({'get': 'list', 'post': 'create'}), name='functions-list'),
    path('functions/<int:pk>/', views.FunctionViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='functions-manage'),
    path('functions/autocomplete/', views.FunctionAutoCompleteView.as_view(), name='functions-autocomplete'),

    path('distribution_channel_code/', views.DistributionChannelCodesView.as_view({'get': 'list'}), name='distribution_channel_code'),

    path('asuz_roles/', views.AsuzRoleViewSet.as_view({'get': 'list'}), name='asuz_roles'),
    path('asuz_status/', views.AsuzStatusViewSet.as_view({'get': 'list'}), name='asuz_status'),
    path('asuz_deviation_types/', views.AsuzDeviationTypesViewSet.as_view({'get': 'list'}), name='asuz_deviation_types'),
    path('geography/', views.GeographyViewSet.as_view({'get': 'list'}), name='geography')
]
