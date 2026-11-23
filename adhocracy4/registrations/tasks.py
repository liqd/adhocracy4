import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Max
from django.db.models import Min
from django.db.models import Q
from django.utils import timezone

from adhocracy4.modules.models import Module

from . import emails
from . import services
from .models import EventChange
from .models import EventRegistration

DEFAULT_RETENTION_DAYS = 30
DEFAULT_REMINDER_HOURS = 48

logger = logging.getLogger(__name__)


@shared_task(name="cleanup_event_registrations")
def cleanup_event_registrations(retention_days=DEFAULT_RETENTION_DAYS):
    """Delete expired pending registrations and registration data of events
    that took place more than ``retention_days`` ago.
    """
    now = timezone.now()

    expired, _ = EventRegistration.objects.expired(now).delete()

    cutoff = now - timedelta(days=retention_days)
    ended_modules = Module.objects.annotate(
        last_end=Max("phase__end_date"),
        first_start=Min("phase__start_date"),
    ).filter(Q(last_end__lt=cutoff) | Q(last_end__isnull=True, first_start__lt=cutoff))
    past, _ = EventRegistration.objects.filter(module__in=ended_modules).delete()

    return expired + past


@shared_task(name="send_registration_reminders")
def send_registration_reminders(hours=DEFAULT_REMINDER_HOURS):
    """Send a reminder to participants of events starting within ``hours``.

    Registrations confirmed less than ``hours`` before the event start are
    skipped, as the confirmation email is recent enough.
    """
    now = timezone.now()
    horizon = now + timedelta(hours=hours)
    modules = Module.objects.annotate(event_start=Min("phase__start_date")).filter(
        event_start__gt=now, event_start__lte=horizon
    )

    count = 0
    for module in modules:
        threshold = module.event_start - timedelta(hours=hours)
        registrations = module.event_registrations.confirmed().filter(
            reminder_sent_at__isnull=True,
            confirmed_at__lte=threshold,
        )
        for registration in registrations:
            emails.RegistrationReminderEmail.send(registration)
            registration.reminder_sent_at = now
            registration.save(update_fields=["reminder_sent_at"])
            count += 1
    return count


@shared_task(name="send_event_change_notifications")
def send_event_change_notifications():
    """Send collected change notifications for events.

    The pending change row is locked and removed before the emails are
    rendered, so changes recorded while the task is running create a new row
    and are not lost. Emails are sent synchronously, as they must not be
    scheduled for an already deleted change row.
    """
    now = timezone.now()
    count = 0
    change_ids = EventChange.objects.filter(due_at__lte=now).values_list(
        "id", flat=True
    )
    for change_id in list(change_ids):
        with transaction.atomic():
            change = (
                EventChange.objects.select_for_update()
                .select_related("module")
                .filter(pk=change_id)
                .first()
            )
            if not change:
                continue
            module = change.module
            start = services.event_start(module)
            receivers = list(module.event_registrations.confirmed())
            changes = change.changes
            change.delete()

        if (start and start <= now) or not receivers:
            continue

        try:
            emails.EventChangedEmail().dispatch(change, receivers=receivers)
            count += 1
        except Exception:
            logger.exception("Could not send change notification for %s", module)
            # Retry with the same changes, but do not touch newer changes.
            EventChange.objects.get_or_create(
                module=module,
                defaults={
                    "changes": changes,
                    "due_at": now + timedelta(minutes=5),
                },
            )
    return count
