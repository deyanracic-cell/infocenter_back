from django.core.management.base import BaseCommand, CommandError
from sap_hr.models import PostGroup, Post
from users.models import User
from progress.bar import ChargingBar


class Command(BaseCommand):
    help = 'Установка значение по умолчанию для Групп должностей'

    def handle(self, *args, **options):
        values_dict = {
            "Линейный персонал магазина": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": False,
                "edit_subscribe_info_message": False,
            },
            "Администрация магазина": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": False,
                "edit_subscribe_info_message": False,
            },
            "Администрация кластера": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": True,
                "edit_subscribe_info_message": False,
            },
            "ДД": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": True,
                "edit_subscribe_info_message": True,
            },
            "ДМР": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": True,
                "edit_subscribe_info_message": True,
            },
            "ИД": {
                "is_default_postgroup_for_post": False,
                "default_subscribe_info_message": True,
                "edit_subscribe_info_message": True,
            },
            "Сотрудник офиса": {
                "is_default_postgroup_for_post": True,
                "default_subscribe_info_message": False,
                "edit_subscribe_info_message": True,
            },
        }
        bar = ChargingBar('Progress')

        # Устанавливаем значения для групп должностей
        self.stdout.write(self.style.SUCCESS('Setting values for job groups'))

        for key, value in bar.iter(values_dict.items()):
            try:
                post_group = PostGroup.objects.get(name=key)
            except PostGroup.DoesNotExist:
                raise CommandError('PostGroup "%s" does not exist' % key)
            else:
                [post_group.__setattr__(k, v) for k, v in value.items()]
                post_group.save()

        # Устанавливаем группу по умолчанию для должностей с отсутствующими группами
        self.stdout.write(self.style.SUCCESS('Set the default group for positions with missing groups'))

        posts = Post.objects.filter(staff_group__isnull=True)
        posts_for_update = []

        for post in bar.iter(posts):
            post.staff_group = PostGroup.objects.get_default_postgroup()
            posts_for_update.append(post)
        Post.objects.bulk_update(posts_for_update, ['staff_group'])
        self.stdout.write(self.style.SUCCESS(f'There are {len(posts_for_update)} posts was updated successfully'))

        # Устанавливаем значения флагов для пользователей на основе групп должностей
        self.stdout.write(self.style.SUCCESS('Set flag values for users based on post groups'))

        users = User.objects.filter(leader__post__staff_group__isnull=False)
        users.set_subscribe_from_postgroup()

        self.stdout.write(
            self.style.SUCCESS(f'There are {len(users.count())} users was updated successfully')
        )

        default_post_group = PostGroup.objects.get_default_postgroup()
        self.stdout.write(
            self.style.SUCCESS('Default postgroup "%s"' % default_post_group.name)
        )
