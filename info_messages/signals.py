from django.db.models.signals import post_delete
from django.dispatch import receiver
from info_messages.models import InfoMessageTask


@receiver(post_delete, sender=InfoMessageTask)
def signal_task_delete(sender, instance, using, **kwargs):
    info_message = instance.info_message
    info_message.update_task_order_num()
