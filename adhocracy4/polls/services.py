import base64
import json
import re
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from adhocracy4.dashboard import components
from adhocracy4.dashboard import signals as a4dashboard_signals

from .models import Choice
from .models import Question
from .models import Vote
from .validators import validate_poll_question_image


def _as_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


def _choice_id(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


class PollUpdateService:
    """Encapsulates the logic for bulk-updating a poll's questions and choices
    from dashboard form submissions."""

    def __init__(self, poll, request):
        self.poll = poll
        self.request = request
        self._existing_questions_map = None

    def _get_existing_question(self, q_id):
        if not q_id:
            return None
        if self._existing_questions_map is None:
            self._existing_questions_map = {
                question.pk: question
                for question in self.poll.questions.prefetch_related("choices").all()
            }
        try:
            pk = int(q_id)
        except (TypeError, ValueError):
            return None
        return self._existing_questions_map.get(pk)

    def update_allow_unregistered(self, validated_data):
        if "allow_unregistered_users" not in validated_data:
            return
        self.poll.allow_unregistered_users = (
            validated_data["allow_unregistered_users"]
            if getattr(settings, "A4_POLL_ENABLE_UNREGISTERED_USERS", False)
            else False
        )
        self.poll.save()

    def update_hide_results(self, validated_data):
        self.poll.hide_results_until_finished = validated_data.get(
            "hide_results_until_finished", self.poll.hide_results_until_finished
        )
        self.poll.save()

    def update_presentation_mode(self, validated_data):
        self.poll.presentation_mode = validated_data.get(
            "presentation_mode", self.poll.presentation_mode
        )
        self.poll.save()

    def parse_questions(self):
        if not hasattr(self.request, "data") or not self.request.data:
            return []

        data = self.request.data
        if "questions" in data:
            questions = data.get("questions", [])
            return json.loads(questions) if isinstance(questions, str) else questions

        if isinstance(data, dict):
            questions_dict = {}
            for key, value in data.items():
                match = re.match(r"questions\[(\d+)\]\.(.+)", key) or re.match(
                    r"questions\[(\d+)\]\[(.+)\]", key
                )
                if match:
                    idx, field = int(match.group(1)), match.group(2)
                    questions_dict.setdefault(idx, {})

                    if field.startswith("choices"):
                        choice_match = re.search(r"choices\[(\d+)\]\.(.+)", field)
                        if choice_match:
                            c_idx, c_field = (
                                int(choice_match.group(1)),
                                choice_match.group(2),
                            )
                            questions_dict[idx].setdefault("choices", []).append({})
                            while len(questions_dict[idx]["choices"]) <= c_idx:
                                questions_dict[idx]["choices"].append({})
                            try:
                                questions_dict[idx]["choices"][c_idx][c_field] = (
                                    json.loads(value)
                                )
                            except (json.JSONDecodeError, TypeError):
                                questions_dict[idx]["choices"][c_idx][c_field] = value
                    else:
                        try:
                            questions_dict[idx][field] = json.loads(value)
                        except (json.JSONDecodeError, TypeError):
                            questions_dict[idx][field] = value

            return [questions_dict[i] for i in sorted(questions_dict.keys())]

        return []

    def _resolve_question_type(self, q_data, existing_question):
        """Return the canonical question type for incoming data.

        New clients send ``questionType``; legacy clients send the boolean
        flags. Both are supported while the flags remain the storage format.
        """
        q_type = q_data.get("questionType") or q_data.get("question_type")
        if q_type in Question.QuestionType.values:
            return q_type

        if existing_question:
            is_open = _as_bool(q_data.get("is_open", existing_question.is_open))
            is_likert = _as_bool(q_data.get("is_likert", existing_question.is_likert))
            multiple_choice = _as_bool(
                q_data.get("multiple_choice", existing_question.multiple_choice)
            )
        else:
            is_open = _as_bool(q_data.get("is_open", False))
            is_likert = _as_bool(q_data.get("is_likert", False))
            multiple_choice = _as_bool(q_data.get("multiple_choice", False))

        if is_likert:
            return Question.QuestionType.LIKERT
        if is_open:
            return Question.QuestionType.OPEN
        if multiple_choice:
            return Question.QuestionType.MULTIPLE
        return Question.QuestionType.SINGLE

    def _validate_likert_question(self, q_data, q_type, existing_question, q_error):
        if q_type != Question.QuestionType.LIKERT:
            return

        choices = q_data.get("choices")
        if choices is None:
            if existing_question:
                choices = [
                    {
                        "label": choice.label,
                        "is_likert_no_answer": choice.is_likert_no_answer,
                        "is_other_choice": choice.is_other_choice,
                    }
                    for choice in existing_question.choices.all()
                ]
            else:
                choices = []

        existing_choices = (
            {choice.id: choice for choice in existing_question.choices.all()}
            if existing_question
            else {}
        )

        def choice_flag(choice, name):
            if name in choice:
                return bool(choice[name])
            existing = existing_choices.get(_choice_id(choice.get("id")))
            return bool(getattr(existing, name)) if existing else False

        choice_ids = [
            _choice_id(choice.get("id"))
            for choice in choices
            if choice.get("id") is not None
        ]
        if len(choice_ids) != len(set(choice_ids)):
            q_error.setdefault("is_likert", []).append(
                _("Duplicate answer options detected.")
            )

        scale_choices = [
            choice
            for choice in choices
            if not choice_flag(choice, "is_likert_no_answer")
        ]
        no_answer_choices = [
            choice for choice in choices if choice_flag(choice, "is_likert_no_answer")
        ]

        if len(scale_choices) != 5:
            q_error.setdefault("is_likert", []).append(
                _("A Likert scale needs exactly five scale points.")
            )
        if len(no_answer_choices) > 1:
            q_error.setdefault("is_likert", []).append(
                _("A Likert scale can only have one no answer option.")
            )
        if any(choice_flag(choice, "is_other_choice") for choice in choices):
            q_error.setdefault("is_likert", []).append(
                _("Likert questions cannot have other choices.")
            )
        q_type_explicit = q_data.get("questionType") or q_data.get("question_type")
        if not q_type_explicit and (
            _as_bool(q_data.get("is_open")) or _as_bool(q_data.get("multiple_choice"))
        ):
            q_error.setdefault("is_likert", []).append(
                _("Likert questions cannot be open or multiple choice questions.")
            )

    def _question_has_responses(self, question):
        if question.is_open:
            return question.answers.exists()
        return question.choices.filter(votes__isnull=False).exists()

    def validate_questions(self, questions_data):
        question_errors = []
        has_errors = False
        question_images_enabled = getattr(settings, "A4_POLL_QUESTION_IMAGES", True)
        likert_enabled = getattr(settings, "A4_POLL_ENABLE_LIKERT", False)

        for q_data in questions_data:
            q_error = {}
            q_id = q_data.get("id")
            existing_question = self._get_existing_question(q_id)
            if q_id and not existing_question:
                q_error["id"] = [_("Question does not belong to this poll.")]

            choices = q_data.get("choices")
            if choices:
                existing_choice_ids = (
                    {choice.id for choice in existing_question.choices.all()}
                    if existing_question
                    else set()
                )
                for choice in choices:
                    choice_id = choice.get("id")
                    if choice_id is None:
                        continue
                    try:
                        choice_id = int(choice_id)
                    except (TypeError, ValueError):
                        q_error.setdefault("choices", []).append(
                            _("Invalid answer option ID.")
                        )
                        break
                    if choice_id not in existing_choice_ids:
                        q_error.setdefault("choices", []).append(
                            _("Answer option does not belong to this question.")
                        )
                        break

            q_type = self._resolve_question_type(q_data, existing_question)
            if (
                q_type == Question.QuestionType.LIKERT
                and not likert_enabled
                and not (existing_question and existing_question.is_likert)
            ):
                q_error.setdefault("is_likert", []).append(
                    _("Likert scale questions are not enabled.")
                )
            self._validate_likert_question(q_data, q_type, existing_question, q_error)

            if (
                existing_question
                and existing_question.question_type == Question.QuestionType.LIKERT
                and q_type == Question.QuestionType.LIKERT
                and choices is not None
                and not _as_bool(q_data.get("reset_answers"))
            ):
                submitted_choice_ids = {
                    choice_id
                    for choice_id in (
                        _choice_id(choice.get("id"))
                        for choice in choices
                        if choice.get("id") is not None
                    )
                    if isinstance(choice_id, int)
                }
                if (
                    existing_question.choices.filter(votes__isnull=False)
                    .exclude(id__in=submitted_choice_ids)
                    .exists()
                ):
                    q_error.setdefault("choices", []).append(
                        _(
                            "Removing answer options with existing answers "
                            "will delete them. Please confirm the reset."
                        )
                    )
                    q_error["reset_required"] = [_("Please confirm the reset.")]

            if q_type != Question.QuestionType.LIKERT:
                choices = q_data.get("choices")
                if choices and any(
                    choice.get("is_likert_no_answer") for choice in choices
                ):
                    q_error.setdefault("choices", []).append(
                        _("Only Likert questions can have a no answer option.")
                    )

            if (
                existing_question
                and existing_question.question_type != q_type
                and (
                    existing_question.is_likert
                    or q_type == Question.QuestionType.LIKERT
                )
                and self._question_has_responses(existing_question)
                and not _as_bool(q_data.get("reset_answers"))
            ):
                q_error.setdefault("is_likert", []).append(
                    _(
                        "Changing the question type will delete existing answers. "
                        "Please confirm the reset."
                    )
                )
                q_error["reset_required"] = [_("Please confirm the reset.")]

            if question_images_enabled:
                image_data = q_data.get("image") or q_data.get("image_base64")
                try:
                    validate_poll_question_image(image_data)
                except serializers.ValidationError as e:
                    detail = e.detail.get("image_base64", [])
                    if isinstance(detail, str):
                        detail = [detail]
                    q_error["image_base64"] = detail

                if not q_error.get("image_base64"):
                    image_alt_text = q_data.get("image_alt_text", "")
                    if not image_alt_text:
                        has_image = bool(image_data and image_data != "")
                        if not has_image and image_data != "":
                            if existing_question:
                                has_image = bool(existing_question.image)
                        if has_image:
                            q_error["image_alt_text"] = [
                                _(
                                    "Please provide a descriptive alt text for "
                                    "the question image."
                                )
                            ]

            if q_data.get("is_mandatory") and q_type != Question.QuestionType.OPEN:
                choices = q_data.get("choices")
                if choices is None and not q_data.get("id"):
                    choices = []
                if choices is not None and not choices:
                    q_error["is_mandatory"] = [
                        _("A mandatory question needs at least one answer option.")
                    ]

            question_errors.append(q_error)
            if q_error:
                has_errors = True

        if has_errors:
            raise serializers.ValidationError({"questions": question_errors})

    def validate_question_images(self, questions_data):
        """Backwards compatible alias for :meth:`validate_questions`."""
        self.validate_questions(questions_data)

    def delete_removed_questions(self, questions_data):
        keep_ids = {int(q["id"]) for q in questions_data if q.get("id")}
        for q_id in set(self.poll.questions.values_list("id", flat=True)) - keep_ids:
            self._delete_question_with_image(q_id)

    def save_questions(self, questions_data):
        question_images_enabled = getattr(settings, "A4_POLL_QUESTION_IMAGES", True)

        for weight, q_data in enumerate(questions_data):
            q_id = q_data.get("id")
            existing_question = self._get_existing_question(q_id)
            if q_id and not existing_question:
                nested = [{} for _ in questions_data]
                nested[weight] = {"id": [_("Question does not belong to this poll.")]}
                raise serializers.ValidationError({"questions": nested})
            q_type = self._resolve_question_type(q_data, existing_question)
            is_open = q_type == Question.QuestionType.OPEN
            is_likert = q_type == Question.QuestionType.LIKERT
            multiple_choice = q_type == Question.QuestionType.MULTIPLE

            if (
                existing_question
                and existing_question.is_likert
                and not is_likert
                and "choices" not in q_data
            ):
                existing_question.choices.filter(is_likert_no_answer=True).update(
                    is_likert_no_answer=False
                )

            # Only clean up old data when a Likert question is involved. This
            # keeps the existing behaviour for the other question types.
            if (
                existing_question
                and existing_question.question_type != q_type
                and (existing_question.is_likert or is_likert)
            ):
                if existing_question.is_open:
                    existing_question.answers.all().delete()
                elif is_open:
                    existing_question.choices.all().delete()
                elif _as_bool(q_data.get("reset_answers")):
                    Vote.objects.filter(choice__question=existing_question).delete()

            defaults = {
                "poll": self.poll,
                "label": q_data.get("label", ""),
                "help_text": q_data.get("help_text", ""),
                "multiple_choice": multiple_choice,
                "is_open": is_open,
                "is_likert": is_likert,
                "is_confidential": q_data.get("is_confidential", False),
                # clients that do not know the field yet must not reset it
                "is_mandatory": q_data.get(
                    "is_mandatory",
                    existing_question.is_mandatory if existing_question else False,
                ),
                "weight": weight,
            }
            if question_images_enabled:
                defaults["image_alt_text"] = q_data.get("image_alt_text", "")

            question, created = Question.objects.update_or_create(
                id=q_data.get("id"),
                defaults=defaults,
            )

            if question_images_enabled:
                image_data = q_data.get("image") or q_data.get("image_base64")
                try:
                    self._handle_question_image(question, image_data)
                except serializers.ValidationError as e:
                    nested = [{} for _ in questions_data]
                    nested[weight] = e.detail
                    raise serializers.ValidationError({"questions": nested})
            if not question.is_open and "choices" in q_data:
                existing_choices = (
                    list(existing_question.choices.all()) if existing_question else []
                )
                self._update_choices(q_data["choices"], question, existing_choices)

    def send_component_updated_signal(self):
        component = components.modules["polls"]
        a4dashboard_signals.module_component_updated.send(
            sender=component.__class__,
            module=self.poll.module,
            component=component.__class__,
            user=self.request.user,
        )

    def _defer_image_delete(self, image):
        if image:
            name = image.name
            storage = image.storage
            transaction.on_commit(lambda: storage.delete(name))

    def _delete_question_with_image(self, q_id):
        question = Question.objects.filter(id=q_id, poll=self.poll).first()
        if question:
            self._defer_image_delete(question.image)
            question.delete()

    def _handle_question_image(self, question_instance, image_data):
        old_image = question_instance.image
        if image_data == "":
            self._defer_image_delete(old_image)
            question_instance.image = None
            question_instance.image_alt_text = ""
            question_instance.save()
        elif image_data and "base64," in image_data:
            format, imgstr = image_data.split(";base64,")
            ext = format.split("/")[-1]
            self._defer_image_delete(old_image)
            try:
                # Use a unique file name so that replacing an image changes its
                # URL. Reusing the name keeps the old file in browser caches and
                # the new image does not show up until a hard reload.
                file_name = f"question_{question_instance.id}_{uuid.uuid4().hex}.{ext}"
                question_instance.image.save(
                    file_name,
                    ContentFile(base64.b64decode(imgstr)),
                    save=True,
                )
            except DjangoValidationError as e:
                raise serializers.ValidationError({"image_base64": e.messages})

    def _update_choices(self, choices_data, question_instance, existing_choices=None):
        if existing_choices is None:
            existing_choices = list(question_instance.choices.all())
        existing_choices = {choice.id: choice for choice in existing_choices}
        existing_ids = set(existing_choices)
        keep_ids = {_choice_id(c["id"]) for c in choices_data if c.get("id")}

        Choice.objects.filter(
            id__in=existing_ids - keep_ids, question=question_instance
        ).delete()

        for weight, choice_data in enumerate(choices_data):
            raw_choice_id = choice_data.get("id")
            choice_id = _choice_id(raw_choice_id) if raw_choice_id else None
            existing_choice = existing_choices.get(choice_id)
            default_no_answer = (
                existing_choice.is_likert_no_answer
                if existing_choice and question_instance.is_likert
                else False
            )
            Choice.objects.update_or_create(
                id=choice_id,
                defaults={
                    "question": question_instance,
                    "label": choice_data.get("label", ""),
                    "is_other_choice": choice_data.get("is_other_choice", False),
                    "is_likert_no_answer": choice_data.get(
                        "is_likert_no_answer", default_no_answer
                    ),
                    "weight": weight,
                },
            )
