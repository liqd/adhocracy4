from django.conf import settings
from django.urls import reverse

from adhocracy4 import emails as a4_emails

from . import services
from .models import get_event_description


class RegistrationEmail(a4_emails.Email):
    """Base class for all event registration emails.

    The receiver is a plain email address, as participants do not need an
    account to register for an event.
    """

    def get_receivers(self):
        return [self.object.email]

    def absolute_url(self, path):
        return "{}{}".format(self.get_host(), path)

    def get_privacy_policy_url(self):
        path = getattr(settings, "A4_PRIVACY_POLICY_PATH", "/datenschutz/")
        return self.absolute_url(path)

    def get_event_url(self):
        module = self.object.module
        return self.absolute_url(module.get_detail_url)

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
        registration = self.object
        module = registration.module
        context.update(
            {
                "registration": registration,
                "event": module,
                "event_title": module.name,
                "event_start": services.event_start(module),
                "event_description": get_event_description(module),
                "event_url": self.get_event_url(),
                "confirm_url": self.get_confirm_url(),
                "cancel_url": self.get_cancel_url(),
                "privacy_policy_url": self.get_privacy_policy_url(),
            }
        )
        return context


class RegistrationRequestEmail(RegistrationEmail):
    template_name = "a4registrations/emails/registration_request"


class RegistrationConfirmedEmail(RegistrationEmail):
    template_name = "a4registrations/emails/registration_confirmed"


class RegistrationCancelledEmail(RegistrationEmail):
    template_name = "a4registrations/emails/registration_cancelled"
