from django.apps import AppConfig


class MediaryDoubanConfig(AppConfig):
    """Douban ratings and Chinese titles (Mediary fork)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "mediary_douban"
    verbose_name = "Mediary Douban"
