from django.core.management.base import BaseCommand
from progress.bar import ChargingBar

from sap_hr.models import Post, EnterpriseStructure, Store, Leader, LeaderType
from users.choices import UserEnterpriseStructType
from users.models import User, UserEnterpriseStruct


class Command(BaseCommand):
    help = (
        'Установка значения для региональных руководителей'
        ' на основе данных по магазинам.'
    )

    def handle(self, *args, **options):
        bar = ChargingBar('Progress')

        # Устанавливаем значения для лидеров
        self.stdout.write(self.style.SUCCESS('Setting values for -dir@x5.ru leaders'))

        users = User.objects.filter(email__icontains='-dir@x5.ru')
        post = Post.objects.get_regional_director_post()

        leader_for_update = []
        user_for_update = []
        targets_list_for_create = []

        for user in bar.iter(users):
            leader = user.leader
            store = Store.objects.filter(store_email__icontains=user.email).first()
            if not store:
                continue
            fio = store.store_name
            if leader is not None:
                leader.post = post
                leader.fio = fio
                leader.stell_code = post.code
                leader.stell_text = post.name
                leader.leader_type = LeaderType.WERK
                leader_for_update.append(leader)
            user.fio = fio
            user_for_update.append(user)
            enterprise_struct = EnterpriseStructure.objects.filter(sap_code__iexact=store.store_code).first()
            if not enterprise_struct:
                continue
            targets_list_for_create.append(UserEnterpriseStruct(
                user_id=user.id,
                enterprise_struct=enterprise_struct,
                type=UserEnterpriseStructType.TARGET
            ))

        User.objects.bulk_update(user_for_update, ['fio'], batch_size=10000)
        Leader.objects.bulk_update(
            leader_for_update,
            ['fio', 'post', 'leader_type', 'stell_code', 'stell_text'],
            batch_size=10000)
        UserEnterpriseStruct.objects.bulk_create(targets_list_for_create, batch_size=10000, ignore_conflicts=True)

        self.stdout.write(self.style.SUCCESS(f'Users was updated: {len(user_for_update)}'))
        self.stdout.write(self.style.SUCCESS(f'Leader was updated: {len(leader_for_update)}'))
        self.stdout.write(self.style.SUCCESS(f'Targets was created: {len(targets_list_for_create)}'))

        user_for_update = []
        for user in bar.iter(users):
            user.set_subscribe_from_postgroup(save=False)
            user_for_update.append(user)

        User.objects.bulk_update(
            user_for_update,
            ['edit_subscribe_info_message', 'subscribe_info_message'],
            batch_size=10000)

        self.stdout.write(self.style.SUCCESS(f'Users was updated default values: {len(user_for_update)}'))
