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
    payload["multiple_choice"] = True
    response = update_poll(apiclient, admin, poll, payload)

    assert response.status_code == status.HTTP_400_BAD_REQUEST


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

    assert response.status_code == status.HTTP_200_OK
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
    assert response.data["questions"][0]["reset_required"]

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
