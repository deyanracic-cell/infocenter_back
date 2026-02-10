from django.urls import path, include
from . import views

app_name = 'integrations'

urlpatterns = [
    path('excel_csv/', include('integrations.excel_csv.urls')),
    path('mdm/nodes', views.MDMView.as_view({'post': 'load_nodes'}), name='mdm-nodes'),
    path('mdm/werks', views.MDMView.as_view({'post': 'load_werks'}), name='mdm-werks'),
    path('mdm/channels', views.MDMView.as_view({'post': 'load_channels'}), name='mdm-channels'),
    path('sap_hr/office_leaders', views.SapHRLeaderView.as_view({'post': 'leaders'}), name='office_leaders'),
    path('sap_hr/region_leaders', views.SapHRLeaderView.as_view({'post': 'leaders'}), name='region_leaders'),
    path('sap_hr/werk_leaders', views.SapHRLeaderView.as_view({'post': 'leaders'}), name='werk_leaders'),
    path('sap_hr/control_leaders', views.SapHRLeaderView.as_view({'post': 'control_leaders'}), name='control_leaders'),
    path('sap_hr/run_leaders', views.SapHRLeaderView.as_view({'post': 'run_leaders'}), name='run_leaders'),
    path('ms/get_pers_data', views.GetPersDataView.as_view({'post': 'get_pers_data'}), name='ms-get_pers_data'),
    path('fix', views.FixView.as_view({'post': 'fix'}), name='fix'),
    path('articles/', views.ArticleListIntegrationViewSet.as_view({'get': 'list'}), name='articles'),
    path('healthcheck/', views.HealthCheckViewSet.as_view(), name='healthcheck'),
]
