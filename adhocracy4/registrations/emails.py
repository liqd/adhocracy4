from django.conf import settings
from django.urls import reverse
from django.utils import formats
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _

from adhocracy4 import emails as a4_emails
from adhocracy4.emails.mixins import SyncEmailMixin

from . import services
from .models import get_event_description


class EventEmailMixin:
    """Shared context for emails about an event.

    ``self.object`` may be an ``EventRegistration``, an ``EventChange`` or a
    module. All of them either have a ``module`` attribute or are a module.
    """

    def get_event_module(self):
        return getattr(self.object, "module", self.object)

    def absolute_url(self, path):
        return "{}{}".format(self.get_host(), path)

    def get_host(self):
        site_url = getattr(self.object, "site_url", "") or getattr(
            self, "_site_url", ""
        )
        if site_url:
            return site_url.rstrip("/")
        return super().get_host()

    def remember_site_url(self, receivers):
        self._site_url = next(
            (
                getattr(receiver, "site_url", "")
                for receiver in receivers
                if getattr(receiver, "site_url", "")
            ),
            "",
        )
        return receivers

    def get_privacy_policy_url(self):
        path = getattr(settings, "A4_PRIVACY_POLICY_PATH", "")
        return self.absolute_url(path) if path else ""

    def get_event_url(self):
        if "event_path" in self.kwargs:
            return self.absolute_url(self.kwargs["event_path"])
        return self.absolute_url(self.get_event_module().get_absolute_url())

    def get_project_url(self):
        if "project_path" in self.kwargs:
            return self.absolute_url(self.kwargs["project_path"])
        return self.absolute_url(self.get_event_module().project.get_absolute_url())

    def get_event_start(self):
        if "event_start" in self.kwargs:
            return self.kwargs["event_start"]
        return services.event_start(self.get_event_module())

    def get_description(self):
        if "event_description" in self.kwargs:
            return self.kwargs["event_description"]
        return get_event_description(self.get_event_module())

    def get_context(self):
        context = super().get_context()
        module = self.get_event_module()
        context.update(
            {
                "event": module,
                "event_title": module.name,
                "event_start": self.get_event_start(),
                "event_description": self.get_description(),
                "event_url": self.get_event_url(),
                "project_url": self.get_project_url(),
                "privacy_policy_url": self.get_privacy_policy_url(),
            }
        )
        return context


class RegistrationEmail(EventEmailMixin, a4_emails.Email):
    """Base class for emails sent to a single registration."""

    def get_receivers(self):
        return [self.object.email]

    def get_confirm_url(self):
        if not self.object.confirm_token:
            return ""
        return self.absolute_url(
            reverse(
                "a4registrations:confirm",
                kwargs={"token": self.object.confirm_token},
            )
        )

    def get_cancel_url(self):
        return self.absolute_url(
            reverse(
                "a4registrations:cancel",
                kwargs={"token": self.object.cancel_token},
            )
        )

    def get_context(self):
        context = super().get_context()
        context.update(
            {
                "registration": self.object,
                "confirm_url": self.get_confirm_url(),
                "cancel_url": self.get_cancel_url(),
            }
        )
        return context


# Transactional registration emails are sent synchronously so the double
# opt-in does not depend on a running Celery worker.
class RegistrationRequestEmail(SyncEmailMixin, RegistrationEmail):
    template_name = "a4registrations/emails/registration_request"


class RegistrationConfirmedEmail(SyncEmailMixin, RegistrationEmail):
    template_name = "a4registrations/emails/registration_confirmed"


class RegistrationCancelledEmail(SyncEmailMixin, RegistrationEmail):
    template_name = "a4registrations/emails/registration_cancelled"


class RegistrationReminderEmail(RegistrationEmail):
    template_name = "a4registrations/emails/registration_reminder"


class EventChangedEmail(EventEmailMixin, a4_emails.Email):
    """Notification about changed event data.

    One email is sent to all confirmed registrations of the event. The
    receiver is the registration, so the cancellation link can be personal.
    """

    template_name = "a4registrations/emails/event_changed"

    CHANGE_LABELS = {
        "event_date": _("Date and time"),
        "event_place": _("Place"),
    }

    def get_receivers(self):
        if "receivers" in self.kwargs:
            receivers = list(self.kwargs["receivers"])
        else:
            receivers = list(self.get_event_module().event_registrations.confirmed())
        return self.remember_site_url(receivers)

    def get_label(self, field):
        return str(self.CHANGE_LABELS.get(field, field))

    def format_value(self, value):
        if isinstance(value, str):
            parsed = parse_datetime(value)
            if parsed is not None:
                if timezone.is_naive(parsed):
                    parsed = timezone.make_aware(
                        parsed, timezone.get_current_timezone()
                    )
                return formats.date_format(
                    timezone.localtime(parsed), "SHORT_DATETIME_FORMAT"
                )
        if value is None or value == "":
            return "–"
        return value

    def get_context(self):
        context = super().get_context()
        context["changes"] = [
            {
                "label": self.get_label(change["field"]),
                "old": self.format_value(change["old"]),
                "new": self.format_value(change["new"]),
            }
            for change in self.object.changes
        ]
        return context


class EventCancelledEmail(SyncEmailMixin, EventEmailMixin, a4_emails.Email):
    """Notification that an event was cancelled or deleted.

    This email is sent synchronously, as it is triggered while the event is
    deleted and the registrations are removed by the cascade.
    """

    template_name = "a4registrations/emails/event_cancelled"

    def get_receivers(self):
        if "receivers" in self.kwargs:
            receivers = list(self.kwargs["receivers"])
        else:
            receivers = list(self.get_event_module().event_registrations.confirmed())
        return self.remember_site_url(receivers)
