from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from adhocracy4.registrations import emails
from adhocracy4.registrations import services
from adhocracy4.registrations.models import TOKEN_LIFETIME
from adhocracy4.registrations.models import EventRegistration
from adhocracy4.registrations.models import EventSettings
from adhocracy4.registrations.services import get_event_settings
from adhocracy4.registrations.tasks import cleanup_event_registrations


def set_event_start(module, start):
    phase = module.phase_set.first()
    phase.start_date = start
    phase.end_date = start + timedelta(hours=2)
    phase.save()
    module.refresh_from_db()
    module.__dict__.pop("module_start", None)
    module.__dict__.pop("module_end", None)
    return module


@pytest.fixture
def event(module_factory, phase_factory):
    module = module_factory(blueprint_type="OE")
    phase_factory(
        module=module,
        start_date=timezone.now() + timedelta(days=10),
        end_date=timezone.now() + timedelta(days=10, hours=2),
    )
    return module


@pytest.fixture
def settings_obj(event):
    return EventSettings.objects.create(module=event, registration_enabled=True)


@pytest.mark.django_db
def test_settings_defaults_are_disabled(event):
    settings = get_event_settings(event)
    assert settings.registration_enabled is False
    assert settings.max_participants is None
    assert settings.places_left() is None
    assert settings.is_full() is False
    # Read only access does not create a database row.
    assert not EventSettings.objects.filter(module=event).exists()
    assert get_event_settings(event, create=True).pk is not None


@pytest.mark.django_db
def test_settings_are_available_as_module_settings_instance(event, settings_obj):
    module = type(event).objects.get(pk=event.pk)

    assert module.settings_instance == settings_obj
    assert module.eventsettings_settings == settings_obj


@pytest.mark.django_db
def test_registration_status(event, settings_obj):
    assert services.registration_status(event) == services.OPEN

    settings_obj.registration_enabled = False
    settings_obj.save()
    assert services.registration_status(event) == services.DISABLED

    settings_obj.registration_enabled = True
    settings_obj.max_participants = 1
    settings_obj.save()
    registration = services.register(event, "A", "a@example.com")
    services.confirm(registration.confirm_token)
    assert services.registration_status(event) == services.FULL

    set_event_start(event, timezone.now() - timedelta(hours=1))
    assert services.registration_status(event) == services.CLOSED


@pytest.mark.django_db
def test_register_creates_pending_registration(event, settings_obj):
    now = timezone.now()
    registration = services.register(event, "Jane Doe", "Jane@Example.com")

    assert registration.status == EventRegistration.PENDING
    assert registration.email == "jane@example.com"
    assert registration.confirm_token
    assert registration.cancel_token
    assert now < registration.token_expires_at
    assert registration.token_expires_at <= now + TOKEN_LIFETIME + timedelta(seconds=1)


@pytest.mark.django_db
def test_register_twice_while_pending_raises(event, settings_obj):
    services.register(event, "Jane Doe", "jane@example.com")

    with pytest.raises(services.AlreadyRegisteredError):
        services.register(event, "Jane Doe", "JANE@example.com")


