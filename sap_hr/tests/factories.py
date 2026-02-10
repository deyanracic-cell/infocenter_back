from string import ascii_lowercase

import factory.fuzzy

from sap_hr.choices import LeaderType, NodeTypeEnterprise, NodeType
from sap_hr.models import Leader, Post, PostGroup, EnterpriseStructure, Store, Node


class PostGroupFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PostGroup

    name = factory.fuzzy.FuzzyText(length=50)


class PostFactory(factory.django.DjangoModelFactory):

    class Meta:
        model = Post

    code = factory.fuzzy.FuzzyText(length=10)
    name = factory.fuzzy.FuzzyText(length=50)
    staff_group = factory.SubFactory(PostGroupFactory)


class LeaderFactory(factory.django.DjangoModelFactory):
    """
    Фабрика Пользователя
    """
    class Meta:
        model = Leader

    leader_type = factory.fuzzy.FuzzyChoice(choices=LeaderType.ITEMS)
    ts_code = factory.fuzzy.FuzzyText(length=12)
    ts_portal_code = factory.fuzzy.FuzzyText(length=12)
    macro_code = factory.fuzzy.FuzzyText(length=12)
    div_code = factory.fuzzy.FuzzyText(length=12)
    div_portal_code = factory.fuzzy.FuzzyText(length=12)
    cl_code = factory.fuzzy.FuzzyText(length=12)
    cl_portal_code = factory.fuzzy.FuzzyText(length=12)
    cfo_code = factory.fuzzy.FuzzyText(length=12)
    cfo_portal_code = factory.fuzzy.FuzzyText(length=12)
    main_tn = factory.fuzzy.FuzzyText(length=12)
    tn = factory.fuzzy.FuzzyText(length=12)
    fio = factory.fuzzy.FuzzyText(length=12)
    role = factory.fuzzy.FuzzyText(length=12)
    stell_code = factory.fuzzy.FuzzyText(length=12)
    stell_text = factory.fuzzy.FuzzyText(length=12)
    employ_percent = factory.fuzzy.FuzzyText(length=12)
    email = factory.fuzzy.FuzzyText(length=12)
    phone = factory.fuzzy.FuzzyText(length=12)
    gender = factory.fuzzy.FuzzyText(length=12)
    user_login = factory.fuzzy.FuzzyText(length=12, chars=ascii_lowercase)
    hr_code = factory.fuzzy.FuzzyText(length=12)
    spv_type = factory.fuzzy.FuzzyText(length=5)
    post = factory.SubFactory(PostFactory)


class EnterpriseStructureFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = EnterpriseStructure

    name = factory.fuzzy.FuzzyText(length=15)
    path = factory.fuzzy.FuzzyText(length=15)
    type = factory.fuzzy.FuzzyChoice(choices=NodeTypeEnterprise.ITEMS)
    sap_code = factory.fuzzy.FuzzyText(length=15)
    distribution_channel_code = factory.fuzzy.FuzzyText(length=5)


class StoreFactory(factory.django.DjangoModelFactory):

    class Meta:
        model = Store

    store_code = factory.fuzzy.FuzzyText(length=30)
    store_name = factory.fuzzy.FuzzyText(length=30)
    cfo_code = factory.fuzzy.FuzzyText(length=30)


class NodeFactory(factory.django.DjangoModelFactory):

    class Meta:
        model = Node

    mdm_code = factory.fuzzy.FuzzyText(length=15)
    sap_code = factory.fuzzy.FuzzyText(length=15)
    name = factory.fuzzy.FuzzyText(length=30)
    node_type = factory.fuzzy.FuzzyChoice(choices=NodeType.ITEMS)
    path = factory.fuzzy.FuzzyText(length=30)
    is_active = True
