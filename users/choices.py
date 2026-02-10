class Gender:
    MALE = 'male'
    FAMALE = 'famale'

    ITEMS = [
        MALE,
        FAMALE,
    ]

    CHOICES = (
        (MALE, 'Мужской'),
        (FAMALE, 'Женский'),
    )


class UserRole:
    ADMIN = 'admin'
    STAFF = 'staff'
    SUPER_ADMIN = 'super_admin'

    ITEMS = [
        ADMIN,
        STAFF,
        SUPER_ADMIN,
    ]

    CHOICES = (
        (ADMIN, 'Администратор портала'),
        (STAFF, 'Пользователь портала'),
        (SUPER_ADMIN, 'Суперадмин'),
    )


class UserImStaff:
    TS = 'ts'
    MACRO = 'macro'
    CLUSTER = 'cluster'
    MARKET = 'market'

    ITEMS = [
        TS,
        MACRO,
        CLUSTER,
        MARKET,
    ]

    CHOICES = (
        (TS, 'Я сотрудник центрального офиса ТС-5'),
        (MACRO, 'Я сотрудник офиса макрорегиона'),
        (CLUSTER, 'Я сотрудник офиса кластера'),
        (MARKET, 'Я сотрудник магазина'),
    )


class UserEnterpriseStructType:
    TARGET = 'target'
    SUBSCRIPTION = 'subscription'
    ADMIN_MACRO = 'admin_macro'

    ITEMS = [
        TARGET,
        SUBSCRIPTION,
        ADMIN_MACRO,

    ]

    CHOICES = (
        (TARGET, 'Таргетинг'),
        (SUBSCRIPTION, 'Подписка'),
        (ADMIN_MACRO, 'Администратор макрорегиона'),
    )
