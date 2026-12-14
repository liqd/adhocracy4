from django.apps import apps
from django.conf import settings
from django.core import checks
from django.core.exceptions import FieldDoesNotExist
from django.db import models
from django.utils.translation import gettext_lazy as _


@checks.register()
def check_moderation_itemables(app_configs, **kwargs):
    errors = []
    itemables = getattr(settings, "A4_MODERATION_ITEMABLES", ())
    for app_label, model_name in itemables:
        label = "{}.{}".format(app_label, model_name)
        try:
            model = apps.get_model(app_label, model_name)
        except LookupError:
            errors.append(
                checks.Error(
                    "Moderatable item model '{}' does not exist.".format(label),
                    hint=_(
                        "Fix the model name or remove the entry from "
                        "A4_MODERATION_ITEMABLES."
                    ),
                    id="a4moderation.E001",
                )
            )
            continue

        field_errors = _check_fields(model)
        errors.extend(field_errors)
    return errors


def _check_fields(model):
    errors = []
    for field_name in ("is_reviewed", "is_resolved"):
        try:
            field = model._meta.get_field(field_name)
        except FieldDoesNotExist:
            field = None
        if (
            field is None
            or not field.concrete
            or not isinstance(field, models.BooleanField)
        ):
            errors.append(
                checks.Error(
                    "Moderatable item model '{}' has no concrete boolean '{}' field.".format(
                        model._meta.label, field_name
                    ),
                    hint=_(
                        "Add the field or remove the model from "
                        "A4_MODERATION_ITEMABLES."
                    ),
                    id="a4moderation.E002",
                )
            )

    try:
        resolved_at = model._meta.get_field("resolved_at")
    except FieldDoesNotExist:
        resolved_at = None
    if (
        resolved_at is None
        or not resolved_at.concrete
        or not isinstance(resolved_at, models.DateTimeField)
        or not resolved_at.null
    ):
        errors.append(
            checks.Error(
                "Moderatable item model '{}' has no nullable 'resolved_at' "
                "DateTimeField.".format(model._meta.label),
                hint=_(
                    "Add a nullable DateTimeField 'resolved_at' or remove the "
                    "model from A4_MODERATION_ITEMABLES."
                ),
                id="a4moderation.E003",
            )
        )
    return errors
