from django.apps import AppConfig


class Config(AppConfig):
    name = "adhocracy4.registrations"
    label = "a4registrations"

    def ready(self):
        from . import signals  # noqa: F401
