from utils.choices import GeographyChoices


class InfoMessageStatus:
    """
    Статусы инфо письма
    """
    DRAFT = 'draft'
    ON_APPROVAL = 'on_approval'
    ON_REVISION = 'on_revision'
    AGREED = 'agreed'
    PUBLISHED = 'published'
    REJECTED = 'rejected'

    ITEMS = (
        DRAFT,
        ON_APPROVAL,
        ON_REVISION,
        AGREED,
        PUBLISHED,
        REJECTED,
    )

    CHOICES = (
        (DRAFT, 'Черновик'),
        (ON_APPROVAL, 'На согласовании'),
        (ON_REVISION, 'Доработать'),
        (AGREED, 'Согласовано'),
        (PUBLISHED, 'Опубликовано'),
        (REJECTED, 'Отклонено'),
    )

    FOR_APPROVAL_LIST = (
        DRAFT,
        ON_APPROVAL,
        ON_REVISION,
        AGREED,
    )


class InfoMessageRecipientRole:
    TARGET = 'target'
    SUBSCRIPTION = 'subscription'
    COPY = 'copy'

    ITEMS = (
        TARGET,
        COPY,
    )

    CHOICES = (
        (TARGET, 'Таргетинг'),
        (SUBSCRIPTION, 'Подписка'),
        (COPY, 'Копия'),
    )


class InfoMessageAttachmentType:
    MEDIA = 'media'
    ATTACHMENT = 'attachment'
    SERVICE = 'service'

    ITEMS = [
        MEDIA,
        ATTACHMENT,
        SERVICE
    ]

    CHOICES = (
        (MEDIA, 'Медиа'),
        (ATTACHMENT, 'Приложение'),
        (SERVICE, 'Служебное приложение'),
    )


class InfoMessageChainType:
    NEW = 'new'
    ADDITION = 'addition'
    CORRECTION = 'correction'

    ITEMS = [
        NEW,
        ADDITION,
        CORRECTION,
    ]

    CHOICES = (
        (NEW, 'Новое'),
        (ADDITION, 'Дополнение'),
        (CORRECTION, 'Исправление'),
    )


class InfoMessageToType(GeographyChoices):
    """ Предопределенные значения поля "Кому" """


class InfoMessageAccess:
    FILTER = 'filter'
    EXCEL = 'excel'
    ALL = 'all'

    ITEMS = [
        FILTER,
        EXCEL,
        ALL,
    ]

    CHOICES = (
        (FILTER, 'Доступ к просмотру через фильтры'),
        (EXCEL, 'Доступ к просмотру через Excel'),
        (ALL, 'Доступно всем'),
    )


class SelectionType:
    FILTER = 'filter'
    EXCEL = 'excel'

    ITEMS = [
        FILTER,
        EXCEL,
    ]
    CHOICES = (
        (FILTER, 'Через фильтр'),
        (EXCEL, 'Загрузкой через Excel'),
    )


class TemplateType:
    TASK = 'task'
    INFO = 'info'

    ITEMS = [
        TASK,
        INFO,
    ]
    CHOICES = (
        (TASK, 'Задача'),
        (INFO, 'Инфо письмо'),
    )


class NotificationAccess(SelectionType):
    """Способ выбора оргструктуры для рассылки"""


class UpdateStatus:
    IN_PROGRESS = 'in_progress'
    SUCCESS = 'success'
    ERROR = 'error'

    ITEMS = [
        IN_PROGRESS,
        SUCCESS,
        ERROR
    ]
    CHOICES = (
        (IN_PROGRESS, 'В процессе'),
        (SUCCESS, 'Успешно'),
        (ERROR, 'Ошибка'),
    )


class RequestInfoMessageStatus:
    NEW = 'new'
    REJECTED = 'rejected'
    ACCEPTED = 'accepted'
    DONE = 'done'

    ITEMS = [
        NEW,
        REJECTED,
        ACCEPTED,
        DONE
    ]

    CHOICES = (
        (NEW, 'Новый'),
        (REJECTED, 'Отклонен'),
        (ACCEPTED, 'Принят'),
        (DONE, 'Выполнен'),
    )
