import openpyxl
from openpyxl.writer.excel import save_virtual_workbook

from articles.choices import AccessType
from info_messages.choices import InfoMessageChainType, InfoMessageStatus
from info_messages.models import InfoMessage, InfoMessageSubTask, InfoMessageRecipient
from approvals.models import Approval


class ExportInfoMessage():
    def __init__(self):
        self.approvals_dict = dict()
        self.fin_approval_dict = dict()

    def collect_approval_emails(self):
        emails_approved = list(
            Approval.objects.role_approval_im().select_related(
                'user__email'
            ).values_list('info_message_id', 'user__email'))
        approvals_dict = dict()
        for info_message_id, user_email in emails_approved:
            if not user_email:
                continue
            if info_message_id in approvals_dict:
                approvals_dict[info_message_id].append(user_email)
            else:
                approvals_dict[info_message_id] = [user_email]
        self.approvals_dict = approvals_dict

    def collect_fin_approval_emails(self):
        emails_approved = list(
            Approval.objects.role_fin_approval_im().select_related(
                'user__email'
            ).values_list('info_message_id', 'user__email')
        )
        fin_approval_dict = dict()
        for info_message_id, user_email in emails_approved:
            if not user_email:
                continue
            if info_message_id in fin_approval_dict.keys():
                fin_approval_dict[info_message_id].append(user_email)
            else:
                fin_approval_dict[info_message_id] = [user_email]
        self.fin_approval_dict = fin_approval_dict

    def export_to_excel(self, data):
        """
        Выгрузить список инфописем
        """

        chain_types = dict(InfoMessageChainType.CHOICES)
        chain_types[None] = ''

        statuses = dict(InfoMessageStatus.CHOICES)
        statuses[None] = ''

        access_types = dict(AccessType.CHOICES)
        access_types[None] = ''

        need_send = {
            True: 'передавать',
            False: 'не передавать'
        }

        secret = {
            True: 'содержит',
            False: 'не содержит'
        }

        deleted = {
            True: 'удалена',
            False: 'не удалена'
        }

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Информационные письма')
        headers, fields_call = zip(
            ('ID', lambda item: item.id),
            ('№ ИП', lambda item: item.number),
            ('Тема', lambda item: item.about),
            ('ТИП цепочки письма', lambda item: chain_types.get(item.chain_type)),
            ('Инициатор', lambda item: item.initiator_fio),
            ('Статус', lambda item: statuses.get(item.status)),
            ('Дата статуса', lambda item: item.status_create_dt.strftime("%d.%m.%Y %H:%M:%S") if item.status_create_dt else ''),
            ('Автор создания', lambda item: item.author_fio),
            ('Дата изменения', lambda item: item.change_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Получатель (=должность)', lambda item: str(item.recipient) if item.recipient else ''),
            ('Тип доступа', lambda item: access_types.get(item.access_type)),
            ('Плановая дата публикации', lambda item: item.plan_public_date.strftime("%d.%m.%Y %H:%M:%S") if item.plan_public_date else ''),
            ('Передать в “Моя работа”', lambda item: need_send.get(item.need_send_my_work)),
            ('Содержит коммерческую тайну', lambda item: secret.get(item.is_secret)),
            ('Передать по email', lambda item: need_send.get(item.is_email)),
            ('Запись удалена', lambda item: deleted.get(item.is_delete)),
            ('Статьи', lambda item: '; '.join([article.title for article in item.articles.all()])),
            ('Согласующий', lambda item: '; '.join([email for email in self.approvals_dict.get(item.id, []) if email])),
            ('Фин согласующий', lambda item: '; '.join([email for email in self.fin_approval_dict.get(item.id, []) if email])),
            ('Функции', lambda item: '; '.join([func.name for func in item.functions.all()])),
            ('Количество вложений', lambda item: item.attachments_count),
            ('Количество комментариев', lambda item: item.comments_count),
            ('Количество лайков', lambda item: item.likes_count),
            ('Количество просмотров', lambda item: item.views_count),
        )

        worksheet.append(headers)
        row: InfoMessage
        #  формируем словарь согласующих
        self.collect_approval_emails()
        #  формируем словарь финальных согласующих
        self.collect_fin_approval_emails()
        for row in data:
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes


class ExportInfoMessageSubTasks:

    def export_to_excel(self, data):
        """
        Выгрузить список подзадач
        """
        need_photo = {
            True: 'Да',
            False: 'Нет'
        }

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Задачи исполнителей в АСУЗ')
        headers, fields_call = zip(
            ('Название задачи', lambda item: item.task.title),
            ('№ задачи АСУЗ', lambda item: item.task_number_asuz),
            ('Дата постановки', lambda item: item.task.staging_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Время на задачу, мин', lambda item: item.task.lead_time_in_minutes),
            ('Дедлайн дата', lambda item: item.task.deadline_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Задача выставлена на', lambda item: item.task.asuz_role.value),
            ('Требуется фотоотчет об исполнении', lambda item: need_photo.get(item.task.need_photo)),
            ('Поставлена на контроль руководителю', lambda item: item.task.get_role_control_values(sep=';')),
            ('Автор логин', lambda item: item.task.create_user.username if item.task.create_user else ''),
            ('Дата время создания задачи в инфоцентре', lambda item: item.task.create_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Дата время создания задачи в asuz', lambda item: item.task.create_to_asuz_dt.strftime("%d.%m.%Y %H:%M:%S") if item.task.create_to_asuz_dt else ''),
            ('Дата время отклонения задачи', lambda item: item.task.rejected_dt.strftime("%d.%m.%Y %H:%M:%S") if item.task.rejected_dt else ''),
            ('Sap код магазина', lambda item: item.store_sap_code or ''),
            ('Исполнитель логин', lambda item: item.performer_user_login),
            ('Исполнитель фио', lambda item: item.performer_user.get_fio() if item.performer_user else ''),
            ('Роль исполнителя', lambda item: item.performer_role_display),
            ('Комментарий', lambda item: item.comment),
            ('Фото URL', lambda item: '; '.join([url for url in item.photo_url or []])),
            ('Статус задачи', lambda item: item.status.value if item.status else ''),
            ('Дата время последнего изменения', lambda item: item.change_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Название магазина', lambda item: item.get_shop_mame()),
        )

        worksheet.append(headers)
        row: InfoMessageSubTask
        for row in data:
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes


class ExportRecipients:

    def export_to_excel(self, data):
        """
        Выгрузить список получателей
        """

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Получатели рассылки')
        headers, fields_call = zip(
            ('ФИО', lambda item: item.user.fio),
            ('Email', lambda item: item.user.get_email()),
            ('Логин', lambda item: item.user.username),
            ('Должность', lambda item: item.user.get_post_name()),
            ('Условие получения', lambda item: item.get_role_display()),
        )

        worksheet.append(headers)
        row: InfoMessageRecipient
        for row in data:
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes
