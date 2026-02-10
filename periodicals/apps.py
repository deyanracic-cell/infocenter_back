from django.apps import AppConfig


class PeriodicalsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'periodicals'
    verbose_name = 'Периодика'

    def ready(self):
        import periodicals.signals  # noqa
