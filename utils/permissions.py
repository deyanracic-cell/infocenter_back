

class RolePermissions:
    """
    Собраны всевозможные права
    """
    # Глобальные права по ролям
    CAN_NEW_CREATE = 'can_new_create'  # Создание новости
    CAN_NEW_EDIT = 'can_new_edit'  # Редактировать
    CAN_NEW_DELETE = 'can_new_delete'  # Удалить
    CAN_NEW_RECOVER = 'can_new_recover'  # Восстановить
    CAN_NEW_CATEGORY_CREATE = 'can_new_category_create'

    # Права ундивидуальные по объектам
    CAN_ARTICLE_CREATE = 'can_article_create'  # Создать
    CAN_ARTICLE_EDIT = 'can_article_edit'  # Редактировать
    CAN_ARTICLE_DELETE = 'can_article_delete'  # Удалить
    CAN_ARTICLE_ON_ACTUALIZATION = 'can_article_on_actualization'  # На актуализацию
    CAN_ARTICLE_ON_APPROVAL = 'can_article_on_approval'  # Отправить на согласование
    CAN_ARTICLE_AGREED = 'can_article_agreed'  # Согласовать
    CAN_ARTICLE_AGREED_BY_USER = 'can_article_agreed_by_user'  # Согласовать за кого-то
    CAN_ARTICLE_REJECTED = 'can_article_rejected'  # Отклонить
    CAN_ARTICLE_REJECTED_BY_USER = 'can_article_rejected_by_user'  # Отклонить за кого-то
    CAN_ARTICLE_RECOVER = 'can_article_recover'  # Восстановить
    # Отображение вкладки “Чат администратор” в режиме просмотра статьи
    CAN_ARTICLE_ADMIN_CHAT_VIEW = 'can_article_admin_chat_view'

    CAN_CATEGORY_CREATE = 'can_category_create'  # Создать
    CAN_CATEGORY_EDIT = 'can_category_edit'  # Редактировать
    CAN_CATEGORY_DELETE = 'can_category_delete'  # Удалить

    CAN_INFO_MESSAGE_CREATE = 'can_info_message_create'  # Создание ИП
    CAN_INFO_MESSAGE_EDIT = 'can_info_message_edit'  # Редактировать ИП
    CAN_INFO_MESSAGE_DELETE = 'can_info_message_delete'  # Удалить ИП
    CAN_INFO_MESSAGE_COPY = 'can_info_message_copy'  # Копировать ИП
    CAN_INFO_MESSAGE_CREATE_CHAIN = 'can_info_message_create_chain'  # Добавить ИП в цепочку
    CAN_INFO_MESSAGE_ON_APPROVAL = 'can_info_message_on_approval'  # Отправить на согласование
    CAN_INFO_MESSAGE_AGREED = 'can_info_message_agreed'  # Согласовать
    CAN_INFO_MESSAGE_AGREED_BY_USER = 'can_info_message_agreed_by_user'  # Согласовать за кого-то
    CAN_INFO_MESSAGE_ON_REVISION = 'can_info_message_on_revision'  # Дополнить/Исправить
    CAN_INFO_MESSAGE_REJECTED = 'can_info_message_rejected'  # Отклонить за себя
    CAN_INFO_MESSAGE_REJECTED_BY_USER = 'can_info_message_rejected_by_user'  # Отклонить за кого то
    CAN_INFO_MESSAGE_RECOVER = 'can_info_message_recover'  # Восстановить
    # Отображение вкладки “Чат администратор” в режиме просмотра ИП
    CAN_INFO_MESSAGE_ADMIN_CHAT_VIEW = 'can_info_message_admin_chat_view'

    CAN_COMMENT_EDIT = 'can_comment_edit'  # редактировать комментарий
    CAN_COMMENT_DELETE = 'can_comment_delete'  # удалить комментарий
    CAN_COMMENT_REPLY = 'can_comment_reply'  # ответить на комментарий

    CAN_ADMIN_COMMENT_CREATE = 'can_admin_comment_create'  # создать админский комментарий
    CAN_ADMIN_COMMENT_EDIT = 'can_admin_comment_edit'  # редактировать админский комментарий
    CAN_ADMIN_COMMENT_DELETE = 'can_admin_comment_delete'  # удалить админский комментарий
    CAN_ADMIN_COMMENT_REPLY = 'can_admin_comment_reply'  # ответить на админский комментарий

    CAN_APPROVAL_PAGE_VIEW = 'can_approval_page_view'  # Просматривать список согласований

    CAN_USER_PAGE_VIEW = 'can_user_page_view'  # Просматривать пользовательские страницы
    CAN_USER_PAGE_EDIT = 'can_user_page_edit'  # Редактировать пользовательские страницы
    CAN_TASK_PAGE_VIEW = 'can_task_page_view'  # Оторазить вкладку “задачи“

    CAN_REPORT_PAGE_VIEW = 'can_report_page_view'  # Права доступа страницы “Отчеты“
    CAN_FUNCTION_PAGE_VIEW = 'can_function_page_view'  # Права доступа страницы “Функции“

    CAN_TRASH_PAGE_VIEW = 'can_trash_page_view'  # Права доступа страницы "Корзина"
    CAN_BAG_REPORT_PAGE_VIEW = 'can_bag_report_page_view'  # Отобразить вкладку “Сообщения об ошибках“

    CAN_REQUEST_INFO_ADMIN = 'can_request_info_admin'
    CAN_REQUEST_INFO_EDIT = 'can_request_info_edit'
    CAN_REQUEST_INFO_DELETE = 'can_request_info_delete'
