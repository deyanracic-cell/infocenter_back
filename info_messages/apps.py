from django.apps import AppConfig


class InfoMessagesConfig(AppConfig):
    name = 'info_messages'
    verbose_name = 'Информационные письма'

    def ready(self):
        import info_messages.signals  # noqa
