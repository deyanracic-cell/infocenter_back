import factory.fuzzy
from django.utils import timezone
from factory.django import DjangoModelFactory

from articles.choices import AccessType, TestQuestionType
from articles.models import (
    Article, New, ArticleCategory, ArticleEnterpriseStruct, ArticlePostGroup,
    ArticleComment, TestQuestion, TestAnswer, ArticleCourse
)
from dictionaries.tests.factories import GeographyFactory, CategoryFactory
from sap_hr.tests.factories import EnterpriseStructureFactory, PostGroupFactory
from users.tests.factories import UserFactory


class ArticleFactory(DjangoModelFactory):
    """
    Фабрика статьи
    """
    class Meta:
        model = Article

    title = factory.fuzzy.FuzzyText(length=50)
    content_html = factory.fuzzy.FuzzyText(length=200)
    author = factory.SubFactory(UserFactory)
    change_last_user = factory.SubFactory(UserFactory)
    is_secret = False


class NewFactory(DjangoModelFactory):
    """
    Фабрика новости
    """

    class Meta:
        model = New

    title = factory.fuzzy.FuzzyText()
    content_html = factory.fuzzy.FuzzyText()
    is_view = True
    access_type = factory.fuzzy.FuzzyChoice(choices=AccessType.ITEMS)
    geography = factory.fuzzy.FuzzyText()
    recipient = factory.fuzzy.FuzzyText()
    is_send_my_work = False
    plan_public_date = factory.fuzzy.FuzzyDateTime(start_dt=timezone.now())

    author = factory.SubFactory(UserFactory)
    change_last_user = factory.SubFactory(UserFactory)
    geography = factory.SubFactory(GeographyFactory)


class ArticleCategoryFactory(DjangoModelFactory):
    class Meta:
        model = ArticleCategory

    article = factory.SubFactory(ArticleFactory)
    category = factory.SubFactory(CategoryFactory)


class ArticlePostGroupFactory(DjangoModelFactory):
    class Meta:
        model = ArticlePostGroup

    article = factory.SubFactory(ArticleFactory)
    postgroup = factory.SubFactory(PostGroupFactory)


class ArticleEnterpriseStructFactory(DjangoModelFactory):
    class Meta:
        model = ArticleEnterpriseStruct
    article = factory.SubFactory(ArticleFactory)
    enterprise_struct = factory.SubFactory(EnterpriseStructureFactory)


class ArticleCommentFactory(DjangoModelFactory):
    class Meta:
        model = ArticleComment

    comment = factory.fuzzy.FuzzyText(length=50)
    article = factory.SubFactory(ArticleFactory)
    user = factory.SubFactory(UserFactory)


class TestQuestionFactory(DjangoModelFactory):
    """
    Фабрика тестового вопроса
    """

    class Meta:
        model = TestQuestion

    article = factory.SubFactory(ArticleFactory)
    question = factory.fuzzy.FuzzyText()
    type = factory.List([factory.fuzzy.FuzzyChoice(choices=TestQuestionType.ITEMS)])

    author = factory.SubFactory(UserFactory)


class TestAnswerFactory(DjangoModelFactory):
    class Meta:
        model = TestAnswer

    test_question = factory.SubFactory(TestQuestionFactory)
    is_true = True
    answer = factory.fuzzy.FuzzyText(length=50)


class ArticleCourseFactory(DjangoModelFactory):
    class Meta:
        model = ArticleCourse

    article = factory.SubFactory(ArticleFactory)
