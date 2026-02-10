from string import ascii_lowercase

import factory
from factory.django import DjangoModelFactory
from factory.fuzzy import FuzzyText

from sap_hr.choices import NodeTypeEnterprise
from sap_hr.models import EnterpriseStructure
from users.models import User, UserEnterpriseStruct


class EnterpriseStructSubFactory(DjangoModelFactory):
    class Meta:
        model = EnterpriseStructure

    name = factory.fuzzy.FuzzyText(length=15)
    path = factory.fuzzy.FuzzyText(length=15)
    type = factory.fuzzy.FuzzyChoice(choices=NodeTypeEnterprise.ITEMS)
    sap_code = factory.fuzzy.FuzzyText(length=15)
    distribution_channel_code = factory.fuzzy.FuzzyText(length=5)


class UserFactory(DjangoModelFactory):
    """
    Фабрика Пользователя
    """
    class Meta:
        model = User

    username = FuzzyText(length=12, chars=ascii_lowercase)
    fio = FuzzyText(length=50)
    email = FuzzyText(length=12, suffix='_a@yandex.ru')


class UserEnterpriseStructFactory(DjangoModelFactory):
    class Meta:
        model = UserEnterpriseStruct

    enterprise_struct = factory.SubFactory(EnterpriseStructSubFactory)
