import openpyxl
from openpyxl.writer.excel import save_virtual_workbook

from sap_hr.models import EnterpriseStructure, Store
from sap_hr.choices import NodeTypeEnterprise


class ExportEnterpriseStruct:

    def export_to_excel(self, data):
        """
        Выгрузить список оргструктуры
        """

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Оргструктуры')
        headers, fields_call = zip(
            ('ID', lambda item: item.id),
            ('Название', lambda item: item.name),
            ('Тип', lambda item: item.get_type_display()),
            ('SAP-код', lambda item: item.sap_code),
        )

        worksheet.append(headers)
        row: EnterpriseStructure
        for row in data:
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes


class ExportFullEnterpriseStruct:

    def get_store(self, item: EnterpriseStructure) -> Store:
        store = Store.objects.filter(store_code=item.sap_code)
        return store.first()

    def export_to_excel(self, data):
        """
        Выгрузить список оргструктуры
        Территория, Макро, Дивизион, Кластер, Код завода, Наименование магазина, email магазина, адрес магазина,
        """

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Оргструктуры')
        headers, fields_call = zip(
            ('ID', lambda item: item.id),
            ('Торговая сеть', lambda item: item.parents_dict.get(NodeTypeEnterprise.RETAIL_CHAIN)),
            ('Регион', lambda item: item.parents_dict.get(NodeTypeEnterprise.REGION)),
            ('Магазин', lambda item: item.parents_dict.get(NodeTypeEnterprise.MARKET)),
            ('SAP-код', lambda item: item.sap_code),
            ('Наименование магазина', lambda item: item.store.store_name if item.store else None),
            ('Адреса магазина', lambda item: '; '.join(item.store.store_email) if item.store else None),
        )

        worksheet.append(headers)
        row: EnterpriseStructure
        for row in data:
            setattr(row, 'parents_dict', dict(row.parents(include_current=True).values_list('type', 'name')))
            setattr(row, 'store', self.get_store(row))
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes
