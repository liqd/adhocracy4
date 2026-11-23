from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from adhocracy4.registrations import emails
from adhocracy4.registrations import services
from adhocracy4.registrations.models import EventChange
from adhocracy4.registrations.models import EventRegistration
from adhocracy4.registrations.models import EventSettings
from adhocracy4.registrations.tasks import send_event_change_notifications
from adhocracy4.registrations.tasks import send_registration_reminders


def _sync_send(cls, obj, *args, **kwargs):
    return cls().dispatch(obj, *args, **kwargs)


def use_sync_reminder_emails(monkeypatch):
    monkeypatch.setattr(
        emails.RegistrationReminderEmail, "send", classmethod(_sync_send)
    )


def create_event(module_factory, phase_factory, start_in):
    module = module_factory(blueprint_type="OE")
    start = timezone.now() + start_in
    phase_factory(
        module=module,
        start_date=start,
        end_date=start + timedelta(hours=2),
    )
    return module


def enable_registration(module, max_participants=None):
    return EventSettings.objects.create(
        module=module,
        registration_enabled=True,
        max_participants=max_participants,
    )


def create_confirmed(module, name, email):
    registration = services.register(module, name, email)
    return services.confirm(registration.confirm_token)


@pytest.mark.django_db
def test_record_event_change_requires_confirmed_registrations(
    module_factory, phase_factory
):
    module = create_event(module_factory, phase_factory, timedelta(days=2))
    enable_registration(module)
    old = timezone.now()
    new = old + timedelta(hours=1)

    assert services.record_event_change(module, "event_date", old, new) is None
    assert not EventChange.objects.exists()


@pytest.mark.django_db
def test_record_event_change_ignores_past_events(module_factory, phase_factory):
    module = create_event(module_factory, phase_factory, timedelta(days=-1))
    enable_registration(module)
    EventRegistration.objects.create(
        module=module,
        name="Jane",
        email="jane@example.com",
        status=EventRegistration.CONFIRMED,
        confirmed_at=timezone.now(),
    )
    old = timezone.now()
    new = old + timedelta(hours=1)

    assert services.record_event_change(module, "event_date", old, new) is None


@pytest.mark.django_db
def test_record_event_change_batches_changes(module_factory, phase_factory):
    module = create_event(module_factory, phase_factory, timedelta(days=2))
    enable_registration(module)
    create_confirmed(module, "Jane", "jane@example.com")
    old = timezone.now()
    new = old + timedelta(hours=1)

    change = services.record_event_change(module, "event_date", old, new)
    first_due_at = change.due_at
    change = services.record_event_change(
        module, "event_date", new, new + timedelta(hours=1)
    )
    change = services.record_event_change(module, "event_place", "A", "B")

    assert change.changes[0]["field"] == "event_date"
    assert change.changes[1]["field"] == "event_place"
    assert len(change.changes) == 2
    assert change.due_at >= first_due_at


@pytest.mark.django_db
def test_send_event_change_notifications(module_factory, phase_factory):
    module = create_event(module_factory, phase_factory, timedelta(days=2))
    enable_registration(module)
    create_confirmed(module, "Jane", "jane@example.com")
    pending = services.register(module, "John", "john@example.com")
    old = timezone.now()
    change = services.record_event_change(
        module, "event_date", old, old + timedelta(hours=1)
    )
    EventChange.objects.filter(pk=change.pk).update(
        due_at=timezone.now() - timedelta(minutes=1)
    )

    send_event_change_notifications()

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["jane@example.com"]
    assert pending.email not in mail.outbox[0].to
    assert not EventChange.objects.exists()


@pytest.mark.django_db
def test_send_event_change_notifications_skips_past_events(
    module_factory, phase_factory
):
    module = create_event(module_factory, phase_factory, timedelta(days=2))
    enable_registration(module)
    create_confirmed(module, "Jane", "jane@example.com")
    old = timezone.now()
    change = services.record_event_change(
        module, "event_date", old, old + timedelta(hours=1)
    )

    phase = module.phase_set.first()
    phase.start_date = timezone.now() - timedelta(hours=1)
    phase.end_date = timezone.now() + timedelta(hours=1)
    phase.save()
    EventChange.objects.filter(pk=change.pk).update(
        due_at=timezone.now() - timedelta(minutes=1)
    )

    send_event_change_notifications()

    assert len(mail.outbox) == 0
    assert not EventChange.objects.exists()


@pytest.mark.django_db
def test_send_registration_reminders(monkeypatch, module_factory, phase_factory):
    use_sync_reminder_emails(monkeypatch)
    module = create_event(module_factory, phase_factory, timedelta(hours=40))
    enable_registration(module)
    early = create_confirmed(module, "Early", "early@example.com")
    late = create_confirmed(module, "Late", "late@example.com")
    EventRegistration.objects.filter(pk=early.pk).update(
        confirmed_at=timezone.now() - timedelta(hours=10)
    )
    EventRegistration.objects.filter(pk=late.pk).update(
        confirmed_at=timezone.now() - timedelta(hours=1)
    )

    send_registration_reminders()

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["early@example.com"]
    early.refresh_from_db()
    assert early.reminder_sent_at is not None

    send_registration_reminders()
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_reminder_not_sent_for_cancelled(monkeypatch, module_factory, phase_factory):
    use_sync_reminder_emails(monkeypatch)
    module = create_event(module_factory, phase_factory, timedelta(hours=40))
    enable_registration(module)
    registration = create_confirmed(module, "Jane", "jane@example.com")
    EventRegistration.objects.filter(pk=registration.pk).update(
        confirmed_at=timezone.now() - timedelta(hours=10)
    )
    services.cancel(registration.cancel_token)

    send_registration_reminders()

    assert len(mail.outbox) == 0


@pytest.mark.django_db
def test_notification_emails_render(module_factory, phase_factory):
    module = create_event(module_factory, phase_factory, timedelta(days=2))
    enable_registration(module)
    registration = create_confirmed(module, "Jane", "jane@example.com")
    old = timezone.now()
    change = services.record_event_change(
        module, "event_date", old, old + timedelta(hours=1)
    )

    emails.RegistrationReminderEmail().dispatch(registration)
    emails.EventChangedEmail().dispatch(change)
    emails.EventCancelledEmail.send(module)

    assert len(mail.outbox) == 3
    assert all("Jane" in message.body for message in mail.outbox)
    assert registration.cancel_token in mail.outbox[0].body
    assert registration.cancel_token in mail.outbox[1].body
    assert module.name in mail.outbox[2].body

    changed_html = mail.outbox[1].alternatives[0][0]
    assert registration.cancel_token in changed_html
    assert "http://" in changed_html
