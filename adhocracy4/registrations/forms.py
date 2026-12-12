from django import forms
from django.utils.translation import gettext_lazy as _

from . import models


class AriaErrorMixin:
    """Link validation errors to their fields for screen readers."""

    def add_error(self, field, error):
        super().add_error(field, error)
        if field and field in self.fields:
            widget = self.fields[field].widget
            widget.attrs["aria-invalid"] = "true"
            widget.attrs["aria-describedby"] = "id_{}-errors".format(field)


class EventRegistrationForm(AriaErrorMixin, forms.Form):
    """Public registration form for an event.

    Platforms may replace this form (e.g. to add a captcha) by setting
    ``A4_REGISTRATION_FORM`` to an import path of a subclass.
    """

    name = forms.CharField(
        max_length=120,
        label=_("Name"),
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        label=_("Email address"),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    consent = forms.BooleanField(
        label=_(
            "I agree that my name and email address will be stored and used "
            "for the registration and the related emails."
        ),
        required=True,
    )

    def __init__(self, *args, module=None, **kwargs):
        self.module = module
        super().__init__(*args, **kwargs)

    def clean_email(self):
        return self.cleaned_data["email"].strip()


class EventSettingsForm(AriaErrorMixin, forms.ModelForm):
    class Meta:
        model = models.EventSettings
        fields = ["registration_enabled", "max_participants"]
