from django.urls import path
from . import views

app_name = 'excel_csv'

urlpatterns = [
    path('nodes', views.ExcelCSVImportView.as_view({'post': 'nodes'}), name='nodes'),
    path('werks', views.ExcelCSVImportView.as_view({'post': 'werks'}), name='werks'),
    path('hr', views.ExcelCSVImportView.as_view({'post': 'hr'}), name='hr'),
    path('spv', views.ExcelCSVImportView.as_view({'post': 'spv'}), name='spv'),
    path('employee', views.ExcelCSVImportView.as_view({'post': 'employee'}), name='employee'),
    path('staff', views.ExcelCSVImportView.as_view({'post': 'staff'}), name='staff'),
    path('sale_channels', views.ExcelCSVImportView.as_view({'post': 'sale_channels'}), name='sale_channels'),
]
