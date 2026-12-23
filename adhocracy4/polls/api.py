import re
import uuid

import requests
from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.urls.exceptions import NoReverseMatch
from django.utils.translation import gettext as _
from rest_framework import mixins
from rest_framework import status
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ParseError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from adhocracy4.api.permissions import ViewSetRulesPermission
from adhocracy4.captcha.verification import get_captcha_type
from adhocracy4.captcha.verification import verify_cap_token

from . import validators
from .models import Answer
from .models import Choice
from .models import OtherVote
from .models import Poll
from .models import Question
from .models import Vote
from .serializers import PollSerializer
from .signals import poll_voted


class PollViewSet(
    mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    """ViewSet used to edit a poll from the dashboard and to display and vote on the
    user side."""

    queryset = Poll.objects.all()
    serializer_class = PollSerializer
    permission_classes = (ViewSetRulesPermission,)

    def get_permission_object(self):
        poll = self.get_object()
        return poll.module

    @property
    def rules_method_map(self):
        """This modifies the default rules to require the add_vote permission to POST
        instead of the default add_poll. This works because we only allow POST for
        votes and not for creating Polls."""
        return ViewSetRulesPermission.default_rules_method_map._replace(
            POST="a4polls.add_vote",
        )

    def _get_org_terms_model(self):
        """Make sure, only used with A4_USE_ORGANISATION_TERMS_OF_USE."""
        organisation_model = apps.get_model(settings.A4_ORGANISATIONS_MODEL)
        OrganisationTermsOfUse = apps.get_model(
            organisation_model._meta.app_label, "OrganisationTermsOfUse"
        )
        return OrganisationTermsOfUse

    def _user_has_agreed(self, user):
        if not user.is_authenticated:
            return False
        OrganisationTermsOfUse = self._get_org_terms_model()
        organisation = self.get_object().project.organisation
        user_has_agreed = OrganisationTermsOfUse.objects.filter(
            user=user, organisation=organisation, has_agreed=True
        ).exists()
        return user_has_agreed

    def add_terms_of_use_info(self, request, data):
        use_org_terms_of_use = False
        if (
            hasattr(settings, "A4_USE_ORGANISATION_TERMS_OF_USE")
            and settings.A4_USE_ORGANISATION_TERMS_OF_USE
        ):
            user_has_agreed = False
            use_org_terms_of_use = True
            organisation = self.get_object().project.organisation
            try:
                org_terms_url = reverse(
                    "organisation-terms-of-use",
                    kwargs={"organisation_slug": organisation.slug},
                )
            except NoReverseMatch:
                raise NotImplementedError("Add org terms of use view.")
            if hasattr(request, "user"):
                user = request.user
                if user.is_authenticated:
                    user_has_agreed = self._user_has_agreed(user)
            data["user_has_agreed"] = user_has_agreed
            data["org_terms_url"] = org_terms_url
        data["use_org_terms_of_use"] = use_org_terms_of_use
        return data

    def _get_total_participants(self, poll):
        auth_voters = set(
            Vote.objects.filter(choice__question__poll=poll)
            .exclude(creator=None)
            .values_list("creator_id", flat=True)
            .distinct()
        )
        auth_answerers = set(
            Answer.objects.filter(question__poll=poll)
            .exclude(creator=None)
            .values_list("creator_id", flat=True)
            .distinct()
        )
        anon_voters = set(
            Vote.objects.filter(choice__question__poll=poll)
            .exclude(content_id=None)
            .values_list("content_id", flat=True)
            .distinct()
        )
        anon_answerers = set(
            Answer.objects.filter(question__poll=poll)
            .exclude(content_id=None)
            .values_list("content_id", flat=True)
            .distinct()
        )
        return len(auth_voters | auth_answerers) + len(anon_voters | anon_answerers)

    def retrieve(self, request, *args, **kwargs):
        """Add organisation terms of use and module info to response.data."""
        response = super().retrieve(request, args, kwargs)
        if response.status_code == 400:
            return response
        poll = self.get_object()
        response.data = self.add_terms_of_use_info(request, response.data)
        response.data["total_participants"] = self._get_total_participants(poll)
        response.data["module_name"] = poll.module.name
        response.data["module_description"] = poll.module.description or ""
        return response

    def _verify_captcha(self, answer, session):
        if hasattr(settings, "CAPTCHA_TEST_ACCEPTED_ANSWER"):
            return answer == settings.CAPTCHA_TEST_ACCEPTED_ANSWER

        if not hasattr(settings, "CAPTCHA_URL"):
            return False

        timeout = getattr(settings, "A4_CAPTCHA_TIMEOUT", 5)
        url = settings.CAPTCHA_URL
        data = {"session_id": session, "answer_id": answer, "action": "verify"}
        try:
            response = requests.post(url, data, timeout=timeout)
            response.raise_for_status()
            return response.json().get("result", False)
        except (requests.RequestException, ValueError, KeyError):
            return False

    def check_captcha(self):
        backend_path = getattr(settings, "A4_CAPTCHA_BACKEND", None)
        if backend_path:
            from django.utils.module_loading import import_string

            backend = import_string(backend_path)
            backend(self.request, self.get_object())
            return

        if get_captcha_type() == "cap":
            if not verify_cap_token(self.request.data.get("captcha", "")):
                raise ValidationError(_("Your answer to the captcha was wrong."))
            return

        if not self.request.data.get("captcha", False):
            raise ValidationError(_("Your answer to the captcha was wrong."))

        combined_answer = self.request.data["captcha"].split(":")
        if len(combined_answer) != 2:
            raise ValidationError(
                _("Something about the answer to the captcha was wrong.")
            )

        answer, session = combined_answer

        if not re.match(r"[0-9a-zA-ZäöüÄÖÜß]+", answer) or not re.match(
            r"[0-9a-fA-F]+", session
        ):
            raise ValidationError(
                _("Something about the answer to the captcha was wrong.")
            )

        if not self._verify_captcha(answer, session):
            raise ValidationError(_("Your answer to the captcha was wrong."))

    def check_terms_of_use(self):
        if getattr(
            settings, "A4_USE_ORGANISATION_TERMS_OF_USE", False
        ) and not self._user_has_agreed(self.request.user):
            if self.request.data.get("agreed_terms_of_use", False):
                if self.request.user.is_authenticated:
                    OrganisationTermsOfUse = self._get_org_terms_model()
                    OrganisationTermsOfUse.objects.update_or_create(
                        user=self.request.user,
                        organisation=self.get_object().project.organisation,
                        defaults={
                            "has_agreed": self.request.data["agreed_terms_of_use"]
                        },
                    )
            else:
                raise ValidationError(
                    {_("Please agree to the organisation's terms of use.")}
                )

    @action(detail=True, methods=["post"], permission_classes=[ViewSetRulesPermission])
    def vote(self, request, pk):
        if not self.request.user.is_authenticated:
            self.check_captcha()
        self.check_terms_of_use()
        votes_data = request.data.get("votes")
        if not isinstance(votes_data, dict):
            raise ParseError(_("Please provide your votes."))

        creator = None
        content_id = None
        if self.request.user.is_authenticated:
            creator = self.request.user
        else:
            content_id = uuid.uuid4()
        poll_pk = int(pk)
        with transaction.atomic():
            # Lock all questions in a consistent order. This matches the
            # editor's ordered locks and avoids vote/update deadlocks. Mandatory
            # validation must run after the locks are held, otherwise an editor
            # can change a question between validation and saving the vote.
            locked_questions = list(
                Question.objects.select_for_update()
                .filter(poll_id=poll_pk)
                .order_by("id")
            )
            locked_by_id = {question.pk: question for question in locked_questions}
            self.validate_mandatory_questions(votes_data, poll_pk)
            self.validate_answer_lengths(votes_data)
            for question_id in votes_data:
                try:
                    question = locked_by_id.get(int(question_id))
                except (TypeError, ValueError):
                    question = None
                if question is None:
                    question = self.get_question(question_id)
                validators.question_belongs_to_poll(question, poll_pk)
                vote_data = votes_data[question_id]
                self.save_vote(question, vote_data, creator, content_id)

        poll = self.get_object()
        poll_voted.send(
            sender=self.__class__, poll=poll, creator=creator, content_id=content_id
        )
        poll_serializer = self.get_serializer(poll)
        poll_data = self.add_terms_of_use_info(request, poll_serializer.data)
        poll_data["total_participants"] = self._get_total_participants(poll)
        if not self.request.user.is_authenticated:
            # set poll to read only after voting to prevent users from seeing the
            # voting screen again
            poll_data["questions"][0]["isReadOnly"] = True
        return Response(poll_data, status=status.HTTP_201_CREATED)

    def validate_answer_lengths(self, votes):
        """Reject open and other answers that exceed the model field limits."""
        open_max_length = Answer._meta.get_field("answer").max_length
        other_max_length = OtherVote._meta.get_field("answer").max_length

        for vote_data in votes.values():
            if not isinstance(vote_data, dict):
                continue
            open_answer = vote_data.get("open_answer") or ""
            other_choice_answer = vote_data.get("other_choice_answer") or ""
            if isinstance(open_answer, str) and len(open_answer) > open_max_length:
                raise ValidationError(
                    {
                        "open_answer": _(
                            "Answer must be at most %(max_length)d characters long."
                        )
                        % {"max_length": open_max_length}
                    }
                )
            if (
                isinstance(other_choice_answer, str)
                and len(other_choice_answer) > other_max_length
            ):
                raise ValidationError(
                    {
                        "other_choice_answer": _(
                            "Answer must be at most %(max_length)d characters long."
                        )
                        % {"max_length": other_max_length}
                    }
                )

    def save_vote(self, question, vote_data, creator, content_id):
        with transaction.atomic():
            # Lock the question so an editor's reset validation and destructive
            # cleanup cannot interleave with a vote that is being written.
            question = Question.objects.select_for_update().get(pk=question.pk)
            choices, other_choice_answer, open_answer = self.get_data(vote_data)

            if not question.is_open:
                self.validate_choices(question, choices)

            if question.is_open:
                self.clear_open_answer(question)
                if open_answer:
                    Answer.objects.create(
                        question=question,
                        answer=open_answer,
                        creator=creator,
                        content_id=content_id,
                    )
            else:
                self.clear_current_choices(question)
                for choice in choices:
                    vote = Vote.objects.create(
                        choice_id=choice.id, creator=creator, content_id=content_id
                    )
                    if choice.is_other_choice:
                        if other_choice_answer:
                            OtherVote.objects.create(
                                vote=vote, answer=other_choice_answer
                            )
                        else:
                            raise ValidationError(
                                {"choice": _("Please specify your answer.")}
                            )

    def get_data(self, vote_data):
        try:
            choices = [
                get_object_or_404(Choice, pk=choice_pk)
                for choice_pk in vote_data["choices"]
            ]
            other_choice_answer = vote_data["other_choice_answer"]
            open_answer = vote_data["open_answer"]
        except (ValueError, AttributeError):
            raise ValidationError()
        except KeyError as error:
            raise ParseError(detail=_("Key error for {}").format(str(error)))
        except Http404:
            raise NotFound(detail=_("Choice not found."))

        return choices, other_choice_answer, open_answer

    def get_question(self, id):
        return get_object_or_404(Question, pk=id)

    def clear_open_answer(self, question):
        if self.request.user.is_authenticated:
            Answer.objects.filter(
                question_id=question.id, creator=self.request.user
            ).delete()

    def clear_current_choices(self, question):
        if self.request.user.is_authenticated:
            Vote.objects.filter(
                choice__question_id=question.id, creator=self.request.user
            ).delete()

    def validate_mandatory_questions(self, votes_data, poll_pk):
        """Reject the vote if a mandatory question of the poll is not answered.

        Only the questions contained in the payload are replaced by a vote, so
        an existing answer stays valid if its question is not part of the
        payload. This allows participants to change a single answer later on
        without having to resend all the other answers.
        """
        votes_by_id = {}
        for key, value in votes_data.items():
            try:
                votes_by_id[str(int(key))] = value
            except (TypeError, ValueError):
                votes_by_id[str(key)] = value
        errors = {}
        for question in Question.objects.filter(poll_id=poll_pk, is_mandatory=True):
            key = str(question.pk)
            if key in votes_by_id:
                answered = self.is_question_answered(question, votes_by_id[key])
            else:
                answered = self.has_stored_answer(question)
            if not answered:
                errors[key] = [_("Please answer this question to continue.")]

        if errors:
            raise ValidationError(errors)

    def has_stored_answer(self, question):
        """Check whether the user already answered the question before.

        Guests cannot change their vote afterwards and submit a new content id
        for every request, so only authenticated users can have a stored
        answer that is still valid.
        """
        if not self.request.user.is_authenticated:
            return False

        if question.is_open:
            answers = Answer.objects.filter(
                question=question, creator=self.request.user
            ).values_list("answer", flat=True)
            return any(answer.strip() for answer in answers)

        votes = Vote.objects.filter(
            choice__question=question, creator=self.request.user
        )
        if not votes.exists():
            return False

        other_choice = question.get_other_option()
        if not other_choice:
            return True
        if votes.exclude(choice=other_choice).exists():
            return True
        other_answers = votes.filter(choice=other_choice).values_list(
            "other_vote__answer", flat=True
        )
        return any((answer or "").strip() for answer in other_answers)

    def is_question_answered(self, question, vote_data):
        if not isinstance(vote_data, dict):
            return False

        if question.is_open:
            open_answer = vote_data.get("open_answer")
            return isinstance(open_answer, str) and bool(open_answer.strip())

        other_choice_answer = vote_data.get("other_choice_answer")
        if other_choice_answer is not None and not isinstance(other_choice_answer, str):
            return False

        choices = vote_data.get("choices")
        if not isinstance(choices, list) or not choices:
            return False

        choice_ids = set()
        for choice in choices:
            try:
                choice_ids.add(int(choice))
            except (TypeError, ValueError):
                return False

        other_choice = question.get_other_option()
        if other_choice and other_choice.pk in choice_ids:
            # an "other" answer without text does not count as an answer
            return bool((other_choice_answer or "").strip())

        return True

    def validate_choices(self, question, choices):
        if len(choices) > len(set(choices)):
            raise ValidationError(detail=_("Duplicate choices detected."))

        elif len(choices) > 1 and (question.is_likert or not question.multiple_choice):
            raise ValidationError(detail=_("Multiple choice disabled for " "question."))

        for choice in choices:
            validators.choice_belongs_to_question(choice, question.pk)
