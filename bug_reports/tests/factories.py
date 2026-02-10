import factory.fuzzy
from factory.django import DjangoModelFactory

from bug_reports.models import PageBugReport
from bug_reports.choices import PageBugReportTypes
from users.tests.factories import UserFactory


class PageBugReportFactory(DjangoModelFactory):
    """
    Фабрика статьи
    """
    class Meta:
        model = PageBugReport

    url_page = factory.fuzzy.FuzzyText(length=50)
    comment = factory.fuzzy.FuzzyText(length=200)
    author = factory.SubFactory(UserFactory)
    type = factory.fuzzy.FuzzyChoice(choices=PageBugReportTypes.ITEMS)
