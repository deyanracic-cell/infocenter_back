from django.core.management.base import BaseCommand
from progress.bar import ChargingBar

from articles.models import New
from dictionaries.models import Geography
from info_messages.models import InfoMessage
from utils.choices import GeographyChoices


class OldGeography:
    """
        Старые значения
    """
    TC5 = 'tc5'
    TC5_AP = 'tc5_ap'
    TER_CENTRE = 'ter_centre'
    TER_CENTRE_AP = 'ter_centre_ap'
    MR_MOSCOW = 'mr_moscow'
    MR_MOSCOW_REGION = 'mr_moscow_region'
    MR_CENTRE_NORTH = 'mr_centre_north'
    MR_CENTRE_SOUTH = 'mr_centre_south'
    TER_NORTH_WEST = 'ter_north_west'
    TER_NORTH_WEST_AP = 'ter_north_west_ap'
    MR_NORTH_WEST_NORTH = 'mr_north_west_north'
    MR_NORTH_WEST_CENTRE = 'mr_north_west_centre'
    MR_NORTH_WEST_SOUTH = 'mr_north_west_south'
    TER_SOUTH = 'ter_south'
    TER_SOUTH_AP = 'ter_south_ap'
    MR_ROSTOV = 'mr_rostov'
    MR_SAMARA = 'mr_samara'
    MR_NORTH_CAUCASUS = 'mr_north_caucasus'
    MR_CENTRAL_BLACK_EARTH = 'mr_central_black_earth'
    TER_EAST = 'ter_east'
    TER_EAST_AP = 'ter_east_ap'
    MR_EASTERN_SIBERIA = 'mr_eastern_siberia'
    MR_WESTERN_SIBERIA = 'mr_western_siberia'
    TER_VOLGA = 'ter_volga'
    TER_VOLGA_AP = 'ter_volga_ap'
    MR_YEKATERINBURG = 'mr_yekaterinburg'
    MR_KAZAN = 'mr_kazan'
    MR_NIZHNY_NOVGOROD = 'mr_nizhny_novgorod'
    MR_UFA = 'mr_ufa'
    MR_PERMIAN = 'mr_permian'

    MR_VOLGA = 'mr_volga'
    MR_VOLGA_NORTH = 'mr_volga_north'
    MR_CENTRE = 'mr_centre'
    MR_SOUTH = 'mr_south'
    MR_URAL = 'mr_ural'
    MR_SOUTH_URAL = 'mr_south_ural'
    MR_SIBERIA = 'mr_siberia'
    MR_NORTH_WEST = 'mr_north_west'
    ADDRESS_PROGRAM = 'address_program'

    ITEMS = [
        TC5,
        TC5_AP,
        TER_CENTRE,
        TER_CENTRE_AP,
        MR_MOSCOW,
        MR_MOSCOW_REGION,
        MR_CENTRE_NORTH,
        MR_CENTRE_SOUTH,
        TER_NORTH_WEST,
        TER_NORTH_WEST_AP,
        MR_NORTH_WEST_NORTH,
        MR_NORTH_WEST_CENTRE,
        MR_NORTH_WEST_SOUTH,
        TER_SOUTH,
        TER_SOUTH_AP,
        MR_ROSTOV,
        MR_SAMARA,
        MR_NORTH_CAUCASUS,
        MR_CENTRAL_BLACK_EARTH,
        TER_EAST,
        TER_EAST_AP,
        MR_EASTERN_SIBERIA,
        MR_WESTERN_SIBERIA,
        TER_VOLGA,
        TER_VOLGA_AP,
        MR_YEKATERINBURG,
        MR_KAZAN,
        MR_NIZHNY_NOVGOROD,
        MR_UFA,
        MR_PERMIAN,

        MR_VOLGA,
        MR_VOLGA_NORTH,
        MR_CENTRE,
        MR_SOUTH,
        MR_URAL,
        MR_SOUTH_URAL,
        MR_SIBERIA,
        MR_NORTH_WEST,
        ADDRESS_PROGRAM,
    ]

    CHOICES = (
        (TC5, 'ТС5'),
        (TC5_AP, 'ТС5, адресная программа'),
        (TER_CENTRE, 'Территория Центр'),
        (TER_CENTRE_AP, 'Территория Центр, адресная программа'),
        (MR_MOSCOW, 'МР Москва'),
        (MR_MOSCOW_REGION, 'МР Московская область'),
        (MR_CENTRE_NORTH, 'МР Центр Север'),
        (MR_CENTRE_SOUTH, 'МР Центр Юг'),
        (TER_NORTH_WEST, 'Территория Северо-Запад'),
        (TER_NORTH_WEST_AP, 'Территория Северо-Запад, адресная программа'),
        (MR_NORTH_WEST_NORTH, 'МР Северо-Запад Север'),
        (MR_NORTH_WEST_CENTRE, 'МР Северо-Запад Центр'),
        (MR_NORTH_WEST_SOUTH, 'МР Северо-Запад Юг'),
        (TER_SOUTH, 'Территория Юг'),
        (TER_SOUTH_AP, 'Территория Юг, адресная программа'),
        (MR_ROSTOV, 'МР Ростов'),
        (MR_SAMARA, 'МР Самара'),
        (MR_NORTH_CAUCASUS, 'МР Северный Кавказ'),
        (MR_CENTRAL_BLACK_EARTH, 'МР Центрально-Черноземный'),
        (TER_EAST, 'Территория Восток'),
        (TER_EAST_AP, 'Территория Восток, адресная программа'),
        (MR_EASTERN_SIBERIA, 'МР Восточная Сибирь'),
        (MR_WESTERN_SIBERIA, 'МР Западная Сибирь'),
        (TER_VOLGA, 'Территория Волга'),
        (TER_VOLGA_AP, 'Территория Волга, адресная программа'),
        (MR_YEKATERINBURG, 'МР Екатеринбург'),
        (MR_KAZAN, 'МР Казань'),
        (MR_NIZHNY_NOVGOROD, 'МР Нижний Новгород'),
        (MR_UFA, 'МР Уфа'),
        (MR_PERMIAN, 'МР Пермь'),

        (TC5, 'ТС5'),
        (MR_MOSCOW, 'МР Москва'),
        (MR_VOLGA, 'МР Волга'),
        (MR_VOLGA_NORTH, 'МР Волга-Север'),
        (MR_CENTRE, 'МР Центр'),
        (MR_SOUTH, 'МР Юг'),
        (MR_NORTH_CAUCASUS, 'МР Северный Кавказ'),
        (MR_URAL, 'МР Урал'),
        (MR_SOUTH_URAL, 'МР Южно-Урал'),
        (MR_SIBERIA, 'МР Сибирь'),
        (MR_NORTH_WEST, 'МР Северо-Запад'),
        (ADDRESS_PROGRAM, 'Адресная программа'),
    )

    # Сокращенные наименования
    SHORT_NAMES = {
        TC5: 'ЦО',
        TC5_AP: 'ЦО-АДР',
        TER_CENTRE: 'ЦНТ',
        TER_CENTRE_AP: 'ЦНТ-АДР',
        MR_MOSCOW: 'ЦНТ-МСК',
        MR_MOSCOW_REGION: 'ЦНТ-МО',
        MR_CENTRE_NORTH: 'ЦНТ-СЕВ',
        MR_CENTRE_SOUTH: 'ЦНТ-ЮГ',
        TER_NORTH_WEST: 'СЗ',
        TER_NORTH_WEST_AP: 'СЗ-АДР',
        MR_NORTH_WEST_NORTH: 'СЗ-СЕВ',
        MR_NORTH_WEST_CENTRE: 'СЗ-ЦНТ',
        MR_NORTH_WEST_SOUTH: 'СЗ-ЮГ',
        TER_SOUTH: 'ЮГ',
        TER_SOUTH_AP: 'ЮГ-АДР',
        MR_ROSTOV: 'ЮГ-РСТ',
        MR_SAMARA: 'ЮГ-СМР',
        MR_NORTH_CAUCASUS: 'ЮГ-СК',
        MR_CENTRAL_BLACK_EARTH: 'ЮГ-ЦЧЗ',
        TER_EAST: 'ВСТ',
        TER_EAST_AP: 'ВСТ-АДР',
        MR_EASTERN_SIBERIA: 'ВСТ-ВСИ',
        MR_WESTERN_SIBERIA: 'ВСТ-ЗСИ',
        TER_VOLGA: 'ВЛГ',
        TER_VOLGA_AP: 'ВЛГ-АДР',
        MR_YEKATERINBURG: 'ВЛГ-ЕКТ',
        MR_KAZAN: 'ВЛГ-КЗН',
        MR_NIZHNY_NOVGOROD: 'ВЛГ-НН',
        MR_UFA: 'ВЛГ-УФА',
        MR_PERMIAN: 'ВЛГ-ПРМ',

        MR_VOLGA: 'МР Волга',
        MR_VOLGA_NORTH: 'МР Волга-Север',
        MR_CENTRE: 'МР Центр',
        MR_SOUTH: 'МР Юг',
        MR_URAL: 'МР Урал',
        MR_SOUTH_URAL: 'МР Южно-Урал',
        MR_SIBERIA: 'МР Сибирь',
        MR_NORTH_WEST: 'МР Северо-Запад',
        ADDRESS_PROGRAM: 'Адресная программа',

    }


