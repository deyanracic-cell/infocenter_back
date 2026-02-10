import requests
from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.settings import api_settings

from articles.models import Article
from articles.serializers import ArticleDetailSerializer
from integrations.choices import FixType


class ImportFileSerializer(serializers.Serializer):
    file = serializers.FileField()


class TrueFalseChoices:
    TRUE = 'true'
    FALSE = 'false'

    CHOICES = (
        (TRUE, 'Да'),
        (FALSE, 'Нет'),
    )


class MDMNodesRetailChain:
    EXPRESS_RETAIL = 'E'
    INTERNET_RETAIL = 'I'
    CAROUSEL = 'H'
    PYATEROCHKA = 'D'
    CROSSROADS = 'S'
    OMNI = 'F'
    HARD_DISCOUNTER = 'C'

    ITEMS = [
        # EXPRESS_RETAIL,
        # INTERNET_RETAIL,
        # CAROUSEL,
        # PYATEROCHKA,
        # CROSSROADS,
        # OMNI,
        HARD_DISCOUNTER,
    ]

    CHOICES = (
        # (EXPRESS_RETAIL, 'Экспресс retail'),
        # (INTERNET_RETAIL, 'Интернет retail'),
        # (CAROUSEL, 'Карусель'),
        # (PYATEROCHKA, 'Пятерочка'),
        # (CROSSROADS, 'Перекресток'),
        # (OMNI, 'ОМНИ'),
        (HARD_DISCOUNTER, 'Hard Discounter'),
    )


class MDMNodesType:
    CLUSTER = 'cluster'
    DIVISION = 'division'
    MACRO = 'macro'
    RETAIL_CHAIN = 'retail_chain'
    TERRITORY = 'territory'

    ITEMS = [
        CLUSTER,
        DIVISION,
        MACRO,
        RETAIL_CHAIN,
        TERRITORY
    ]

    CHOICES = (
        (CLUSTER, 'кластеры в ТС5 и регионы в ТСХ'),
        (DIVISION, 'группа кластеров в ТС5 и дивизион в ТСХ'),
        (MACRO, 'макрорегионы'),
        (RETAIL_CHAIN, 'торговая сеть'),
        (TERRITORY, 'территория'),
    )


class MDMNodesRequestSerializer(serializers.Serializer):
    """
    Фильтры для запроса структур из MDM
    """
    retail_chain = serializers.ChoiceField(
        label='Торговая сеть', choices=MDMNodesRetailChain.CHOICES, allow_null=True, required=False)
    node_type = serializers.ChoiceField(
        label='Тип объекта', choices=MDMNodesType.CHOICES)
    active_only = serializers.ChoiceField(
        label='Только открытые', choices=TrueFalseChoices.CHOICES, default=TrueFalseChoices.FALSE)

    def run_validation(self, *args, **kwargs):
        validated_data = super().run_validation(*args, **kwargs)
        if not validated_data['retail_chain']:
            validated_data.pop('retail_chain')
        if not settings.MDM_NODES_SERVER:
            raise ValidationError({
                api_settings.NON_FIELD_ERRORS_KEY: 'Не указан адрес сервера: MDM_NODES_SERVER'
            }, code='invalid')
        return validated_data


class MDMWerksRequestSerializer(serializers.Serializer):
    """
    Фильтры для запроса магазинов из MDM
    """
    date_from = serializers.DateTimeField(label='От')
    date_to = serializers.DateTimeField(label='До')

    def run_validation(self, *args, **kwargs):
        validated_data = super().run_validation(*args, **kwargs)
        if 'date_to' in validated_data and validated_data['date_to'] <= validated_data['date_from']:
            raise ValidationError(dict(date_to='"До" должно быть позже "От"'), code='invalid')
        return validated_data


class DistributionChannelsRequestSerializer(serializers.Serializer):
    """
    Фильтры для запроса каналов сбыта из MDM
    """
    date_from = serializers.DateTimeField(label='От')
    date_to = serializers.DateTimeField(label='До', required=False)

    def run_validation(self, *args, **kwargs):
        validated_data = super().run_validation(*args, **kwargs)
        if 'date_to' in validated_data and validated_data['date_to'] <= validated_data['date_from']:
            raise ValidationError(dict(date_to='"До" должно быть позже "От"'), code='invalid')
        return validated_data


class LeaderBaseSerializer(serializers.Serializer):
    """
    Общие поля когдого руководителя
    """
    tn = serializers.CharField()
    fio = serializers.CharField()
    role = serializers.CharField()
    stell_code = serializers.CharField()
    stell_text = serializers.CharField()
    employ_percent = serializers.CharField()
    main_tn = serializers.CharField()
    email = serializers.CharField()
    phone = serializers.CharField()
    gender = serializers.CharField()
    user_login = serializers.CharField()
    operation_type = serializers.CharField()
    send_code = serializers.CharField()


class TSLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель торговой сети
    """
    ts_code = serializers.CharField()
    ts_portal_code = serializers.CharField()


class TerritoryLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель территории
    """
    territory_code = serializers.CharField()


class MacroLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель макро региона
    """
    macro_code = serializers.CharField()


class DivisionLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель дивизиона
    """
    div_code = serializers.CharField()
    div_portal_code = serializers.CharField()


class ClusterLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель кластера
    """
    cl_code = serializers.CharField()
    cl_portal_code = serializers.CharField()


class WerkLeaderSerializer(LeaderBaseSerializer):
    """
    Руководитель магазина
    """
    cfo_code = serializers.CharField()
    cfo_portal_code = serializers.CharField()
    spv_type = serializers.CharField()


class ControlLeaderSerializer(serializers.Serializer):
    send_code = serializers.CharField()
    mtype = serializers.CharField()
    datatype = serializers.CharField()
    line = serializers.CharField()
    crdate = serializers.CharField()
    crtime = serializers.CharField()


class StreamSerializer(serializers.Serializer):
    send_code = serializers.CharField()


class RunLeaderSerializer(serializers.Serializer):
    send_code = serializers.CharField(label='Код выгрузки')


class GetPersDataSerializer(serializers.Serializer):
    URL = f'{settings.MS_SERVER}/api/get_pers_data_ideal_store'
    BASIC_AUTH = requests.auth.HTTPBasicAuth(settings.MS_USER, settings.MS_PASSWORD)

    reg_dt = serializers.DateTimeField()


class FixSerializer(serializers.Serializer):
    type_fix = serializers.ChoiceField(label='Тип фикса', choices=FixType.CHOICES)


class ArticleListIntegrationSerializer(ArticleDetailSerializer):
    class Meta:
        model = Article
        fields = (
            'id',
            'title',
            'type',
            'content_html',
            'status',
            'get_status_display',
            'access',
            'distribution_channel_codes',

            'author',
            'change_last_user',
            'controller',
            'date_check',

            'experts',
            'functions',
            'categories',
            'attachments',
            'enterprise_struct',
            'postgroup',

            'create_dt',
            'change_dt',

            'courses',
            'questions',
            'is_director_encyclopedia',
            'is_salesman_encyclopedia',
            'first_category_id',
            'is_secret',
            'unpublished_changes',
        )
