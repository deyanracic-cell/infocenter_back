import factory
from factory.django import DjangoModelFactory
from factory.fuzzy import FuzzyText

from dictionaries.models import (
    Category, Function, FunctionUser, CategoryUser,
    AsuzRole, AsuzStatus, AsuzDeviationTypes, Geography
)
from temp_storage.tests.factories import S3FileFactory
from users.tests.factories import UserFactory
from utils.utils import generate_uniq_code


def get_create_category(author, **kwargs):
    parent_category = kwargs.pop('parent_category', None)
    name = kwargs.get('name', generate_uniq_code())

    category = Category.objects.filter(name=name).first()
    if not category:
        if parent_category:
            category = parent_category.add_child(author=author, **kwargs)
        else:
            category = Category.add_root(author=author, **kwargs)
    return category


class FunctionFactory(DjangoModelFactory):
    """
    Фабрика функции
    """
    class Meta:
        model = Function

    name = FuzzyText(length=12)
    file = factory.SubFactory(S3FileFactory)


class FunctionUserFactory(DjangoModelFactory):
    """
    Фабрика привязки пользователя к функции
    """
    function = factory.SubFactory(FunctionFactory)
    user = factory.SubFactory(UserFactory)

    class Meta:
        model = FunctionUser


class CategoryUserFactory(DjangoModelFactory):
    class Meta:
        model = CategoryUser

    author = factory.SubFactory(UserFactory)


class CategoryFactory(DjangoModelFactory):
    name = FuzzyText(length=12)
    path = FuzzyText(length=5)
    depth = 1
    author = factory.SubFactory(UserFactory)

    class Meta:
        model = Category


class AsuzRoleFactory(DjangoModelFactory):
    code = FuzzyText(length=12)
    value = FuzzyText(length=5)

    class Meta:
        model = AsuzRole


class AsuzDeviationTypesFactory(DjangoModelFactory):
    code = FuzzyText(length=12)
    value = FuzzyText(length=5)

    class Meta:
        model = AsuzDeviationTypes


class AsuzStatusFactory(DjangoModelFactory):
    code = FuzzyText(length=12)
    value = FuzzyText(length=5)

    class Meta:
        model = AsuzStatus


class GeographyFactory(DjangoModelFactory):
    key = FuzzyText(length=12)
    name = FuzzyText(length=15, prefix='GN:')
    short_name = FuzzyText(length=5, prefix='GN:')

    class Meta:
        model = Geography
