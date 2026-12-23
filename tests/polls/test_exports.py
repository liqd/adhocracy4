import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from adhocracy4.polls.exports import HumanReadablePollExportView
from adhocracy4.polls.exports import PollCommentExportView
from adhocracy4.polls.exports import PollExportView
from adhocracy4.ratings.models import Rating


@pytest.mark.django_db
def test_poll_comment_export_view(poll, comment_factory, rating_factory):

    comment_1 = comment_factory(content_object=poll)
    comment_2 = comment_factory(content_object=comment_1)
    rating_factory(content_object=comment_1, value=Rating.POSITIVE)
    rating_factory(content_object=comment_2, value=Rating.NEGATIVE)

    comment_export_view = PollCommentExportView(kwargs={"module": poll.module})

    header = comment_export_view.get_header()
    assert header == [
        "ID",
        "Comment",
        "Created",
        "Link",
        "Creator",
        "Positive ratings",
        "Negative ratings",
        "Reply to Comment",
    ]

    queryset = comment_export_view.get_queryset()
    assert queryset.count() == 2
    assert comment_1 in queryset
    assert comment_2 in queryset

    assert comment_export_view.get_field_data(comment_1, "ratings_positive") == 1
    assert comment_export_view.get_field_data(comment_1, "ratings_negative") == 0
    assert comment_export_view.get_field_data(comment_2, "ratings_negative") == 1
    assert (
        comment_export_view.get_field_data(comment_2, "replies_to_comment")
        == comment_1.id
    )


@pytest.mark.django_db
def test_poll_export_with_data(
    poll_factory, question_factory, choice_factory, vote_factory, answer_factory, user
):
    poll = poll_factory()
    choice_question = question_factory(poll=poll, label="Rate this")
    open_question = question_factory(poll=poll, is_open=True, label="Comments")

    choice = choice_factory(question=choice_question, label="Good")

    # Create test data
    vote_factory(choice=choice, creator=user)
    answer_factory(question=open_question, creator=user, answer="Nice poll!")

    # Initialize export
    export_view = PollExportView(kwargs={"module": poll.module})
    export_view.poll = poll
    export_view._init_export_data()

    # Verify export
    rows = list(export_view.export_rows())
    assert len(rows) == 1
    assert rows[0] == [
        "1",  # Voter ID
        "Nice poll!",  # Open answer
        1,  # "Good" selected (1)
    ]


@pytest.mark.django_db
def test_human_readable_poll_export(
    poll_factory,
    question_factory,
    open_question_factory,
    choice_factory,
    other_choice_factory,
    vote_factory,
    other_vote_factory,
    answer_factory,
    user,
):
    poll = poll_factory()
    single_question = question_factory(
        poll=poll, label="Was gefällt ihnen im Park am besten?", weight=1
    )
    multi_question = question_factory(
        poll=poll,
        label="Was sollen wir noch zusätzlich zum Park hinzufügen?",
        multiple_choice=True,
        weight=2,
    )
    open_question = open_question_factory(
        poll=poll, label="Was möchten sie uns noch sagen?", weight=3
    )

    wiese = choice_factory(question=single_question, label="Wiese", weight=1)
    single_other = other_choice_factory(
        question=single_question, label="other", weight=2
    )

    spielplatz = choice_factory(question=multi_question, label="Spielplatz", weight=1)
    skatepark = choice_factory(question=multi_question, label="Skatepark", weight=2)
    multi_other = other_choice_factory(question=multi_question, label="other", weight=3)

    # A registered respondent with a single, multiple (incl. other) and open answer
    vote_factory(choice=wiese, creator=user)
    vote_factory(choice=spielplatz, creator=user)
    vote_factory(choice=skatepark, creator=user)
    multi_other_vote = vote_factory(choice=multi_other, creator=user)
    other_vote_factory(vote=multi_other_vote, answer="Käsetheke")
    answer_factory(question=open_question, creator=user, answer="Danke für die Umfrage")

    # An anonymous respondent with only a single "other" answer
    anon_single_other_vote = vote_factory(
        choice=single_other, creator=None, content_id=uuid.uuid4()
    )
    other_vote_factory(vote=anon_single_other_vote, answer="das wetter")

    export_view = HumanReadablePollExportView(kwargs={"module": poll.module})
    export_view._init_export_data()

    assert export_view.get_header() == [
        "Respondent",
        single_question.label,
        multi_question.label,
        open_question.label,
    ]

    rows = list(export_view.export_rows())
    assert rows == [
        [
            "Respondent 1",
            "Wiese",
            "Spielplatz | Skatepark | Other: Käsetheke",
            "Danke für die Umfrage",
        ],
        [
            "Anonymous 2",
            "Other: das wetter",
            "",
            "",
        ],
    ]


