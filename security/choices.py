

class EventType:
    NOT_IDENTIFIED = 'not_identified'
    DATA_EXPORT = 'data_export'

    ITEMS = [
        NOT_IDENTIFIED,
        DATA_EXPORT
    ]

    CHOICES = (
        (NOT_IDENTIFIED, 'Не идентифицирован'),
        (DATA_EXPORT, 'Экспорт данных')
    )


class EventStatus:
    SUCCESS = 'success'
    FAILURE = 'failure'

    ITEMS = [
        SUCCESS,
        FAILURE,
    ]

    CHOICES = (
        (SUCCESS, 'Успешно'),
        (FAILURE, 'Сбой'),
    )
