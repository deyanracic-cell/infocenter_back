import openpyxl
from openpyxl.writer.excel import save_virtual_workbook

from articles.choices import ArticleType, ArticleStatus
from approvals.models import Approval
from dictionaries.models import Category


class ExportArticle:

    def __init__(self):
        self.approvals_from_function_dict = dict()
        self.approvals_from_operation_dict = dict()
        self.approvals_from_teach_dict = dict()
        self.categories_tree = dict()

    def collect_approval_from_function_emails(self):
        emails_approved = list(
            Approval.objects.role_from_function().select_related(
                'user__email'
            ).values_list('article_id', 'user__email'))
        approvals_from_function_dict = dict()
        for article_id, user_email in emails_approved:
            if not user_email:
                continue
            if article_id in approvals_from_function_dict:
                approvals_from_function_dict[article_id].append(user_email)
            else:
                approvals_from_function_dict[article_id] = [user_email]
        self.approvals_from_function_dict = approvals_from_function_dict

    def collect_approval_from_operation_emails(self):
        emails_approved = list(
            Approval.objects.role_from_operation().select_related(
                'user__email'
            ).values_list('article_id', 'user__email')
        )
        approvals_from_operation_dict = dict()
        for article_id, user_email in emails_approved:
            if not user_email:
                continue
            if article_id in approvals_from_operation_dict.keys():
                approvals_from_operation_dict[article_id].append(user_email)
            else:
                approvals_from_operation_dict[article_id] = [user_email]
        self.approvals_from_operation_dict = approvals_from_operation_dict

    def collect_approval_from_teach_dict_emails(self):
        emails_approved = list(
            Approval.objects.role_from_teach().select_related(
                'user__email'
            ).values_list('article_id', 'user__email')
        )
        approvals_from_teach_dict = dict()
        for article_id, user_email in emails_approved:
            if not user_email:
                continue
            if article_id in approvals_from_teach_dict.keys():
                approvals_from_teach_dict[article_id].append(user_email)
            else:
                approvals_from_teach_dict[article_id] = [user_email]
        self.approvals_from_teach_dict = approvals_from_teach_dict

    def collect_categories_tree(self):
        categories = Category.objects.all()
        categories_tree_dict = dict()

        for category in categories:
            categories_tree_dict[category.id] = list(category.get_ancestors().values_list('name', flat=True))
            categories_tree_dict[category.id].append(category.name)

        self.categories_tree = categories_tree_dict

    def export_to_excel(self, data):
        """
        Выгрузить список инфописем
        """

        article_types = dict(ArticleType.CHOICES)
        article_types[None] = ''

        statuses = dict(ArticleStatus.CHOICES)
        statuses[None] = ''

        secret = {
            True: 'содержит',
            False: 'не содержит'
        }

        deleted = {
            True: 'удалена',
            False: 'не удалена'
        }

        workbook = openpyxl.Workbook(write_only=True)
        worksheet = workbook.create_sheet(title='Статьи')
        headers, fields_call = zip(
            ('ID', lambda item: item.id),
            ('Название статьи', lambda item: item.title),
            ('Тип', lambda item: article_types.get(item.type)),
            ('Статус', lambda item: statuses.get(item.status)),
            ('Дата статуса', lambda item: item.status_create_dt.strftime("%d.%m.%Y %H:%M:%S") if item.status_create_dt else ''),
            ('Автор создания', lambda item: item.author_fio),
            ('Дата изменения', lambda item: item.change_dt.strftime("%d.%m.%Y %H:%M:%S")),
            ('Кем проверено на актуальность', lambda item: item.controller_fio if item.controller else ''),
            ('Когда проверено на актуальность', lambda item: item.date_check.strftime("%d.%m.%Y %H:%M:%S") if item.date_check else ''),
            ('Содержит коммерческую тайну', lambda item: secret.get(item.is_secret)),
            ('Запись удалена', lambda item: deleted.get(item.is_delete)),
            ('Категории', lambda item: '/'.join([category_name for category_name in self.categories_tree.get(item.category_id, [])])),
            ('Эксперт от функции', lambda item: '; '.join([email for email in self.approvals_from_function_dict.get(item.id, []) if email])),
            ('Эксперт от ИнфоЦентра', lambda item: '; '.join([email for email in self.approvals_from_operation_dict.get(item.id, []) if email])),
            ('Эксперт от обучения', lambda item: '; '.join([email for email in self.approvals_from_teach_dict.get(item.id, []) if email])),
            ('Функции', lambda item: '; '.join([func.name for func in item.functions.all()])),
            ('Количество новостей', lambda item: item.news_count),
            ('Количество вложений', lambda item: item.attachments_count),
            ('Количество комментариев', lambda item: item.comments_count),
            ('Количество вопросов', lambda item: item.test_questions_count),
            ('Количество лайков', lambda item: item.likes_count),
            ('Количество просмотров', lambda item: item.views_count),
            ('Курсы', lambda item: 'да' if item.courses_count > 0 else 'нет'),
            ('Ссылка на статью', lambda item: item.web_link),
        )

        worksheet.append(headers)
        #  формируем словарь согласующих от функции
        self.collect_approval_from_function_emails()
        #  формируем словарь согласующих от ИнфоЦентра
        self.collect_approval_from_operation_emails()
        #  формируем словарь согласующих от обучения
        self.collect_approval_from_teach_dict_emails()
        #  формируем словарь иерархии категорий
        self.collect_categories_tree()

        for row in data:    # type: Article
            worksheet.append([f_call(row) for f_call in fields_call])

        wb_bytes = save_virtual_workbook(workbook)
        return wb_bytes