@pytest.mark.django_db
def test_register_again_after_cancel(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.cancel(registration.cancel_token)

    registration = services.register(event, "Jane Doe", "jane@example.com")
    assert registration.status == EventRegistration.PENDING
    assert registration.cancelled_at is None


@pytest.mark.django_db
def test_register_again_after_expiry(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    registration.token_expires_at = timezone.now() - timedelta(minutes=1)
    registration.save()

    registration = services.register(event, "Jane Doe", "jane@example.com")
    assert registration.status == EventRegistration.PENDING


@pytest.mark.django_db
def test_register_when_disabled_raises(event):
    with pytest.raises(services.RegistrationClosedError):
        services.register(event, "Jane Doe", "jane@example.com")


@pytest.mark.django_db
def test_confirm_pending_registration(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    token = registration.confirm_token

    confirmed = services.confirm(token)

    assert confirmed.status == EventRegistration.CONFIRMED
    assert confirmed.confirmed_at is not None
    assert confirmed.confirm_token is None

    with pytest.raises(services.InvalidTokenError):
        services.confirm(token)


@pytest.mark.django_db
def test_confirm_expired_token(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    token = registration.confirm_token
    registration.token_expires_at = timezone.now() - timedelta(minutes=1)
    registration.save()

    with pytest.raises(services.ExpiredTokenError):
        services.confirm(token)


@pytest.mark.django_db
def test_confirm_last_place_is_reserved_once(event, settings_obj):
    settings_obj.max_participants = 1
    settings_obj.save()

    first = services.register(event, "First", "first@example.com")
    second = services.register(event, "Second", "second@example.com")

    services.confirm(first.confirm_token)

    with pytest.raises(services.EventFullError):
        services.confirm(second.confirm_token)


@pytest.mark.django_db
def test_lowering_limit_below_registrations_keeps_them(event, settings_obj):
    settings_obj.max_participants = 2
    settings_obj.save()
    for name in ("a", "b"):
        registration = services.register(event, name, "{}@example.com".format(name))
        services.confirm(registration.confirm_token)

    settings_obj.max_participants = 1
    settings_obj.save()

    assert settings_obj.confirmed_count() == 2
    assert settings_obj.places_left() == 0
    assert services.registration_status(event) == services.FULL


@pytest.mark.django_db
def test_cancel_frees_place(event, settings_obj):
    settings_obj.max_participants = 1
    settings_obj.save()
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)
    assert services.registration_status(event) == services.FULL

    cancelled, was_cancelled = services.cancel(registration.cancel_token)

    assert was_cancelled is True
    assert cancelled.status == EventRegistration.CANCELLED
    assert cancelled.cancelled_at is not None
    assert services.registration_status(event) == services.OPEN


@pytest.mark.django_db
def test_cancel_is_idempotent(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.cancel(registration.cancel_token)
    services.cancel(registration.cancel_token)

    registration.refresh_from_db()
    assert registration.status == EventRegistration.CANCELLED


@pytest.mark.django_db
def test_cleanup_deletes_expired_pending(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    EventRegistration.objects.filter(pk=registration.pk).update(
        token_expires_at=timezone.now() - timedelta(minutes=1)
    )

    cleanup_event_registrations()

    assert not EventRegistration.objects.filter(pk=registration.pk).exists()


@pytest.mark.django_db
def test_cleanup_deletes_data_after_retention(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)
    set_event_start(event, timezone.now() - timedelta(days=40))

    cleanup_event_registrations()

    assert not EventRegistration.objects.filter(pk=registration.pk).exists()


@pytest.mark.django_db
def test_cleanup_keeps_recent_registrations(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)

    cleanup_event_registrations()

    assert EventRegistration.objects.filter(pk=registration.pk).exists()


@pytest.mark.django_db
def test_confirmation_request_email(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")

    emails.RegistrationRequestEmail().dispatch(registration)

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["jane@example.com"]
    assert event.name in message.subject
    assert registration.confirm_token in message.body
    assert event.description[:20] in message.body


@pytest.mark.django_db
def test_confirmed_email_contains_cancel_link(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)
    registration.refresh_from_db()

    emails.RegistrationConfirmedEmail().dispatch(registration)

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert registration.cancel_token in message.body


@pytest.mark.django_db
def test_confirm_works_after_registration_was_disabled(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    settings_obj.registration_enabled = False
    settings_obj.save()

    confirmed = services.confirm(registration.confirm_token)

    assert confirmed.is_confirmed()


@pytest.mark.django_db
def test_confirm_after_event_started(event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    set_event_start(event, timezone.now() - timedelta(minutes=1))

    with pytest.raises(services.RegistrationClosedError):
        services.confirm(registration.confirm_token)
