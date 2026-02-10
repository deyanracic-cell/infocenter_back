class CategoryUserType:
    ADMIN = 'admin'
    EXPERT = 'expert'

    ITEMS = [
        ADMIN,
        EXPERT,
    ]

    CHOICES = (
        (ADMIN, 'Администратор'),
        (EXPERT, 'Эксперт'),
    )
