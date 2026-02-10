import factory
from factory.django import DjangoModelFactory
from factory import fuzzy

from approvals.models import Approval
from users.tests.factories import UserFactory


class ApprovalFactory(DjangoModelFactory):
    class Meta:
        model = Approval

    user = factory.SubFactory(UserFactory)
    author = factory.SubFactory(UserFactory)
    comment = fuzzy.FuzzyText(length=25)
