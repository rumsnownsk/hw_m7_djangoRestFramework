from django.apps import AppConfig


class LmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "lms"

    def ready(self):  # ← Django вызывает это при старте
        import lms.signals  # noqa: F401  ← файл загружается, декораторы срабатывают


