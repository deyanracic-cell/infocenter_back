from bug_reports.filters import PageBugReportListFilter
from bug_reports.models import PageBugReport
from bug_reports.serializers import PageBugReportCreateSerializer
from bug_reports.serializers import PageBugReportSerializer
from utils.views import MultiSerializerViewSet


class PageBugReportViewSet(MultiSerializerViewSet):
    queryset = PageBugReport.objects.all()
    filtersets = {
        'list': PageBugReportListFilter,
    }
    serializers = {
        'create': PageBugReportCreateSerializer,
        'list': PageBugReportSerializer,
        'retrieve': PageBugReportSerializer,
        'partial_update': PageBugReportSerializer,
    }

    def create(self, request, *args, **kwargs):
        """
        Создание отчета об ошибке на странице
        """
        return super().create(request, *args, **kwargs)
