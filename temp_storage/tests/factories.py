import json

import factory
from factory import fuzzy
from factory.django import DjangoModelFactory

from temp_storage.choices import DraftType
from temp_storage.models import S3File, Draft
from users.tests.factories import UserFactory


class S3FileFactory(DjangoModelFactory):
    """
    Фабрика файла S3
    """
    class Meta:
        model = S3File

    url = fuzzy.FuzzyText(length=150)
    name = fuzzy.FuzzyText(length=50)
    format = fuzzy.FuzzyText(length=10)
    size = fuzzy.FuzzyInteger(low=1, high=20)
    about = fuzzy.FuzzyText(length=50)


class JSONFactory(factory.DictFactory):
    """
    Use with factory.Dict to make JSON strings.
    """
    @classmethod
    def _generate(cls, create, attrs):
        obj = super()._generate(create, attrs)
        return json.dumps(obj)


class DraftFactory(DjangoModelFactory):
    """Фабрика модели Draft."""
    class Meta:
        model = Draft

    object_type = fuzzy.FuzzyChoice(choices=DraftType.ITEMS)
    author = factory.SubFactory(UserFactory)
    json = factory.Dict({
        'badger': ['stoat'],
    }, dict_factory=JSONFactory)
