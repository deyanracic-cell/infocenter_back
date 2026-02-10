import json
import re

from django.conf import settings
from django.db import models
from django_celery_beat.models import PeriodicTask, CrontabSchedule, cronexp
from django.utils.timezone import now as tz_now
"""
# ┌───────────── minute (0–59)
# │ ┌───────────── hour (0–23)
# │ │ ┌───────────── day of the month (1–31)
# │ │ │ ┌───────────── month (1–12)
# │ │ │ │ ┌───────────── day of the week (0–6) (Sunday to Saturday;
# │ │ │ │ │                                   7 is also Sunday on some systems)
# │ │ │ │ │
# │ │ │ │ │
# * * * * * <command to execute>
"""
CRONE_PATTERN = (
    r"(?P<minute>[^\s]+)\s(?P<hour>[^\s]+)\s(?P<day_of_month>[^\s]+)"
    r"\s(?P<month_of_year>[^\s]+)\s(?P<day_of_week>[^\s]+)"
)


class PeriodicInfoMessagesQuerySet(models.QuerySet):
    """Queryset for PeriodicInfoMessages model."""

    def annotate_related_info(self, *args, **kwargs):
        return self.annotate(
            about=models.F('info_message__about'),
        )

    def make(self,
             schedule_title,
             info_message,
             author, enabled,
             start_dt,
             end_dt,
             crontab):
        """
        Создание расписания для циклического письма.
        """
        regexp = re.compile(CRONE_PATTERN)
        crontab_kwargs = regexp.match(crontab).groupdict()
        schedule, _ = CrontabSchedule.objects.get_or_create(
            timezone=settings.TIME_ZONE, **crontab_kwargs
        )
        timestamp = tz_now().timestamp()
        if end_dt and end_dt.year > tz_now().year + 5:
            end_dt = None
        periodic_task = PeriodicTask.objects.create(
            name=f"{info_message.about}_{info_message.id}_{author.id}_{timestamp}",
            enabled=enabled,
            crontab=schedule,
            task='info_messages.tasks.create_based_on_another_im',
            kwargs=json.dumps({
                "info_id": info_message.id, "user_id": author.id
            }),
            start_time=start_dt,
            expires=end_dt
        )
        instance = PeriodicInfoMessages.objects.create(
            schedule_title=schedule_title,
            author=author,
            info_message=info_message,
            periodic_task=periodic_task
        )
        return instance


class PeriodicInfoMessages(models.Model):
    schedule_title = models.CharField('Наименование расписания', max_length=255, default='')
    author = models.ForeignKey('users.User', verbose_name='Пользователь', related_name='periodicals_im', on_delete=models.CASCADE)
    periodic_task = models.ForeignKey(PeriodicTask, verbose_name='Периодическая задача', related_name='periodicals_im', on_delete=models.CASCADE)
    info_message = models.ForeignKey('info_messages.InfoMessage', verbose_name='Письмо', on_delete=models.CASCADE)

    objects = PeriodicInfoMessagesQuerySet.as_manager()

    class Meta:
        verbose_name = 'Циклическое ИП'
        verbose_name_plural = 'Циклические ИП'

    def change_by_params(self, object_, item):
        change = False
        for name, value in item.items():
            if getattr(object_, name) != value:
                setattr(object_, name, value)
                change = True
        return change

    def change(self,
               schedule_title,
               info_message,
               author, enabled,
               start_dt,
               end_dt,
               crontab):

        regexp = re.compile(CRONE_PATTERN)
        crontab_kwargs = regexp.match(crontab).groupdict()
        schedule, _ = CrontabSchedule.objects.get_or_create(
            timezone=settings.TIME_ZONE, **crontab_kwargs
        )
        if end_dt and end_dt.year > tz_now().year + 5:
            end_dt = None
        fields_for_update = dict(
            enabled=enabled,
            crontab=schedule,
            task='info_messages.tasks.create_based_on_another_im',
            kwargs=json.dumps({
                "info_id": info_message.id, "user_id": author.id
            }),
            start_time=start_dt,
            expires=end_dt
        )

        periodic_task = self.periodic_task
        has_change = self.change_by_params(periodic_task, fields_for_update)
        if has_change:
            periodic_task.save()

        self.schedule_title = schedule_title
        self.author = author
        self.info_message = info_message
        self.periodic_task = periodic_task
        self.save()
        return self

    def get_str_schedule(self):
        crontab = self.periodic_task.crontab
        if crontab:
            return '{} {} {} {} {}'.format(
                cronexp(crontab.minute), cronexp(crontab.hour),
                cronexp(crontab.day_of_month), cronexp(crontab.month_of_year),
                cronexp(crontab.day_of_week),
            )
