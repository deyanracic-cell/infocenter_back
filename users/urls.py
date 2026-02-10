from django.urls import path

from . import views

app_name = 'users'

urlpatterns = [
    path('', views.UserViewSet.as_view({'get': 'list'}), name='list'),
    path('export_to_excel/', views.ExportUsersView.as_view({'get': 'export_to_excel'}), name='export_to_excel'),
    path('<int:pk>/', views.UserViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update'}), name='manage'),
    path('profile/', views.ProfileViewSet.as_view({'get': 'get', 'put': 'update', 'patch': 'partial_update'}), name='profile'),
    path('autocomplete/', views.UserAutoCompleteView.as_view(), name='autocomplete'),
    path('set_functions/', views.UserViewSet.as_view({'post': 'set_functions'}), name='set_functions'),
    path('set_sub_users/', views.UserViewSet.as_view({'post': 'set_sub_users'}), name='set_sub_users'),
    path('set_login/', views.SetLoginViewSet.as_view({'post': 'set_login'}), name='set_login'),
    path('set_welcome_settings/', views.ProfileViewSet.as_view({'post': 'set_welcome_settings'}), name='set_welcome_settings'),
    path('check_emails/', views.CheckEmailsViewSet.as_view({'post': 'check_emails'}), name='check_emails'),
    path('create_users_by_leaders/', views.CreateX5UsersViewSet.as_view({'post': 'create_users_by_leaders'}), name='create_users_by_leaders'),

    path('set_enterprise_struct/', views.UserEnterpriseStructureSet.as_view({'post': 'set_enterprise_struct', 'delete': 'destroy'}), name='set_enterprise_struct'),
    path('my_info_articles/', views.UsersInfoArticles.as_view(), name='my_info_articles'),
    path('my_info_articles/counts/', views.UsersInfoArticlesCounts.as_view(), name='my_info_articles_counts'),
]
