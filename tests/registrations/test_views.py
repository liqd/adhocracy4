from datetime import timedelta

import pytest
from django.core import mail
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone

from adhocracy4.registrations import services
from adhocracy4.registrations.models import EventRegistration
from adhocracy4.registrations.models import EventSettings
from adhocracy4.registrations.views import EventRegistrationCsvExportView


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
def test_register_form_is_shown(client, event, settings_obj):
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})

    response = client.get(url)

    assert response.status_code == 200
    assert response.context["module"] == event
    assert "form" in response.context


@pytest.mark.django_db
def test_register_creates_pending_registration(
    client, event, settings_obj, django_capture_on_commit_callbacks
):
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            url,
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "consent": "on",
            },
        )

    assert response.status_code == 302
    registration = EventRegistration.objects.get(module=event)
    assert registration.status == EventRegistration.PENDING
    assert registration.site_url == "http://testserver"
    assert len(mail.outbox) == 1
    assert "http://testserver/registration/confirm/" in mail.outbox[0].body
    assert registration.confirm_token in mail.outbox[0].body


@pytest.mark.django_db
def test_register_requires_consent(client, event, settings_obj):
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})

    response = client.post(url, {"name": "Jane Doe", "email": "jane@example.com"})

    assert response.status_code == 200
    assert not EventRegistration.objects.filter(module=event).exists()
    assert "consent" in response.context["form"].errors


@pytest.mark.django_db
def test_register_twice_shows_error(client, event, settings_obj):
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})
    services.register(event, "Jane Doe", "jane@example.com")

    response = client.post(
        url,
        {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "consent": "on",
        },
    )

    assert response.status_code == 200
    assert "email" in response.context["form"].errors


@pytest.mark.django_db
def test_register_when_closed_redirects(client, event, settings_obj):
    settings_obj.registration_enabled = False
    settings_obj.save()
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})

    response = client.get(url)

    assert response.status_code == 302


@pytest.mark.django_db
def test_confirm_link_confirms_registration(
    client, event, settings_obj, django_capture_on_commit_callbacks
):
    registration = services.register(
        event, "Jane Doe", "jane@example.com", site_url="http://testserver"
    )
    url = reverse(
        "a4registrations:confirm",
        kwargs={"token": registration.confirm_token},
    )

    with django_capture_on_commit_callbacks(execute=True):
        response = client.get(url)

    assert response.status_code == 200
    registration.refresh_from_db()
    assert registration.status == EventRegistration.CONFIRMED
    assert len(mail.outbox) == 1
    assert "http://testserver/registration/cancel/" in mail.outbox[0].body
    assert registration.cancel_token in mail.outbox[0].body


@pytest.mark.django_db
def test_confirm_invalid_token(client):
    url = reverse("a4registrations:confirm", kwargs={"token": "unknown"})

    response = client.get(url)

    assert response.status_code == 400
    assert "error" in response.context


@pytest.mark.django_db
def test_cancel_shows_confirmation_step(client, event, settings_obj):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)
    registration.refresh_from_db()
    url = reverse(
        "a4registrations:cancel",
        kwargs={"token": registration.cancel_token},
    )

    response = client.get(url)

    assert response.status_code == 200
    assert response.context["registration"] == registration
    assert not response.context["is_cancelled"]


@pytest.mark.django_db
def test_cancel_requires_post(
    client, event, settings_obj, django_capture_on_commit_callbacks
):
    registration = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(registration.confirm_token)
    registration.refresh_from_db()
    url = reverse(
        "a4registrations:cancel",
        kwargs={"token": registration.cancel_token},
    )

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(url)
        second_response = client.post(url)

    assert response.status_code == 200
    assert second_response.status_code == 200
    registration.refresh_from_db()
    assert registration.status == EventRegistration.CANCELLED
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_csv_export_contains_confirmed_registrations(event, settings_obj):
    confirmed = services.register(event, "Jane Doe", "jane@example.com")
    services.confirm(confirmed.confirm_token)
    pending = services.register(event, "John Doe", "john@example.com")
    formula = services.register(event, "=1+1", "formula@example.com")
    services.confirm(formula.confirm_token)

    request = RequestFactory().get("/")
    view = EventRegistrationCsvExportView()
    view.setup(request, module_slug=event.slug)

    response = view.get(request)
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "Jane Doe" in content
    assert "jane@example.com" in content
    assert "John Doe" not in content
    assert pending.email not in content
    assert "'=1+1" in content


@pytest.mark.django_db
def test_register_context_contains_event_start(client, event, settings_obj):
    url = reverse("a4registrations:register", kwargs={"module_slug": event.slug})

    response = client.get(url)

    assert response.status_code == 200
    assert response.context["event_start"] == event.module_start
