import csv
import logging

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.module_loading import import_string
from django.utils.translation import gettext_lazy as _
from django.views import generic

from adhocracy4.projects.guest_users import is_guest_user
from adhocracy4.projects.mixins import ProjectMixin
from adhocracy4.rules import mixins as rules_mixins

from . import emails
from . import models
from . import services
from .models import get_event_description

DEFAULT_FORM = "adhocracy4.registrations.forms.EventRegistrationForm"

logger = logging.getLogger(__name__)


def send_registration_email(email_class, registration):
    """Send a transactional registration email without a worker.

    Failures are logged but do not break the registration flow.
    """
    try:
        email_class.send(registration)
    except Exception:
        logger.exception("Could not send registration email %s", email_class.__name__)


def get_registration_form_class():
    return import_string(getattr(settings, "A4_REGISTRATION_FORM", DEFAULT_FORM))


def get_privacy_policy_url():
    return getattr(settings, "A4_PRIVACY_POLICY_PATH", "")


def get_event_context(module):
    context = services.get_registration_context(module)
    context.update(
        {
            "module": module,
            "project": module.project,
            "privacy_policy_url": get_privacy_policy_url(),
            "event_description": get_event_description(module),
        }
    )
    return context


class EventRegistrationCreateView(
    ProjectMixin, rules_mixins.PermissionRequiredMixin, generic.FormView
):
    """Public registration form for an event module."""

    template_name = "a4registrations/event_registration_form.html"
    permission_required = "a4projects.view_project"

    def get_permission_object(self):
        return self.project

    def get_form_class(self):
        return get_registration_form_class()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["module"] = self.module
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        user = self.request.user
        if user.is_authenticated and not is_guest_user(user):
            initial.setdefault(
                "name",
                user.get_short_name() or user.get_full_name() or user.username,
            )
            initial.setdefault("email", user.email)
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_event_context(self.module))
        return context

    def dispatch(self, request, *args, **kwargs):
        if request.method == "GET" and not services.is_registration_open(self.module):
            messages.info(
                request,
                _("Registration for this event is currently not possible."),
            )
            return redirect(self.module.get_absolute_url())
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = self.request.user
        creator = None
        if user.is_authenticated and not is_guest_user(user):
            creator = user

        try:
            registration = services.register(
                self.module,
                form.cleaned_data["name"],
                form.cleaned_data["email"],
                creator=creator,
                consent=form.cleaned_data.get("consent", False),
                site_url=self.request.build_absolute_uri("/").rstrip("/"),
            )
        except services.AlreadyRegisteredError:
            form.add_error(
                "email",
                _("This email address is already registered for this event."),
            )
            return self.form_invalid(form)
        except services.EventFullError:
            form.add_error(None, _("The event is fully booked."))
            return self.form_invalid(form)
        except services.RegistrationClosedError:
            form.add_error(
                None, _("Registration for this event is currently not possible.")
            )
            return self.form_invalid(form)

        transaction.on_commit(
            lambda: send_registration_email(
                emails.RegistrationRequestEmail, registration
            )
        )
        messages.success(
            self.request,
            _(
                "Thank you for your registration. We have sent you an email. "
                "Please confirm your registration by clicking the link in "
                "that email."
            ),
        )
        return redirect(self.module.get_absolute_url())


class EventRegistrationConfirmView(generic.TemplateView):
    """Confirm a pending registration via the double opt-in link."""

    template_name = "a4registrations/event_registration_confirm.html"

    def render_error(self, message, module, status=400):
        context = {"error": message}
        if module:
            context.update(get_event_context(module))
        return self.render_to_response(context, status=status)

    def get(self, request, *args, **kwargs):
        token = kwargs["token"]
        existing = models.EventRegistration.objects.filter(confirm_token=token).first()
        module = existing.module if existing else None

        try:
            registration = services.confirm(token)
        except services.ExpiredTokenError:
            return self.render_error(
                _(
                    "The confirmation link has expired. "
                    "You can register for the event again."
                ),
                module,
            )
        except services.EventFullError:
            return self.render_error(
                _(
                    "The event is fully booked. "
                    "Your registration could not be confirmed."
                ),
                module,
            )
        except services.RegistrationClosedError:
            return self.render_error(
                _("Registration for this event has already ended."),
                module,
            )
        except services.InvalidTokenError:
            return self.render_error(
                _("This confirmation link is invalid or has already been used."),
                module,
            )

        transaction.on_commit(
            lambda: send_registration_email(
                emails.RegistrationConfirmedEmail, registration
            )
        )
        context = get_event_context(registration.module)
        context["registration"] = registration
        return self.render_to_response(context)


class EventRegistrationCancelView(generic.TemplateView):
    """Cancel a registration via its personal cancellation link."""

    template_name = "a4registrations/event_registration_cancel.html"

    def get_registration(self):
        return services.get_registration_for_cancel_token(self.kwargs["token"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        registration = self.get_registration()
        context.update(get_event_context(registration.module))
        context["registration"] = registration
        context["is_cancelled"] = registration.is_cancelled()
        return context

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request, *args, **kwargs)
        except services.InvalidTokenError:
            return self.render_error(_("This cancellation link is invalid."))

    def post(self, request, *args, **kwargs):
        try:
            registration, was_cancelled = services.cancel(self.kwargs["token"])
        except services.InvalidTokenError:
            return self.render_error(_("This cancellation link is invalid."))

        if was_cancelled:
            transaction.on_commit(
                lambda: send_registration_email(
                    emails.RegistrationCancelledEmail, registration
                )
            )
        context = get_event_context(registration.module)
        context["registration"] = registration
        context["is_cancelled"] = True
        return self.render_to_response(context)

    def render_error(self, message):
        return self.render_to_response({"error": message}, status=400)


def sanitize_csv_value(value):
    """Neutralise spreadsheet formulas in user supplied values."""
    value = "" if value is None else str(value)
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class EventRegistrationCsvExportView(
    ProjectMixin, rules_mixins.PermissionRequiredMixin, generic.View
):
    """CSV export of all confirmed registrations of an event."""

    permission_required = "a4projects.change_project"

    def get_permission_object(self):
        return self.project

    def get_filename(self):
        timestamp = timezone.now().strftime("%Y%m%dT%H%M%S")
        return "registrations-{}-{}.csv".format(self.module.slug, timestamp)

    def get_rows(self):
        return self.module.event_registrations.confirmed().order_by("confirmed_at")

    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="{}"'.format(
            self.get_filename()
        )
        # Byte order mark so spreadsheet programs detect UTF-8.
        response.write("\ufeff")

        writer = csv.writer(response, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(
            [str(_("Name")), str(_("Email address")), str(_("Confirmed at"))]
        )
        for registration in self.get_rows():
            confirmed_at = registration.confirmed_at
            if confirmed_at:
                confirmed_at = timezone.localtime(confirmed_at).strftime(
                    "%d.%m.%Y %H:%M"
                )
            else:
                confirmed_at = ""
            writer.writerow(
                [
                    sanitize_csv_value(registration.name),
                    sanitize_csv_value(registration.email),
                    confirmed_at,
                ]
            )
        return response
