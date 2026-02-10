import factory.fuzzy
from factory.django import DjangoModelFactory

from notifications.choices import NotificationChapter, NotificationCategory, NotificationType
from notifications.models import Notification
from users.tests.factories import UserFactory


class NotificationFactory(DjangoModelFactory):
    """
    Фабрика инфописьма
    """
    class Meta:
        model = Notification

    user = factory.SubFactory(UserFactory)
    type = factory.fuzzy.FuzzyChoice(choices=NotificationType.ITEMS)
    category = factory.fuzzy.FuzzyChoice(choices=NotificationCategory.ITEMS)
    chapter = factory.fuzzy.FuzzyChoice(choices=NotificationChapter.ITEMS)
