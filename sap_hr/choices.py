class NodeType:
    RETAIL_CHAIN = 'retail_chain'
    REGION = 'region'

    ITEMS = [
        RETAIL_CHAIN,
        REGION,
    ]

    CHOICES = (
        (RETAIL_CHAIN, 'Торговая сеть'),
        (REGION, 'Регион'),
    )


class NodeTypeEnterprise:
    RETAIL_CHAIN = 'retail_chain'
    REGION = 'region'
    MARKET = 'market'

    ITEMS = [
        RETAIL_CHAIN,
        MARKET,
        REGION
    ]

    NODE_ITEMS = [
        RETAIL_CHAIN,
        MARKET,
        REGION
    ]

    CHOICES = (
        (RETAIL_CHAIN, 'Торговая сеть'),
        (REGION, 'Регион'),
        (MARKET, 'Магазин'),
    )


class StoreTypeEnterprise:
    Y1 = 'Y1'

    ITEMS = [
        Y1,
    ]

    CHOICES = (
        (Y1, 'Y1 - Розница Hard Discounter'),
    )


class StoreStatus:
    active_values = [
        "Объект открыт",
        "Готовится к закрытию",
        "Закрыт на реконструкцию",
        "Готовится к открытию",
    ]


class LeaderType:
    REGION = 'region'
    WERK = 'werk'
    OFFICE = 'office'

    ITEMS = [
        REGION,
        WERK,
        OFFICE,
    ]

    CHOICES = (
        (REGION, 'Сотрудник региона'),
        (WERK, 'Сотрудник магазина'),
        (OFFICE, 'Офисный сотрудник'),
    )
