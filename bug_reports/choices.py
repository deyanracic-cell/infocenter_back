
class PageBugReportTypes:
    CONTENT = 'content'
    ANOTHER = 'another'

    ITEMS = (
        CONTENT,
        ANOTHER,

    )

    CHOICES = (
        (CONTENT, 'Ошибка в содержании статьи/ИП'),
        (ANOTHER, 'Другая ошибка'),
    )
