import pytest
from django.urls import reverse
from rest_framework import status

from adhocracy4.polls.models import Answer
from adhocracy4.polls.models import Choice
from adhocracy4.polls.models import Question
from adhocracy4.polls.models import Vote
from adhocracy4.polls.phases import VotingPhase
from tests.helpers import active_phase

LIKERT_LABELS = [
    "Strongly disagree",
    "Disagree",
    "Neither agree nor disagree",
    "Agree",
    "Strongly agree",
]


@pytest.fixture(autouse=True)
def enable_likert(settings):
    settings.A4_POLL_ENABLE_LIKERT = True


def likert_payload(question=None, no_answer=False, labels=None):
    labels = labels or LIKERT_LABELS
    choices = []
    existing_choices = (
        list(question.choices.order_by("weight", "id")) if question else []
    )
    for index, label in enumerate(labels):
        choice = {
            "label": label,
            "is_other_choice": False,
            "is_likert_no_answer": False,
        }
        if index < len(existing_choices):
            choice["id"] = existing_choices[index].pk
        choices.append(choice)
    if no_answer:
        existing_no_answer = (
            question.get_likert_no_answer_choice() if question else None
        )
        choice = {
            "label": "No answer",
            "is_other_choice": False,
            "is_likert_no_answer": True,
        }
        if existing_no_answer:
            choice["id"] = existing_no_answer.pk
        choices.append(choice)
    data = {
        "label": question.label if question else "I like this poll",
        "help_text": "",
        "questionType": "likert",
        "is_open": False,
        "multiple_choice": False,
        "is_likert": True,
        "is_confidential": False,
        "choices": choices,
    }
    if question:
        data["id"] = question.pk
    return data


def update_poll(apiclient, admin, poll, question_data):
    apiclient.force_authenticate(user=admin)
    return apiclient.put(
        reverse("polls-detail", kwargs={"pk": poll.pk}),
        {"questions": [question_data]},
        format="json",
    )


@pytest.mark.django_db
def test_question_is_likert_defaults_to_false(question_factory, poll_factory):
    question = question_factory(poll=poll_factory())

    assert question.is_likert is False
    assert Question._meta.get_field("is_likert").default is False
    assert Choice._meta.get_field("is_likert_no_answer").default is False


@pytest.mark.django_db
def test_question_type_property(
    question_factory, poll_factory, likert_question_factory
):
    poll = poll_factory()
    single = question_factory(poll=poll)
    multiple = question_factory(poll=poll, multiple_choice=True)
    open_question = question_factory(poll=poll, is_open=True)
    likert = likert_question_factory(poll=poll)

    assert single.question_type == Question.QuestionType.SINGLE
    assert multiple.question_type == Question.QuestionType.MULTIPLE
    assert open_question.question_type == Question.QuestionType.OPEN
    assert likert.question_type == Question.QuestionType.LIKERT