class Command(BaseCommand):
    help = 'Заполнение справочников географических наименований'

    def create_geography(self, choices, is_active=True):
        bar = ChargingBar('Progress')
        self.stdout.write(self.style.NOTICE('Заполнение справочников географических наименований'))
        for_create = []
        existed_geography = list(Geography.objects.all().values_list('key', flat=True))
        for key, name in bar.iter(choices.CHOICES):
            if key not in existed_geography:
                for_create.append(
                    Geography(
                        is_active=is_active,
                        key=key,
                        name=name,
                        short_name=choices.SHORT_NAMES.get(key)
                    )
                )

        created = Geography.objects.bulk_create(for_create)
        self.stdout.write(self.style.SUCCESS(f'Создано {len(created)} географических наименований'))

    def handle(self, *args, **options):
        bar = ChargingBar('Progress')

        # создание справочников на основе choices
        self.create_geography(GeographyChoices)
        self.create_geography(OldGeography, is_active=False)

        self.stdout.write(self.style.NOTICE('Обработка инфо. писем'))

        info_messages = InfoMessage.objects.all()
        for info in bar.iter(info_messages):
            geo = Geography.objects.filter(key=info.to).first()
            if geo:
                info.geography = geo
                info.save()

        self.stdout.write(self.style.NOTICE('Обработка Новостей'))
        news = New.objects.all()
        for new in bar.iter(news):
            geo = Geography.objects.filter(key=new.old_geography).first()
            if geo:
                new.geography = geo
                new.save()

        # Устанавливаем значения для групп должностей
        self.stdout.write(self.style.SUCCESS('Процесс завершен!'))
