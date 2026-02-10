from django.db import models
from utils.models import DateModelMixin
from django_jsonform.models.fields import ArrayField


class EmailMessagesLogQuerySet(models.QuerySet):

    def not_sending(self):
        return self.filter(send_status=False)

    def mark_as_sent(self):
        self.not_sending().update(send_status=True)


class EmailMessagesLog(DateModelMixin, models.Model):
    send_status = models.BooleanField(blank=True, default=False)
    emails_list = ArrayField(
        verbose_name='Адреса рассылки', base_field=models.CharField(max_length=150), blank=True, null=True)
    info_message = models.ForeignKey(
        'info_messages.InfoMessage', verbose_name='Письмо', on_delete=models.CASCADE)

    objects = EmailMessagesLogQuerySet.as_manager()

    class Meta:
        ordering = ('-create_dt', )
        verbose_name = 'Журнал рассылки на эл.почту'
        verbose_name_plural = 'Журнал рассылки на эл.почту'

    def mark_as_sent(self, save=False):
        self.send_status = True
        if save:
            self.save()