@pytest.mark.django_db
def test_human_readable_poll_export_orders_by_participation(
    poll_factory,
    question_factory,
    choice_factory,
    vote_factory,
    user,
    another_user,
):
    poll = poll_factory()
    question = question_factory(poll=poll, label="Welche Farbe?")
    choice = choice_factory(question=question, label="Blau")

    base = timezone.now()
    # The registered user takes part first, the anonymous one second and the
    # second registered user last, independent of the database order.
    vote_factory(choice=choice, creator=user, created=base - timedelta(minutes=30))
    vote_factory(
        choice=choice,
        creator=None,
        content_id=uuid.uuid4(),
        created=base - timedelta(minutes=20),
    )
    vote_factory(
        choice=choice, creator=another_user, created=base - timedelta(minutes=10)
    )

    export_view = HumanReadablePollExportView(kwargs={"module": poll.module})
    export_view._init_export_data()

    rows = list(export_view.export_rows())
    assert [row[0] for row in rows] == [
        "Respondent 1",
        "Anonymous 2",
        "Respondent 3",
    ]


@pytest.mark.django_db
def test_human_readable_poll_export_likert_summary(
    poll_factory,
    likert_question_factory,
    likert_choice_factory,
    likert_no_answer_choice_factory,
    vote_factory,
    user_factory,
):
    poll = poll_factory()
    question = likert_question_factory(poll=poll, label="I like this poll")
    choices = [
        likert_choice_factory(question=question, label=label, weight=index)
        for index, label in enumerate(
            [
                "Strongly disagree",
                "Disagree",
                "Neither agree nor disagree",
                "Agree",
                "Strongly agree",
            ]
        )
    ]
    no_answer = likert_no_answer_choice_factory(
        question=question, label="No answer", weight=5
    )

    for _ in range(3):
        vote_factory(choice=choices[0], creator=user_factory())
    for _ in range(2):
        vote_factory(choice=choices[3], creator=user_factory())
    vote_factory(choice=no_answer, creator=user_factory())

    export_view = HumanReadablePollExportView(kwargs={"module": poll.module})
    export_view._init_export_data()

    assert export_view.get_header() == ["Respondent", "I like this poll"]
    rows = list(export_view.export_rows())
    assert len(rows) == 6
    values = [row[1] for row in rows]
    assert values.count(1) == 3
    assert values.count(4) == 2
    assert values.count("No answer") == 1

    summary = export_view.get_likert_summary_rows()
    assert summary[0] == ["I like this poll", "", "", ""]
    assert summary[1] == [
        "Scale point",
        "Count",
        "Share of scale answers",
        "Share of all answers",
    ]
    assert summary[2] == [1, 3, "60.0 %", ""]
    assert summary[3] == [2, 0, "0.0 %", ""]
    assert summary[4] == [3, 0, "0.0 %", ""]
    assert summary[5] == [4, 2, "40.0 %", ""]
    assert summary[6] == [5, 0, "0.0 %", ""]
    assert summary[7] == ["No answer", 1, "", "16.7 %"]
    assert summary[8] == ["Answered", 6, "", ""]


@pytest.mark.django_db
def test_human_readable_poll_export_adds_likert_summary_sheet(
    poll_factory, likert_question_factory, likert_choice_factory
):
    import io
    import zipfile

    import xlsxwriter

    poll = poll_factory()
    question = likert_question_factory(poll=poll, label="Likert question")
    for index in range(5):
        likert_choice_factory(
            question=question, label=f"Point {index + 1}", weight=index
        )

    export_view = HumanReadablePollExportView(kwargs={"module": poll.module})
    export_view._init_export_data()

    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {"in_memory": True})
    export_view.write_extra_worksheets(workbook)
    workbook.close()

    with zipfile.ZipFile(output) as archive:
        workbook_xml = archive.read("xl/workbook.xml").decode()

    assert "Likert summary" in workbook_xml


def test_safe_worksheet_name():
    from adhocracy4.polls.exports import _safe_worksheet_name

    assert _safe_worksheet_name("a" * 40) == "a" * 31
    assert _safe_worksheet_name("Likert/Summary:[x]") == "Likert-Summary--x-"
    assert _safe_worksheet_name("'quoted'") == "quoted"
    assert _safe_worksheet_name("'''") == "Likert summary"
