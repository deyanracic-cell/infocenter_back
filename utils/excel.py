import os

from zipfile import BadZipfile

import openpyxl
from django.http import HttpResponse
from openpyxl import load_workbook
from openpyxl.writer.excel import save_virtual_workbook


def foo():
    """
    Простой пример формирования excel и отправка ответа
    """
    workbook = openpyxl.Workbook(write_only=True)
    worksheet = workbook.create_sheet()
    headers = ['column1', 'column2']
    rows = [
        [1, 2],
        [11, 22],
    ]
    worksheet.append(headers)
    for row in rows:
        worksheet.append(row)
    wb_bytes = save_virtual_workbook(workbook)
    response = HttpResponse(wb_bytes)
    response['Content-Type'] = 'application/vnd.ms-excel'
    response['Content-Disposition'] = 'attachment; filename=ms_errors.xlsx'
    return response


class RowColumnMixin:
    row = 1
    column = 1
    row_start = 1
    column_start = 1

    def __init__(self) -> None:
        self.row = self.row_start
        self.column = self.column_start

    def next_row(self, next: int = 1) -> int:
        """
        Переход строки
        """
        self.row += next
        return self.row

    def next_column(self, next: int = 1) -> int:
        """
        Переход столбца
        """
        self.column += next
        return self.column


class ImportExcelAbstract(RowColumnMixin):
    """
    Класс инструмент для импорта данных их Excel
    """

    EXTENSIONS = ['.xlsx', '.xls']
    MAX_MB = 50

    def __init__(self):
        super().__init__()
        self.ws = None
        self.errors = {}

    def parse_document(self, file, data=None) -> [{dict, bool}]:
        """
        Сюда передаем документ для импорта данных
        """
        data = data if data else {}
        if self._is_valid_file(file):
            try:
                wb = load_workbook(file, data_only=True)
                self.ws = wb.active
                result = self._import_doc(data)
                if result:
                    return result, True
            except (BadZipfile, OSError):
                self._add_error('file error', 'Ошибка чтения файла')
        return self.errors, False

    def _import_doc(self, data: dict) -> None:
        raise NotImplementedError

    def _add_error(self, key, text_error):
        self.errors.update({key: text_error})

    def _is_valid_file(self, file) -> bool:
        # todo: Нужно будет вызывать его из вьюхи
        extensions = ['.xlsx', '.xls']
        filename, file_extension = os.path.splitext(file.name)
        if file_extension not in extensions:
            self._add_error('file_extension', 'Не верный формат файла. Нужен .xlsx .xls.')
        if file.size > 1024 * 1024 * 50:
            self._add_error('size', 'Размер файла не должен превышать 50 мб.')
        return self.is_valid()

    def is_valid(self):
        if self.errors:
            return False
        else:
            return True

    def next_value(self):
        return self.ws.cell(row=self.row, column=self.next_column()).value

    def next_str(self, default=None):
        value = self.next_value()
        if value is None:
            return default
        return str(value)

    def next_int(self, default=None):
        value = self.next_value()
        if value is None:
            return default
        return int(value)