@pytest.mark.django_db
def test_is_likert_in_poll_response(apiclient, poll_factory, likert_question_factory):
    poll = poll_factory()
    likert_question_factory(poll=poll)

    apiclient.force_authenticate(user=poll.creator)
    response = apiclient.get(
        reverse("polls-detail", kwargs={"pk": poll.pk}), format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["questions"][0]["is_likert"] is True
    assert response.data["questions"][0]["questionType"] == "likert"


@pytest.mark.django_db
def test_admin_can_create_likert_question(apiclient, admin, poll_factory):
    poll = poll_factory()
    response = update_poll(apiclient, admin, poll, likert_payload(no_answer=True))

    assert response.status_code == status.HTTP_200_OK
    question = Question.objects.get(poll=poll)
    assert question.is_likert is True
    assert question.question_type == Question.QuestionType.LIKERT
    assert question.choices.count() == 6
    assert question.likert_scale_choices.count() == 5
    assert question.get_likert_no_answer_choice() is not None
    assert (
        list(question.likert_scale_choices.values_list("label", flat=True))
        == LIKERT_LABELS
    )


@pytest.mark.django_db
def test_likert_requires_exactly_five_scale_points(apiclient, admin, poll_factory):
    poll = poll_factory()
    response = update_poll(
        apiclient, admin, poll, likert_payload(labels=LIKERT_LABELS[:4])
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "is_likert" in response.data["questions"][0]


@pytest.mark.django_db
def test_likert_rejects_other_choice(apiclient, admin, poll_factory):
    poll = poll_factory()
    payload = likert_payload()
    payload["choices"][0]["is_other_choice"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "is_likert" in response.data["questions"][0]


@pytest.mark.django_db
def test_likert_rejects_multiple_choice_flag(apiclient, admin, poll_factory):
    poll = poll_factory()
    payload = likert_payload()
    payload.pop("questionType")
    payload["multiple_choice"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_likert_accepts_explicit_type_with_stale_flags(apiclient, admin, poll_factory):
    poll = poll_factory()
    payload = likert_payload()
    payload["multiple_choice"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK
    question = Question.objects.get(poll=poll)
    assert question.is_likert is True
    assert question.multiple_choice is False


@pytest.mark.django_db
def test_vote_on_likert_scale_point(
    user, apiclient, poll_factory, likert_question_factory, likert_choice_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll, is_mandatory=True)
    choice = likert_choice_factory(question=question)

    apiclient.force_authenticate(user=user)
    data = {
        "votes": {
            question.pk: {
                "choices": [choice.pk],
                "other_choice_answer": "",
                "open_answer": "",
            }
        }
    }

    with active_phase(poll.module, VotingPhase):
        response = apiclient.post(
            reverse("polls-vote", kwargs={"pk": poll.pk}), data, format="json"
        )

    assert response.status_code == status.HTTP_201_CREATED
    assert Vote.objects.filter(choice=choice, creator=user).count() == 1


@pytest.mark.django_db
def test_vote_on_likert_rejects_multiple_points(
    user, apiclient, poll_factory, likert_question_factory, likert_choice_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choice1 = likert_choice_factory(question=question)
    choice2 = likert_choice_factory(question=question)

    apiclient.force_authenticate(user=user)
    data = {
        "votes": {
            question.pk: {
                "choices": [choice1.pk, choice2.pk],
                "other_choice_answer": "",
                "open_answer": "",
            }
        }
    }

    with active_phase(poll.module, VotingPhase):
        response = apiclient.post(
            reverse("polls-vote", kwargs={"pk": poll.pk}), data, format="json"
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert Vote.objects.count() == 0


@pytest.mark.django_db
def test_likert_mandatory_accepts_no_answer(
    user,
    apiclient,
    poll_factory,
    likert_question_factory,
    likert_no_answer_choice_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll, is_mandatory=True)
    no_answer_choice = likert_no_answer_choice_factory(question=question)

    apiclient.force_authenticate(user=user)
    data = {
        "votes": {
            question.pk: {
                "choices": [no_answer_choice.pk],
                "other_choice_answer": "",
                "open_answer": "",
            }
        }
    }

    with active_phase(poll.module, VotingPhase):
        response = apiclient.post(
            reverse("polls-vote", kwargs={"pk": poll.pk}), data, format="json"
        )

    assert response.status_code == status.HTTP_201_CREATED
    assert Vote.objects.count() == 1


@pytest.mark.django_db
def test_likert_mandatory_rejects_empty_answer(
    user, apiclient, poll_factory, likert_question_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll, is_mandatory=True)

    apiclient.force_authenticate(user=user)
    data = {
        "votes": {
            question.pk: {
                "choices": [],
                "other_choice_answer": "",
                "open_answer": "",
            }
        }
    }

    with active_phase(poll.module, VotingPhase):
        response = apiclient.post(
            reverse("polls-vote", kwargs={"pk": poll.pk}), data, format="json"
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert str(question.pk) in response.data
    assert Vote.objects.count() == 0


@pytest.mark.django_db
def test_changing_likert_labels_keeps_votes(
    user,
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choices = [
        likert_choice_factory(question=question, label=label) for label in LIKERT_LABELS
    ]
    vote = vote_factory(choice=choices[3], creator=user)

    new_labels = [f"{label} (new)" for label in LIKERT_LABELS]
    response = update_poll(
        apiclient, admin, poll, likert_payload(question, labels=new_labels)
    )

    assert response.status_code == status.HTTP_200_OK
    assert Vote.objects.filter(pk=vote.pk).exists()
    assert Vote.objects.get(pk=vote.pk).choice_id == choices[3].pk
    assert (
        list(question.choices.order_by("weight", "id").values_list("label", flat=True))
        == new_labels
    )


@pytest.mark.django_db
def test_removing_likert_no_answer_with_votes_requires_reset(
    user,
    user_factory,
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    likert_no_answer_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choices = [
        likert_choice_factory(question=question, label=label, weight=index)
        for index, label in enumerate(LIKERT_LABELS)
    ]
    no_answer = likert_no_answer_choice_factory(question=question, weight=5)
    scale_vote = vote_factory(choice=choices[0], creator=user)
    no_answer_vote = vote_factory(choice=no_answer, creator=user_factory())

    payload = likert_payload(question)

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Removing answer options" in str(response.data)
    assert response.data["questions"][0]["reset_required"]
    assert Choice.objects.filter(pk=no_answer.pk).exists()
    assert Vote.objects.filter(pk=no_answer_vote.pk).exists()

    payload["reset_answers"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK, response.data
    assert not Choice.objects.filter(pk=no_answer.pk).exists()
    assert not Vote.objects.filter(pk=no_answer_vote.pk).exists()
    assert Vote.objects.filter(pk=scale_vote.pk).exists()


@pytest.mark.django_db
def test_replacing_likert_scale_choice_with_votes_requires_reset(
    user,
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choices = [
        likert_choice_factory(question=question, label=label, weight=index)
        for index, label in enumerate(LIKERT_LABELS)
    ]
    vote = vote_factory(choice=choices[0], creator=user)

    payload = likert_payload(question)
    payload["choices"][0].pop("id")
    payload["choices"][0]["label"] = "Replacement"

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["questions"][0]["reset_required"]
    assert Choice.objects.filter(pk=choices[0].pk).exists()
    assert Vote.objects.filter(pk=vote.pk).exists()

    payload["reset_answers"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK, response.data
    assert not Choice.objects.filter(pk=choices[0].pk).exists()
    assert not Vote.objects.filter(pk=vote.pk).exists()
    assert question.likert_scale_choices.count() == 5


@pytest.mark.django_db
def test_switch_open_question_to_likert_removes_open_answers(
    user,
    apiclient,
    admin,
    poll_factory,
    open_question_factory,
    answer_factory,
):
    poll = poll_factory()
    question = open_question_factory(poll=poll)
    answer_factory(question=question, creator=user, answer="Old answer")
    assert Answer.objects.filter(question=question).count() == 1

    payload = likert_payload(question)
    payload["reset_answers"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK
    question.refresh_from_db()
    assert question.is_likert is True
    assert Answer.objects.filter(question=question).count() == 0


@pytest.mark.django_db
def test_switch_likert_question_to_open_removes_choices(
    apiclient, admin, poll_factory, likert_question_factory, likert_choice_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    likert_choice_factory(question=question)
    assert question.choices.count() == 1

    data = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "open",
        "is_open": True,
        "multiple_choice": False,
        "is_likert": False,
        "choices": [],
    }
    response = update_poll(apiclient, admin, poll, data)

    assert response.status_code == status.HTTP_200_OK
    question.refresh_from_db()
    assert question.is_open is True
    assert question.question_type == Question.QuestionType.OPEN
    assert question.choices.count() == 0


@pytest.mark.django_db
def test_legacy_update_preserves_likert_no_answer_flag(
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    likert_no_answer_choice_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)
    no_answer = likert_no_answer_choice_factory(question=question, weight=5)

    payload = likert_payload(question, no_answer=True)
    payload.pop("questionType", None)
    payload.pop("is_likert", None)
    for choice in payload["choices"]:
        choice.pop("is_likert_no_answer", None)

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK, response.data
    no_answer.refresh_from_db()
    assert no_answer.is_likert_no_answer is True
    assert question.likert_scale_choices.count() == 5


@pytest.mark.django_db
def test_type_change_with_responses_requires_reset(
    user,
    apiclient,
    admin,
    poll_factory,
    question_factory,
    choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = question_factory(poll=poll, multiple_choice=True)
    choices = [choice_factory(question=question) for _ in range(2)]
    vote_factory(choice=choices[0], creator=user)

    payload = likert_payload()
    payload["id"] = question.pk
    payload["label"] = question.label

    response = update_poll(apiclient, admin, poll, payload)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "is_likert" in response.data["questions"][0]
    reset_required = response.data["questions"][0]["reset_required"]
    assert isinstance(reset_required, list) and reset_required

    payload["reset_answers"] = "false"
    response = update_poll(apiclient, admin, poll, payload)
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    payload["reset_answers"] = True
    response = update_poll(apiclient, admin, poll, payload)
    assert response.status_code == status.HTTP_200_OK
    question.refresh_from_db()
    assert question.is_likert is True
    assert Vote.objects.filter(choice__question=question).count() == 0


@pytest.mark.django_db
def test_likert_rejects_duplicate_choice_ids(
    apiclient, admin, poll_factory, likert_question_factory, likert_choice_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)

    payload = likert_payload(question)
    payload["choices"][1]["id"] = payload["choices"][0]["id"]

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Duplicate" in str(response.data)


@pytest.mark.django_db
def test_legacy_update_clears_no_answer_flag_when_leaving_likert(
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    likert_no_answer_choice_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)
    no_answer = likert_no_answer_choice_factory(question=question, weight=5)

    choices = [
        {"id": choice.pk, "label": choice.label, "is_other_choice": False}
        for choice in question.choices.order_by("weight", "id")
    ]
    data = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "single",
        "is_open": False,
        "multiple_choice": False,
        "choices": choices,
    }

    response = update_poll(apiclient, admin, poll, data)

    assert response.status_code == status.HTTP_200_OK
    no_answer.refresh_from_db()
    assert no_answer.is_likert_no_answer is False


@pytest.mark.django_db
def test_has_responses_for_editors_when_results_hidden(
    apiclient,
    admin,
    user,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory(hide_results_until_finished=True)
    question = likert_question_factory(poll=poll)
    choice = likert_choice_factory(question=question)
    vote_factory(choice=choice, creator=user)

    url = reverse("polls-detail", kwargs={"pk": poll.pk})

    apiclient.force_authenticate(user=admin)
    response = apiclient.get(url, format="json")
    assert response.status_code == status.HTTP_200_OK
    data = response.data["questions"][0]
    assert data["hasResponses"] is True
    assert data["totalVoteCount"] == 0

    apiclient.force_authenticate(user=user)
    response = apiclient.get(url, format="json")
    assert response.status_code == status.HTTP_200_OK
    assert response.data["questions"][0]["hasResponses"] is False


@pytest.mark.django_db
def test_question_update_rejects_question_from_another_poll(
    apiclient,
    admin,
    user,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    other_poll = poll_factory()
    other_question = likert_question_factory(poll=other_poll)
    other_choice = likert_choice_factory(question=other_question)
    vote = vote_factory(choice=other_choice, creator=user)

    response = update_poll(apiclient, admin, poll, likert_payload(other_question))

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not belong" in str(response.data)
    other_question.refresh_from_db()
    assert other_question.poll_id == other_poll.pk
    assert Vote.objects.filter(pk=vote.pk).exists()


@pytest.mark.django_db
def test_reset_answers_deletes_votes_when_converting_choice_to_likert(
    apiclient,
    admin,
    user,
    poll_factory,
    question_factory,
    choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = question_factory(poll=poll, multiple_choice=True)
    choices = [choice_factory(question=question) for _ in range(2)]
    vote_factory(choice=choices[0], creator=user)

    payload = likert_payload(question)
    payload["reset_answers"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK
    assert Vote.objects.filter(choice__question=question).count() == 0


@pytest.mark.django_db
def test_reset_answers_deletes_votes_when_converting_likert_to_single(
    apiclient,
    admin,
    user,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choices = [likert_choice_factory(question=question) for _ in range(5)]
    vote_factory(choice=choices[0], creator=user)

    data = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "single",
        "is_open": False,
        "multiple_choice": False,
        "reset_answers": True,
        "choices": [
            {"id": choice.pk, "label": choice.label, "is_other_choice": False}
            for choice in question.choices.order_by("weight", "id")
        ],
    }
    response = update_poll(apiclient, admin, poll, data)

    assert response.status_code == status.HTTP_200_OK
    assert Vote.objects.filter(choice__question=question).count() == 0


@pytest.mark.django_db
def test_question_update_rolls_back_cleanup_on_later_save_error(
    apiclient,
    admin,
    user,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    question_factory,
    choice_factory,
    vote_factory,
):
    import base64
    from io import BytesIO
    from unittest.mock import patch

    from PIL import Image
    from rest_framework import serializers

    from adhocracy4.polls.services import PollUpdateService

    poll = poll_factory()
    likert_question = likert_question_factory(poll=poll)
    likert_choices = [likert_choice_factory(question=likert_question) for _ in range(5)]
    vote = vote_factory(choice=likert_choices[0], creator=user)

    other_question = question_factory(poll=poll)
    other_choice = choice_factory(question=other_question)

    image = Image.new("RGB", (1500, 600), color="red")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    image_base64 = (
        "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    )

    likert_data = {
        "id": likert_question.pk,
        "label": likert_question.label,
        "help_text": "",
        "questionType": "open",
        "is_open": True,
        "multiple_choice": False,
        "reset_answers": True,
        "choices": [],
    }
    other_data = {
        "id": other_question.pk,
        "label": other_question.label,
        "help_text": "",
        "questionType": "single",
        "is_open": False,
        "multiple_choice": False,
        "choices": [
            {
                "id": other_choice.pk,
                "label": other_choice.label,
                "is_other_choice": False,
            }
        ],
        "image_base64": image_base64,
        "image_alt_text": "Alt text",
    }
    original_handle_image = PollUpdateService._handle_question_image

    def failing_handle_image(self, question_instance, image_data):
        if image_data:
            raise serializers.ValidationError({"image_base64": ["boom"]})
        return original_handle_image(self, question_instance, image_data)

    with patch.object(
        PollUpdateService, "_handle_question_image", failing_handle_image
    ):
        apiclient.force_authenticate(user=admin)
        response = apiclient.put(
            reverse("polls-detail", kwargs={"pk": poll.pk}),
            {"questions": [likert_data, other_data]},
            format="json",
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    likert_question.refresh_from_db()
    assert likert_question.is_likert is True
    assert likert_question.choices.count() == 5
    assert Vote.objects.filter(pk=vote.pk).exists()


@pytest.mark.django_db
def test_non_likert_rejects_no_answer_flag(
    apiclient, admin, poll_factory, question_factory, choice_factory
):
    poll = poll_factory()
    question = question_factory(poll=poll)
    choice = choice_factory(question=question)

    payload = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "single",
        "is_open": False,
        "multiple_choice": False,
        "choices": [
            {
                "id": choice.pk,
                "label": choice.label,
                "is_other_choice": False,
                "is_likert_no_answer": True,
            }
        ],
    }
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "choices" in response.data["questions"][0]


@pytest.mark.django_db
def test_likert_to_single_without_choices_clears_no_answer_flag(
    admin,
    poll_factory,
    likert_question_factory,
    likert_no_answer_choice_factory,
):
    from unittest.mock import Mock

    from adhocracy4.polls.services import PollUpdateService

    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    no_answer = likert_no_answer_choice_factory(question=question)

    service = PollUpdateService(poll, Mock(user=admin))
    service.save_questions(
        [
            {
                "id": question.pk,
                "label": question.label,
                "help_text": "",
                "questionType": "single",
                "is_open": False,
                "multiple_choice": False,
            }
        ]
    )

    no_answer.refresh_from_db()
    assert no_answer.is_likert_no_answer is False


@pytest.mark.django_db
def test_rejects_choice_from_another_question(
    apiclient, admin, poll_factory, question_factory, choice_factory
):
    poll = poll_factory()
    question = question_factory(poll=poll)
    other_question = question_factory(poll=poll)
    other_choice = choice_factory(question=other_question)

    payload = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "single",
        "is_open": False,
        "multiple_choice": False,
        "choices": [
            {
                "id": other_choice.pk,
                "label": "stolen",
                "is_other_choice": False,
            }
        ],
    }
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "choices" in response.data["questions"][0]
    other_choice.refresh_from_db()
    assert other_choice.question_id == other_question.pk


@pytest.mark.django_db
def test_invalid_question_does_not_persist_poll_settings(
    apiclient, admin, poll_factory
):
    poll = poll_factory()
    payload = likert_payload(labels=LIKERT_LABELS[:4])

    apiclient.force_authenticate(user=admin)
    response = apiclient.put(
        reverse("polls-detail", kwargs={"pk": poll.pk}),
        {
            "hide_results_until_finished": True,
            "questions": [payload],
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    poll.refresh_from_db()
    assert poll.hide_results_until_finished is False


def test_as_bool_normalizes_legacy_strings():
    from adhocracy4.polls.services import _as_bool

    assert _as_bool("False") is False
    assert _as_bool("true") is True
    assert _as_bool(False) is False
    assert _as_bool(True) is True


@pytest.mark.django_db
def test_settings_patch_preserves_allow_unregistered(apiclient, admin, poll_factory):
    poll = poll_factory()
    poll.allow_unregistered_users = True
    poll.save()

    apiclient.force_authenticate(user=admin)
    response = apiclient.patch(
        reverse("polls-detail", kwargs={"pk": poll.pk}),
        {"hide_results_until_finished": True},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    poll.refresh_from_db()
    assert poll.allow_unregistered_users is True
    assert poll.hide_results_until_finished is True


@pytest.mark.django_db
def test_likert_legacy_string_choice_ids_preserve_no_answer_flag(
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    likert_no_answer_choice_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)
    no_answer = likert_no_answer_choice_factory(question=question, weight=5)

    payload = likert_payload(question, no_answer=True)
    for choice in payload["choices"]:
        choice["id"] = str(choice["id"])
        choice.pop("is_likert_no_answer", None)

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_200_OK, response.data
    no_answer.refresh_from_db()
    assert no_answer.is_likert_no_answer is True
    assert question.likert_scale_choices.count() == 5


@pytest.mark.django_db
def test_same_type_reset_retry_does_not_delete_new_answers(
    apiclient,
    admin,
    user,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    vote_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    choices = [likert_choice_factory(question=question) for _ in range(5)]
    vote_factory(choice=choices[0], creator=user)

    data = {
        "id": question.pk,
        "label": question.label,
        "help_text": "",
        "questionType": "open",
        "is_open": True,
        "multiple_choice": False,
        "reset_answers": True,
        "choices": [],
    }
    response = update_poll(apiclient, admin, poll, data)
    assert response.status_code == status.HTTP_200_OK
    question.refresh_from_db()
    assert question.is_open is True

    answer = Answer.objects.create(question=question, answer="New answer", creator=user)
    response = update_poll(apiclient, admin, poll, data)
    assert response.status_code == status.HTTP_200_OK
    assert Answer.objects.filter(pk=answer.pk).exists()


@pytest.mark.django_db
def test_likert_rejects_duplicate_string_and_numeric_choice_ids(
    apiclient, admin, poll_factory, likert_question_factory, likert_choice_factory
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)

    payload = likert_payload(question)
    payload["choices"][1]["id"] = str(payload["choices"][0]["id"])

    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_disabled_likert_flag_rejects_new_likert_question(
    settings, apiclient, admin, poll_factory
):
    settings.A4_POLL_ENABLE_LIKERT = False
    poll = poll_factory()
    response = update_poll(apiclient, admin, poll, likert_payload())

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Likert scale questions are not enabled." in str(response.data)
    assert Question.objects.filter(poll=poll).count() == 0


@pytest.mark.django_db
def test_disabled_likert_flag_rejects_conversion_to_likert(
    settings, apiclient, admin, poll_factory, question_factory, choice_factory
):
    settings.A4_POLL_ENABLE_LIKERT = False
    poll = poll_factory()
    question = question_factory(poll=poll)
    for _ in range(5):
        choice_factory(question=question)

    payload = likert_payload(question)
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Likert scale questions are not enabled." in str(response.data)
    question.refresh_from_db()
    assert question.is_likert is False


@pytest.mark.django_db
def test_disabled_likert_flag_allows_editing_existing_likert_question(
    settings,
    apiclient,
    admin,
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
):
    settings.A4_POLL_ENABLE_LIKERT = False
    poll = poll_factory()
    question = likert_question_factory(poll=poll)
    for index, label in enumerate(LIKERT_LABELS):
        likert_choice_factory(question=question, label=label, weight=index)

    new_labels = [f"{label} (new)" for label in LIKERT_LABELS]
    response = update_poll(
        apiclient, admin, poll, likert_payload(question, labels=new_labels)
    )

    assert response.status_code == status.HTTP_200_OK, response.data
    question.refresh_from_db()
    assert question.is_likert is True
    assert (
        list(question.choices.order_by("weight", "id").values_list("label", flat=True))
        == new_labels
    )


@pytest.mark.django_db
def test_choice_rejects_multiple_likert_no_answer_options(
    likert_question_factory, likert_no_answer_choice_factory
):
    from django.core.exceptions import ValidationError

    question = likert_question_factory()
    likert_no_answer_choice_factory(question=question, weight=5)
    duplicate = Choice(
        question=question,
        label="No answer again",
        is_likert_no_answer=True,
        weight=6,
    )

    with pytest.raises(ValidationError) as exc_info:
        duplicate.save()

    assert "is_likert_no_answer" in exc_info.value.message_dict


@pytest.mark.django_db
def test_validate_questions_loads_existing_questions_and_choices_once(
    admin,
    poll_factory,
    question_factory,
    choice_factory,
):
    from unittest.mock import Mock

    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from adhocracy4.polls.services import PollUpdateService

    poll = poll_factory()
    questions = [question_factory(poll=poll) for _ in range(3)]
    choices = [choice_factory(question=question) for question in questions]

    def payload(question, choice):
        return {
            "id": question.pk,
            "label": question.label,
            "help_text": "",
            "questionType": "single",
            "is_open": False,
            "multiple_choice": False,
            "is_confidential": False,
            "choices": [
                {
                    "id": choice.pk,
                    "label": choice.label,
                    "is_other_choice": False,
                }
            ],
        }

    one_payload = [payload(questions[0], choices[0])]
    many_payload = [
        payload(question, choice) for question, choice in zip(questions, choices)
    ]

    with CaptureQueriesContext(connection) as one_queries:
        PollUpdateService(poll, Mock(user=admin)).validate_questions(one_payload)
    with CaptureQueriesContext(connection) as many_queries:
        PollUpdateService(poll, Mock(user=admin)).validate_questions(many_payload)

    assert len(one_queries) == 2
    assert len(many_queries) == len(one_queries)
