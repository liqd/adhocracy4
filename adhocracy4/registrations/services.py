from datetime import timedelta

from django.db import IntegrityError
from django.db import transaction
from django.utils import timezone

from .models import TOKEN_LIFETIME
from .models import EventChange
from .models import EventRegistration
from .models import EventSettings
from .models import generate_token

CHANGE_NOTIFICATION_DELAY = timedelta(minutes=20)


class RegistrationError(Exception):
    """Base class for errors during event registration."""


class RegistrationClosedError(RegistrationError):
    """The event does not accept registrations (anymore)."""


class EventFullError(RegistrationError):
    """The event has no free places left."""


class AlreadyRegisteredError(RegistrationError):
    """The email address is already registered for this event."""


class InvalidTokenError(RegistrationError):
    """The token is unknown or has already been used."""


class ExpiredTokenError(RegistrationError):
    """The token has expired."""


OPEN = "open"
FULL = "full"
CLOSED = "closed"
DISABLED = "disabled"


def get_event_settings(module, create=False):
    """Return the settings of an event module.

    With ``create=False`` (the default) an unsaved settings instance with the
    model defaults is returned if no settings exist yet, so read-only code
    paths do not write to the database.
    """
    if module.pk:
        try:
            return EventSettings.objects.get(module=module)
        except EventSettings.DoesNotExist:
            pass
    if create:
        return EventSettings.objects.create(module=module)
    return EventSettings(module=module)


def event_start(module):
    try:
        return module.module_start
    except AttributeError:
        return None


def registration_status(module, settings=None):
    """Return one of ``open``, ``full``, ``closed`` and ``disabled``."""
    settings = settings or get_event_settings(module)
    if not settings.registration_enabled:
        return DISABLED

    start = event_start(module)
    if start and start <= timezone.now():
        return CLOSED

    if settings.is_full():
        return FULL

    return OPEN


def get_registration_context(module):
    """Return the context shared by registration pages and templates."""
    settings = get_event_settings(module)
    return {
        "event_settings": settings,
        "registration_status": registration_status(module, settings),
        "places_left": (
            settings.places_left() if settings.registration_enabled else None
        ),
        "event_start": event_start(module),
        "event_url": module.get_absolute_url(),
    }


def is_registration_open(module):
    return registration_status(module) == OPEN


def _find_registration(module, email):
    return (
        EventRegistration.objects.select_for_update()
        .filter(module=module, email__iexact=email)
        .first()
    )


def register(module, name, email, creator=None, consent=False, site_url=None):
    """Create or refresh a pending registration.

    Returns the registration. The registration still has to be confirmed via
    the double opt-in link before it counts as a participant.
    """
    now = timezone.now()
    email = email.strip().lower()
    with transaction.atomic():
        # Lock the settings row to serialize registrations for this event.
        EventSettings.objects.select_for_update().get_or_create(module=module)

        status = registration_status(module)
        if status == DISABLED:
            raise RegistrationClosedError()
        if status == CLOSED:
            raise RegistrationClosedError()
        if status == FULL:
            raise EventFullError()

        registration = _find_registration(module, email)
        if registration and registration.is_confirmed():
            raise AlreadyRegisteredError()
        if (
            registration
            and registration.is_pending()
            and not registration.is_expired(now)
        ):
            raise AlreadyRegisteredError()

        if registration:
            registration.name = name
            registration.email = email
            registration.status = EventRegistration.PENDING
            registration.confirm_token = generate_token()
            registration.cancel_token = generate_token()
            registration.token_expires_at = now + TOKEN_LIFETIME
            registration.confirmed_at = None
            registration.cancelled_at = None
            registration.reminder_sent_at = None
            registration.creator = creator
            if consent:
                registration.consent_at = now
            if site_url:
                registration.site_url = site_url
            registration.save()
            return registration

        try:
            with transaction.atomic():
                return EventRegistration.objects.create(
                    module=module,
                    name=name,
                    email=email,
                    creator=creator,
                    status=EventRegistration.PENDING,
                    token_expires_at=now + TOKEN_LIFETIME,
                    consent_at=now if consent else None,
                    site_url=site_url or "",
                )
        except IntegrityError:
            raise AlreadyRegisteredError()


def confirm(token):
    """Confirm a pending registration.

    Capacity is checked while holding a lock on the event settings, so two
    participants can not confirm the last free place at the same time.
    """
    now = timezone.now()
    with transaction.atomic():
        # Lock the settings row first (same order as register()) to avoid
        # deadlocks between concurrent registrations.
        lookup = EventRegistration.objects.filter(confirm_token=token).first()
        if not lookup or not lookup.is_pending():
            raise InvalidTokenError()
        if lookup.token_expires_at < now:
            raise ExpiredTokenError()

        settings = EventSettings.objects.select_for_update().get_or_create(
            module=lookup.module
        )[0]

        registration = (
            EventRegistration.objects.select_for_update()
            .filter(confirm_token=token)
            .first()
        )
        if not registration or not registration.is_pending():
            raise InvalidTokenError()
        if registration.token_expires_at < now:
            raise ExpiredTokenError()

        start = event_start(registration.module)
        if start and start <= now:
            raise RegistrationClosedError()
        if settings.is_full():
            raise EventFullError()

        registration.confirm()
        return registration


def cancel(token):
    """Cancel a registration.

    Returns a tuple of the registration and whether it was cancelled by this
    call. Cancelling an already cancelled registration is a no-op.
    """
    with transaction.atomic():
        registration = (
            EventRegistration.objects.select_for_update()
            .filter(cancel_token=token)
            .first()
        )
        if not registration:
            raise InvalidTokenError()
        if registration.is_cancelled():
            return registration, False

        registration.cancel()
        return registration, True


def get_registration_for_cancel_token(token):
    try:
        return EventRegistration.objects.get(cancel_token=token)
    except EventRegistration.DoesNotExist:
        raise InvalidTokenError()


def record_event_change(module, field, old, new):
    """Record a change of an event for the participants.

    Changes are batched per event and sent after ``CHANGE_NOTIFICATION_DELAY``
    so that one initiator action results in one email, not one per changed
    field. Changes to events that already started are ignored.
    """
    if old == new:
        return None

    start = event_start(module)
    if start and start <= timezone.now():
        return None

    if not module.event_registrations.confirmed().exists():
        return None

    now = timezone.now()
    with transaction.atomic():
        change, _ = EventChange.objects.select_for_update().get_or_create(
            module=module,
            defaults={"due_at": now + CHANGE_NOTIFICATION_DELAY},
        )
        changes = list(change.changes or [])
        for entry in changes:
            if entry["field"] == field:
                entry["new"] = new
                break
        else:
            changes.append({"field": field, "old": old, "new": new})

        change.changes = changes
        change.save()
    return change
