from django.db.models.signals import post_delete
from django.dispatch import receiver

from periodicals.models import PeriodicInfoMessages


@receiver(post_delete, sender=PeriodicInfoMessages)
def auto_delete_periodic_task_with_item(sender, instance: PeriodicInfoMessages, **kwargs):
    instance.periodic_task.delete()
