"""ideal_store URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from rest_framework.documentation import include_docs_urls

from users.views import LoginTokenView


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api-auth/', include('rest_framework.urls')),
    path('api-token-auth/', LoginTokenView.as_view({'post': 'login'}), name='api-token-auth'),
    path('docs/', include_docs_urls(title='API Документация', authentication_classes=[], permission_classes=[])),
    path('dictionaries/', include('dictionaries.urls')),
    path('articles/', include('articles.urls')),
    path('users/', include('users.urls')),
    path('info_messages/', include('info_messages.urls')),
    path('bug_reports/', include('bug_reports.urls')),
    path('temp_storage/', include('temp_storage.urls')),
    path('storage/', include('storage.urls')),
    path('integrations/', include('integrations.urls')),
    path('approvals/', include('approvals.urls')),
    path('sap_hr/', include('sap_hr.urls')),
    path('notifications/', include('notifications.urls')),
    path('periodicals/', include('periodicals.urls')),
]
