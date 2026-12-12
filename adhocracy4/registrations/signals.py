import logging

from django.db import transaction
from django.db.models import signals
from django.dispatch import receiver

from adhocracy4.modules.models import Module

from . import emails
from . import services
from .models import get_event_description

logger = logging.getLogger(__name__)


@receiver(signals.pre_delete, sender=Module)
def send_event_cancelled_emails(sender, instance, **kwargs):
    """Inform confirmed participants when an event module is deleted.

    The receivers and all event data are captured before the cascade removes
    them, but the emails are sent after the transaction was committed so that
    a rollback does not inform participants about an event that still exists.
    """
    registrations = list(instance.event_registrations.confirmed())
    if not registrations:
        return

    event_start = services.event_start(instance)
    event_path = instance.get_absolute_url()
    project_path = instance.project.get_absolute_url()
    event_description = get_event_description(instance)

    def send_emails():
        try:
            emails.EventCancelledEmail.send(
                instance,
                receivers=registrations,
                event_start=event_start,
                event_path=event_path,
                project_path=project_path,
                event_description=event_description,
            )
        except Exception:
            logger.exception("Could not send cancellation emails for %s", instance)

    transaction.on_commit(send_emails)
