import secrets
from datetime import timedelta

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from adhocracy4.models import base
from adhocracy4.modules import models as module_models

TOKEN_LIFETIME = timedelta(hours=72)


def generate_token():
    """Return a random token suitable for use in a URL."""
    return secrets.token_urlsafe(32)


def default_token_expiry():
    return timezone.now() + TOKEN_LIFETIME


class EventSettings(models.Model):
    """Registration settings of an event module.

    The settings are kept apart from the event content so that they can be
    managed independently and are available for every kind of event module.
    """

    module = models.OneToOneField(
        module_models.Module,
        on_delete=models.CASCADE,
        related_name="event_settings",
    )
    registration_enabled = models.BooleanField(
        default=False,
        verbose_name=_("Registration for the event"),
        help_text=_(
            "If enabled, participants can register for the event. "
            "Existing registrations are kept if the registration is disabled."
        ),
    )
    max_participants = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=_("Maximum number of participants"),
        help_text=_(
            "Leave empty for an unlimited number of participants. "
            "Lowering the limit below the current number of registrations "
            "does not remove anybody, but no new registrations are accepted."
        ),
    )

    def __str__(self):
        return "Event settings for {}".format(self.module)

    def confirmed_count(self):
        return self.module.event_registrations.confirmed().count()

    def places_left(self):
        """Return the number of free places or None if unlimited."""
        if self.max_participants is None:
            return None
        return max(self.max_participants - self.confirmed_count(), 0)

    def is_full(self):
        return (
            self.max_participants is not None
            and self.confirmed_count() >= self.max_participants
        )


class EventChange(base.TimeStampedModel):
    """A pending change notification for an event.

    Changes are collected for a short period of time and sent as one email, so
    that an initiator changing several values in a row does not create one
    email per value.
    """

    module = models.OneToOneField(
        module_models.Module,
        on_delete=models.CASCADE,
        related_name="pending_event_change",
    )
    changes = models.JSONField(default=list, encoder=DjangoJSONEncoder)
    due_at = models.DateTimeField(verbose_name=_("Send at"))

    def __str__(self):
        return "Pending event change for {}".format(self.module)


class EventRegistrationQuerySet(models.QuerySet):
    def pending(self):
        return self.filter(status=EventRegistration.PENDING)

    def confirmed(self):
        return self.filter(status=EventRegistration.CONFIRMED)

    def cancelled(self):
        return self.filter(status=EventRegistration.CANCELLED)

    def active(self):
        return self.filter(
            status__in=[EventRegistration.PENDING, EventRegistration.CONFIRMED]
        )

    def expired(self, now=None):
        now = now or timezone.now()
        return self.pending().filter(token_expires_at__lt=now)


class EventRegistration(base.GeneratedContentModel):
    """A single registration for an event.

    There is exactly one registration per event and email address. The
    registration is created as ``pending`` and only counts as a participant
    once the double opt-in was confirmed.
    """

    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

    STATUS_CHOICES = (
        (PENDING, _("Pending")),
        (CONFIRMED, _("Confirmed")),
        (CANCELLED, _("Cancelled")),
    )

    module = models.ForeignKey(
        module_models.Module,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    name = models.CharField(max_length=120, verbose_name=_("Name"))
    email = models.EmailField(verbose_name=_("Email address"))
    site_url = models.URLField(
        blank=True,
        default="",
        verbose_name=_("Site URL"),
        help_text=_(
            "Base URL of the site the registration was made on. "
            "Used for the links in the registration emails."
        ),
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=PENDING,
        verbose_name=_("Status"),
    )
    confirm_token = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        default=generate_token,
        editable=False,
    )
    cancel_token = models.CharField(
        max_length=64,
        unique=True,
        default=generate_token,
        editable=False,
    )
    token_expires_at = models.DateTimeField(
        default=default_token_expiry,
        verbose_name=_("Confirmation link expires at"),
    )
    confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name=_("Confirmed at")
    )
    cancelled_at = models.DateTimeField(
        null=True, blank=True, verbose_name=_("Cancelled at")
    )
    consent_at = models.DateTimeField(
        null=True, blank=True, verbose_name=_("Consent given at")
    )
    reminder_sent_at = models.DateTimeField(
        null=True, blank=True, verbose_name=_("Reminder sent at")
    )

    objects = EventRegistrationQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                "module",
                name="a4registrations_unique_email_per_event",
            )
        ]
        ordering = ["created", "id"]

    def __str__(self):
        return "{} <{}> for {}".format(self.name, self.email, self.module)

    def save(self, *args, **kwargs):
        if not self.token_expires_at:
            self.token_expires_at = timezone.now() + TOKEN_LIFETIME
        super().save(*args, **kwargs)

    def is_pending(self):
        return self.status == self.PENDING

    def is_confirmed(self):
        return self.status == self.CONFIRMED

    def is_cancelled(self):
        return self.status == self.CANCELLED

    def is_expired(self, now=None):
        now = now or timezone.now()
        return self.is_pending() and self.token_expires_at < now

    def confirm(self):
        """Mark the registration as confirmed.

        The confirm token is invalidated so the confirmation link only works
        once.
        """
        self.status = self.CONFIRMED
        self.confirmed_at = timezone.now()
        self.cancelled_at = None
        self.confirm_token = None
        self.save()

    def cancel(self):
        self.status = self.CANCELLED
        self.cancelled_at = timezone.now()
        self.confirm_token = None
        self.save()


def get_event_description(module):
    """Return a plain text description of the event for emails and exports.

    Projects may configure a callable in ``A4_EVENT_DESCRIPTION_RESOLVER`` to
    provide a platform specific description (e.g. a rich text field living in
    a separate event model).
    """
    resolver = getattr(settings, "A4_EVENT_DESCRIPTION_RESOLVER", None)
    if resolver:
        from django.utils.module_loading import import_string

        return import_string(resolver)(module)
    return module.description or ""
