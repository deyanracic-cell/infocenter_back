from utils.choices import GeographyChoices


class LikeType:
    """
    Тип лайка
    """
    LIKE = 'like'
    DISLIKE = 'dislike'

    ITEMS = [
        LIKE,
        DISLIKE,
    ]

    CHOICES = (
        (LIKE, 'Лайк'),
        (DISLIKE, 'Дизлайк'),
    )


class ArticleType:
    """
    Тип статьи
    """
    ARTICLE = 'article'
    PROJECT = 'project'

    ITEMS = (
        ARTICLE,
        PROJECT,
    )

    CHOICES = (
        (ARTICLE, 'Статья'),
        (PROJECT, 'Проект'),
    )


class ArticleStatus:
    """
    Статусы статьи
    """
    DRAFT = 'draft'
    ON_APPROVAL = 'on_approval'
    REJECTED = 'rejected'
    AGREED = 'agreed'
    PUBLISHED = 'published'
    ON_REVISION = 'on_revision'
    ON_ACTUALIZATION = 'on_actualization'

    ITEMS = (
        DRAFT,
        ON_APPROVAL,
        REJECTED,
        AGREED,
        PUBLISHED,
        ON_REVISION,
        ON_ACTUALIZATION,
    )

    CHOICES = (
        (DRAFT, 'Черновик'),
        (ON_APPROVAL, 'На согласовании'),
        (REJECTED, 'Отклонено'),
        (AGREED, 'Согласовано'),
        (PUBLISHED, 'Опубликовано'),
        (ON_REVISION, 'Доработать'),
        (ON_ACTUALIZATION, 'На актуализации'),
    )


class AccessType:
    FEDERAL = 'federal'
    REGIONAL = 'regional'

    ITEMS = [
        FEDERAL,
        REGIONAL,
    ]

    CHOICES = (
        (FEDERAL, 'Федеральное'),
        (REGIONAL, 'Региональное'),
    )


class ArticleAttachmentType:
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


class ArticleGeography(GeographyChoices):
    """ Предопределенные значения поля "География" """


class NewGeography(GeographyChoices):
    """
    Предопределенные значения поля "География"
    """


class TestQuestionType:
    QUALIFY = 'qualify'
    EVALUATE = 'evaluate'

    ITEMS = [
        QUALIFY,
        EVALUATE,
    ]

    CHOICES = (
        (QUALIFY, 'Квалификационный'),
        (EVALUATE, 'Оценочный'),
    )


class TestQuestionPostType:
    ADMIN = 'admin'
    DIRECTOR = 'director'
    SPV = 'spv'

    ITEMS = [
        ADMIN,
        DIRECTOR,
        SPV,
    ]

    CHOICES = (
        (ADMIN, 'Административный персонал'),
        (DIRECTOR, 'Директор магазина'),
        (SPV, 'Супервайзер'),
    )


class AnswerType:
    ONE = 'one'
    MANY = 'many'
    ALGORITHM = 'algorithm'

    ITEMS = [
        ONE,
        MANY,
        ALGORITHM,
    ]

    CHOICES = (
        (ONE, 'Один ответ верный'),
        (MANY, 'Несколько ответов верных'),
        (ALGORITHM, 'Алгоритм'),
    )


class ArticleAccess:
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


class NewsAccess:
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
