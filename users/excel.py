import openpyxl
from openpyxl.writer.excel import save_virtual_workbook

from users.choices import UserRole, UserImStaff


class ExportUsers:

    def export_to_excel(self, data):
        """
        Выгрузить список пользователей
        """

        roles = dict(UserRole.CHOICES)
        roles[None] = ''

        im_staff = dict(UserImStaff.CHOICES)
        im_staff[None] = ''

        bool_display = {
            True: 'Да',
            False: 'Нет'
        }

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Статьи')
        headers, fields_call = zip(
            ('ID', lambda item: item.id),
            ('Логин', lambda item: item.username),
            ('Роль', lambda item: roles.get(item.role)),
            ('Я сотрудник', lambda item: roles.get(item.im_staff)),
            ('Дата создания', lambda item: item.date_joined.strftime("%d.%m.%Y %H:%M:%S")),
            ('email', lambda item: item.email if item.email else ''),
            ('Телефон', lambda item: item.phone if item.phone else ''),
            ('ФИО', lambda item: item.fio if item.fio else ''),
            ('Согласие на рассылку', lambda item: bool_display.get(item.subscribe_info_message)),
            ('Разрешение на смену согласия на рассылку', lambda item: bool_display.get(item.edit_subscribe_info_message)),
            ('Подписки', lambda item: '; '.join([structure.enterprise_struct.name for structure in item.subscriptions])),
            ('Таргетинг', lambda item: '; '.join([structure.enterprise_struct.name for structure in item.targets])),
            ('Должность', lambda item: item.leader.post.name if item.leader else ''),
            ('Группа должностей', lambda item: item.leader.post.staff_group.name if item.leader else ''),
        )

        worksheet.append(headers)

        for row in data:  # type: User
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes
