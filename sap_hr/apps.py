from django.apps import AppConfig


class SapHrConfig(AppConfig):
    name = 'sap_hr'
    verbose_name = 'SAP HR'

    def ready(self):
        import sap_hr.signals  # noqa
