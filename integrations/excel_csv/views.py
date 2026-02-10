from rest_framework.response import Response

from . import excel_imports
from integrations.serializers import ImportFileSerializer
from utils.views import MultiSerializerViewSet


class ExcelCSVImportView(MultiSerializerViewSet):
    serializers = {
        'default': ImportFileSerializer,
    }
    import_classes = {
        'werks': excel_imports.StorePandasImport,
        'nodes': excel_imports.NodePandasImport,
        'sale_channels': excel_imports.SaleChannelsPandasImport,
    }

    def nodes(self, request, *args, **kwargs):
        """
        Импорт Дерева организационных объектов (служебный)
        """
        return self._post(request)

    def werks(self, request, *args, **kwargs):
        """
        Импорт Магазинов (служебный)
        """
        return self._post(request)

    def hr(self, request, *args, **kwargs):
        """
        Импорт оргструктуры (служебный)
        """
        return self._post(request)

    def spv(self, request, *args, **kwargs):
        """
        Импорт Супервайзеров (служебный)
        """
        return self._post(request)

    def employee(self, request, *args, **kwargs):
        """
        Импорт Сотрудников (служебный)
        """
        return self._post(request)

    def staff(self, request, *args, **kwargs):
        """
        Импорт Должностей (служебный)
        """
        return self._post(request)

    def sale_channels(self, request, *args, **kwargs):
        """
        Импорт Каналов сбыта (служебный)
        """
        return self._post(request)

    def _post(self, request):
        serializer = self.get_serializer(data=request.FILES)  # type: ImportFileSerializer
        serializer.is_valid(raise_exception=True)
        import_obj = self.import_classes[self.action](file=serializer.validated_data['file'])
        import_obj.save()
        return Response(import_obj.get_result())
