from datetime import timedelta

from celery import shared_task
from django.db.models import Max
from django.utils import timezone

from adhocracy4.modules.models import Module

from .models import EventRegistration

DEFAULT_RETENTION_DAYS = 30


@shared_task(name="cleanup_event_registrations")
def cleanup_event_registrations(retention_days=DEFAULT_RETENTION_DAYS):
    """Delete expired pending registrations and registration data of events
    that took place more than ``retention_days`` ago.
    """
    now = timezone.now()

    expired, _ = EventRegistration.objects.expired(now).delete()

    cutoff = now - timedelta(days=retention_days)
    ended_modules = Module.objects.annotate(last_end=Max("phase__end_date")).filter(
        last_end__lt=cutoff
    )
    past, _ = EventRegistration.objects.filter(module__in=ended_modules).delete()

    return expired + past
