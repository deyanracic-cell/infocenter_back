class NotificationType:
    NEW_TASKS = 'new_tasks'
    NEW_MESSAGES = 'new_messages'

    ITEMS = [
        NEW_TASKS,
        NEW_MESSAGES,
    ]

    CHOICES = (
        (NEW_TASKS, 'Новые задачи'),
        (NEW_MESSAGES, 'Новые сообщения'),
    )


class NotificationCategory:
    BASE = 'base'
    INFO = 'info'
    BUG = 'bug'

    ITEMS = [
        BASE,
        INFO,
        BUG,
    ]

    CHOICES = (
        (BASE, 'База знаний'),
        (INFO, 'Информ письмо'),
        (BUG, 'Сообщение об ошибке'),
    )


class NotificationChapter:
    NEW_COMMENT = 'new_comment'
    NEW_MSG_ADMIN_CHAT = 'new_msg_admin_chat'
    NEW_ANSWER = 'new_answer'
    NEW_ANSWER_ADMIN_CHAT = 'new_answer_admin_chat'
    AWAIT_REVIEW = 'await_review'
    AWAIT_DONE_TASK = 'await_done_task'
    AWAIT_APPROVAL = 'await_approval'
    AWAIT_REVISION = 'await_revision'
    APPROVAL = 'approval'
    INFO_BUG = 'info_bug'
    ARTICLE_BUG = 'article_bug'
    BASE_ON_ACTUALIZATION = 'base_on_actualization'

    ITEMS = [
        NEW_COMMENT,
        NEW_MSG_ADMIN_CHAT,
        NEW_ANSWER,
        NEW_ANSWER_ADMIN_CHAT,
        AWAIT_REVIEW,
        AWAIT_DONE_TASK,
        AWAIT_APPROVAL,
        AWAIT_REVISION,
        APPROVAL,
        BASE_ON_ACTUALIZATION,
        INFO_BUG,
        ARTICLE_BUG
    ]

    CHOICES = (
        (NEW_COMMENT, 'Новые комментарии пользователей в ваших статьях/ИП'),
        (NEW_MSG_ADMIN_CHAT, 'Новые сообщения в чате администратор'),
        (NEW_ANSWER, 'Ответы на ваши сообщения'),
        (NEW_ANSWER_ADMIN_CHAT, 'Ответы на ваши сообщения в чате администратор'),
        (AWAIT_REVIEW, 'Ожидает вашего ознакомления'),
        (AWAIT_DONE_TASK, 'Требуется выполнить поручения по магазину'),
        (AWAIT_APPROVAL, 'Ожидает вашего согласования'),
        (AWAIT_REVISION, 'Требуется доработка (документ отклонен)'),
        (APPROVAL, 'Согласовано'),
        (BASE_ON_ACTUALIZATION, 'Требуется актуализация статьи'),
        (INFO_BUG, 'Ошибка ИП'),
        (ARTICLE_BUG, 'Ошибка статьи'),
    )
