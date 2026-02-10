import datetime

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory
from factory.fuzzy import FuzzyText, FuzzyInteger, FuzzyChoice

from dictionaries.tests.factories import AsuzRoleFactory, AsuzDeviationTypesFactory, FunctionFactory
from info_messages.choices import SelectionType
from info_messages.models import (
    InfoMessage, InfoMessageEnterpriseStruct, InfoMessagePostGroup,
    InfoMessageTask, InfoMessageComment, InfoMessageRecipient,
    RequestInfoMessage
)
from sap_hr.tests.factories import EnterpriseStructureFactory, PostGroupFactory
from users.tests.factories import UserFactory


class InfoMessageFactory(DjangoModelFactory):
    """
    Фабрика инфописьма
    """
    class Meta:
        model = InfoMessage

    author = factory.SubFactory(UserFactory)
    change_last_user = factory.SubFactory(UserFactory)
    initiator = factory.SubFactory(UserFactory)
    plan_public_date = factory.LazyFunction(timezone.now)


class InfoMessageEnterpriseStructFactory(DjangoModelFactory):
    class Meta:
        model = InfoMessageEnterpriseStruct

    info_message = factory.SubFactory(InfoMessageFactory)
    enterprise_struct = factory.SubFactory(EnterpriseStructureFactory)


class InfoMessagePostGroupFactory(DjangoModelFactory):
    class Meta:
        model = InfoMessagePostGroup

    info_message = factory.SubFactory(InfoMessageFactory)
    postgroup = factory.SubFactory(PostGroupFactory)


class InfoMessageTaskFactory(DjangoModelFactory):
    class Meta:
        model = InfoMessageTask

    info_message = factory.SubFactory(InfoMessageFactory)
    order_num = 1
    title = FuzzyText(length=50)
    description = FuzzyText(length=50)
    lead_time_in_minutes = FuzzyInteger(low=30, high=120)
    staging_dt = timezone.now()
    deadline_dt = timezone.now() + datetime.timedelta(days=5)
    asuz_deviation_type = factory.SubFactory(AsuzDeviationTypesFactory)
    asuz_role = factory.SubFactory(AsuzRoleFactory)
    need_control = True
    need_photo = True
    task_access = FuzzyChoice(choices=SelectionType.ITEMS)


class InfoMessageCommentFactory(DjangoModelFactory):
    class Meta:
        model = InfoMessageComment
    comment = FuzzyText(length=50)
    user = factory.SubFactory(UserFactory)
    info_message = factory.SubFactory(InfoMessageFactory)


class InfoMessageRecipientFactory(DjangoModelFactory):
    class Meta:
        model = InfoMessageRecipient

    user = factory.SubFactory(UserFactory)
    info_message = factory.SubFactory(InfoMessageFactory)


class RequestInfoMessageFactory(DjangoModelFactory):
    class Meta:
        model = RequestInfoMessage

    about = FuzzyText(length=30)
    recipient = FuzzyText(length=30)
    geography = FuzzyText(length=150)
    content_html = FuzzyText(length=150)
    user_comment = FuzzyText(length=30)
    change_last_user = factory.SubFactory(UserFactory)
    initiator = factory.SubFactory(UserFactory)
    plan_public_date = factory.LazyFunction(timezone.now)
    init_function = factory.SubFactory(FunctionFactory)
