

class ApprovalRole:
    FROM_FUNCTION = 'from_function'
    FROM_OPERATION = 'from_operation'
    FROM_TEACH = 'from_teach'
    APPROVAL_IM = 'approval_im'
    FIN_APPROVAL_IM = 'fin_approval_im'

    ARTICLE_ITEMS = [
        FROM_FUNCTION,
        FROM_OPERATION,
        FROM_TEACH,
    ]
    IM_ITEMS = [
        APPROVAL_IM,
        FIN_APPROVAL_IM,
    ]
    ITEMS = ARTICLE_ITEMS + IM_ITEMS
    ARTICLE_CHOICES = (
        (FROM_FUNCTION, 'От функции'),
        (FROM_OPERATION, 'От операции'),
        (FROM_TEACH, 'От обучения'),
    )
    IM_CHOICES = (
        (APPROVAL_IM, 'Согласующий ИП'),
        (FIN_APPROVAL_IM, 'ФинСогласующий ИП'),
    )
    CHOICES = ARTICLE_CHOICES + IM_CHOICES


class ApprovalStatus:
    DRAFT = 'draft'
    ON_APPROVAL = 'on_approval'
    ON_REVISION = 'on_revision'
    AGREED = 'agreed'
    ACTUALIZATION = 'actualization'
    REJECTED = 'rejected'

    ITEMS = (
        DRAFT,
        ON_APPROVAL,
        ON_REVISION,
        AGREED,
        ACTUALIZATION,
        REJECTED,
    )

    CHOICES = (
        (DRAFT, 'Черновик'),
        (ON_APPROVAL, 'На согласовании'),
        (ON_REVISION, 'Доработать'),
        (AGREED, 'Согласовано'),
        (ACTUALIZATION, 'На актуализации'),
        (REJECTED, 'Отклонено'),
    )
