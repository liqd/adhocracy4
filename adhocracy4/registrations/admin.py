from django.contrib import admin

from . import models


@admin.register(models.EventSettings)
class EventSettingsAdmin(admin.ModelAdmin):
    list_display = ("module", "registration_enabled", "max_participants")
    list_filter = ("registration_enabled",)
    search_fields = ("module__name",)


@admin.register(models.EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "module", "status", "confirmed_at")
    list_filter = ("status",)
    search_fields = ("name", "email", "module__name")
    readonly_fields = ("confirm_token", "cancel_token", "created", "modified")
