from django.db import models
from rest_framework.exceptions import PermissionDenied
from treebeard.mp_tree import MP_Node, MP_NodeQuerySet

from dictionaries.choices import CategoryUserType
from temp_storage.models import S3File
from utils.models import DateModelMixin, CreateModelMixin


class CategoryQuerySet(MP_NodeQuerySet):
    """QuerySet for Category model."""

    def make_sort(self, sort_list):
        qs = self.filter(id__in=sort_list).order_by('sort_order')
        previous = None
        for item in qs:
            if not previous:
                previous = item
            item.move(previous, 'last-sibling')


class CategoryManager(models.Manager):
    """Manager for Category model."""

    def get_queryset(self):
        """Sets the custom queryset as the default."""
        return super().get_queryset().order_by('path')


class Category(DateModelMixin, MP_Node):
    """
    Модель: Категории
    """
    create_dt = models.DateTimeField('Создание записи', auto_now_add=True)
    name = models.CharField('Название', max_length=150)
    node_order_by = []
    sort_order = models.IntegerField('Сортировка', default=0)

    author = models.ForeignKey('users.User', verbose_name='Автор создания', related_name='categories', on_delete=models.PROTECT)
    change_last_user = models.ForeignKey(
        'users.User', verbose_name='Автор изменения', related_name='change_categories',
        on_delete=models.PROTECT, blank=True, null=True
    )
    objects = CategoryManager.from_queryset(CategoryQuerySet)()

    def __str__(self):
        return f'Категория: {self.name}'

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'

    def update_category_users(self, category_users, user_type, author):
        if category_users is None:
            return

        result = []
        for category_user in category_users:
            obj, _ = CategoryUser.objects.get_or_create(
                category=self,
                user=category_user,
                type=user_type,
                defaults=dict(author=author)
            )
            result.append(obj)

        CategoryUser.objects.filter(
            category=self,
            type=user_type
        ).exclude(
            user_id__in=[x.user_id for x in result]
        ).delete()

        return result

    @property
    def active_category_articles(self):
        return self.category_articles.filter(
            article__is_delete=False
        )

    @property
    def active_info_messages(self):
        return self.info_messages.filter(is_delete=False)


class CategoryUser(CreateModelMixin, models.Model):
    category = models.ForeignKey(Category, verbose_name='Категория', related_name='category_users', on_delete=models.CASCADE)
    user = models.ForeignKey('users.User', verbose_name='Пользователь', related_name='user_categories', on_delete=models.CASCADE)
    author = models.ForeignKey('users.User', verbose_name='Автор записи', related_name='author_user_categories', on_delete=models.CASCADE)
    type = models.CharField('Тип', max_length=15, choices=CategoryUserType.CHOICES)

    class Meta:
        unique_together = ('category', 'user', 'type')
        verbose_name = 'Пользователь категории'
        verbose_name_plural = 'Пользователи категорий'

    @classmethod
    def check_admin_all_categories(cls, category_ids, user):
        """
        Администратор всех категорий статьи
        """
        if user.is_role_admin_or_super_admin():
            return
        category_admin_count = cls.objects.filter(
            category_id__in=category_ids,
            user=user,
            type=CategoryUserType.ADMIN,
        ).count()
        if len(category_ids) != category_admin_count:
            raise PermissionDenied('Пользователь не является администратором одной или нескольких категорий')

    @classmethod
    def is_admin_any_categories(cls, category_ids, user) -> bool:
        """
        Администратор одной или нескольких категорий статьи
        """
        return cls.objects.filter(
            category_id__in=category_ids,
            user=user,
            type=CategoryUserType.ADMIN,
        ).exists()


class Function(models.Model):
    """
    Модель: Функции
    """
    name = models.CharField('Название', max_length=30, unique=True)
    file = models.ForeignKey(S3File, verbose_name='Иконка', related_name='functions', blank=True, null=True, on_delete=models.SET_NULL)

    class Meta:
        verbose_name = 'Функция'
        verbose_name_plural = 'Функции'
        ordering = ('name', )

    def __str__(self):
        return self.name


class FunctionUser(models.Model):
    function = models.ForeignKey(Function, verbose_name='Функция', related_name='function_users', on_delete=models.CASCADE)
    user = models.ForeignKey('users.User', verbose_name='Пользователь', related_name='user_functions', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Пользователь функции'
        verbose_name_plural = 'Пользователи функций'
        unique_together = ('function', 'user')


class CommonASUZDictionaryQuerySet(models.QuerySet):

    def active(self, flag=True):
        return self.filter(is_active=flag)


class CommonASUZDictionary(DateModelMixin, models.Model):
    """Справочник АСУЗ."""
    code = models.CharField('Код значения в АСУЗ', max_length=30, unique=True, db_index=True)
    value = models.CharField('Значение', max_length=250)
    is_active = models.BooleanField('Активен', default=True)

    objects = CommonASUZDictionaryQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ['code']

    def __str__(self):
        return f"{self.code}: {self.value}"


class AsuzStatus(CommonASUZDictionary):
    """Справочник статусов АСУЗ."""
    class Meta(CommonASUZDictionary.Meta):
        verbose_name = 'АСУЗ Статус'
        verbose_name_plural = 'АСУЗ Статусы'


class AsuzRole(CommonASUZDictionary):
    """Справочник ролей АСУЗ."""
    class Meta(CommonASUZDictionary.Meta):
        verbose_name = 'АСУЗ Роль'
        verbose_name_plural = 'АСУЗ Роли'


class AsuzDeviationTypes(CommonASUZDictionary):
    """Справочник девиаций АСУЗ."""
    class Meta(CommonASUZDictionary.Meta):
        verbose_name = 'АСУЗ Девиация'
        verbose_name_plural = 'АСУЗ Девиации'


class GeographyQuerySet(models.QuerySet):

    def active(self, flag=True):
        return self.filter(is_active=flag)

    def sync_im_counts(self):
        for_update = []
        for geo in self:
            geo.count_im = geo.set_count_im()
            for_update.append(geo)
        Geography.objects.bulk_update(for_update, ['count_im'])


class Geography(DateModelMixin, models.Model):
    is_active = models.BooleanField('Активность', default=False)
    key = models.CharField('Код', max_length=50, unique=True)
    name = models.CharField('Наименование', max_length=70)
    short_name = models.CharField('Краткое наименование', max_length=70)
    count_im = models.SmallIntegerField('Счетчик ИП', blank=True, default=0)

    objects = GeographyQuerySet.as_manager()

    class Meta:
        verbose_name = 'Географическое наименование'
        verbose_name_plural = 'Географические наименования'

    def __str__(self):
        return f"{self.id}_{self.name}"

    def up_count(self):
        self.count_im += 1
        self.save()
        return self.count_im

    def set_count_im(self):
        self.count_im = self.infomessage_set.not_draft_number().count()
        return self.count_im
