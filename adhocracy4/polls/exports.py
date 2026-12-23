from collections import Counter
from collections import defaultdict

from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import pgettext
from rules.contrib.views import PermissionRequiredMixin

from adhocracy4.comments.models import Comment
from adhocracy4.exports import mixins as export_mixins
from adhocracy4.exports import views as export_views
from adhocracy4.polls import models as poll_models

User = get_user_model()


def _safe_worksheet_name(name):
    """Return a name that xlsxwriter accepts as an Excel worksheet name."""
    name = str(name)
    for char in "[]:*?/\\":
        name = name.replace(char, "-")
    name = name.strip("'")[:31]
    return name or "Likert summary"


class PollCommentExportView(
    PermissionRequiredMixin,
    export_mixins.ItemExportWithLinkMixin,
    export_mixins.ExportModelFieldsMixin,
    export_mixins.UserGeneratedContentExportMixin,
    export_mixins.ItemExportWithRatesMixin,
    export_mixins.CommentExportWithRepliesToMixin,
    export_views.BaseItemExportView,
):
    model = Comment

    fields = ["id", "comment", "created"]
    permission_required = "a4polls.change_poll"

    def get_permission_object(self):
        return self.module

    def get_queryset(self):
        comments = Comment.objects.filter(
            poll__module=self.module
        ) | Comment.objects.filter(parent_comment__poll__module=self.module)
        return comments

    def get_virtual_fields(self, virtual):
        virtual.setdefault("id", _("ID"))
        virtual.setdefault("comment", pgettext("noun", "Comment"))
        virtual.setdefault("created", _("Created"))
        return super().get_virtual_fields(virtual)

    @property
    def raise_exception(self):
        return self.request.user.is_authenticated


class PollExportView(PermissionRequiredMixin, export_views.BaseItemExportView):
    permission_required = "a4polls.change_poll"
    CHUNK_SIZE = 2000  # Optimal for most databases

    def dispatch(self, request, *args, **kwargs):
        """Initialise data structures before processing."""
        self._init_export_data()
        return super().dispatch(request, *args, **kwargs)

    def _init_export_data(self):
        """Load all required data including open answers."""
        if not hasattr(self, "_is_initialized"):
            self.poll = (
                poll_models.Poll.objects.filter(module=self.module)
                .select_related("module")
                .first()
            )

            # Load questions with choices and answers
            self.questions = self.poll.questions.prefetch_related(
                "choices",
                Prefetch(
                    "answers",
                    queryset=poll_models.Answer.objects.select_related("question"),
                ),
            ).all()

            # Load votes
            self._votes = list(
                poll_models.Vote.objects.filter(
                    choice__question__poll=self.poll
                ).select_related("choice", "choice__question")
            )

            # Load other votes
            self._other_votes_map = {
                ov.vote_id: ov.answer
                for ov in poll_models.OtherVote.objects.filter(
                    vote_id__in=[v.id for v in self._votes]
                )
            }

            # Count votes per choice for the Likert summary sheet.
            self._choice_counts = Counter(vote.choice_id for vote in self._votes)

            # Build lookup structures including answers
            self._build_lookup_structures()
            self._is_initialized = True

    def _build_lookup_structures(self):
        """Create lookup structures for votes AND answers."""
        self._user_votes = defaultdict(dict)
        self._user_answers = defaultdict(dict)

        # Process votes
        for vote in self._votes:
            user_key = (
                str(vote.creator_id) if vote.creator_id else f"anon_{vote.content_id}"
            )
            self._user_votes[user_key][vote.choice_id] = vote

        # Process answers (for open questions)
        for question in self.questions.filter(is_open=True):  # Only open questions
            for answer in question.answers.all():
                user_key = (
                    str(answer.creator_id)
                    if answer.creator_id
                    else f"anon_{answer.content_id}"
                )
                # Store with question.id as key
                self._user_answers[user_key][question.id] = answer

    def get_voters(self):
        """Get all unique voters in optimised way."""
        # Get all user keys from both structures
        user_keys = set(self._user_votes.keys()).union(set(self._user_answers.keys()))

        # Separate authenticated and anonymous
        user_ids = []
        anon_users = []

        for key in user_keys:
            if str(key).startswith("anon_"):
                anon_users.append(key.replace("anon_", ""))
            else:
                user_ids.append(int(key))

        # Bulk fetch users in single query
        user_objects = (
            {u.id: u for u in User.objects.filter(id__in=user_ids)} if user_ids else {}
        )

        # Return combined list
        return list(user_objects.values()) + anon_users

    def get_object_list(self):
        """Create optimised voter list with indexes."""
        voters = self.get_voters()
        return [(idx, voter) for idx, voter in enumerate(voters)]

    def get_virtual_fields(self, virtual):
        """Generate export fields with clear identifiers."""
        virtual = super().get_virtual_fields(virtual)
        virtual["voter_id"] = _("Voter ID")

        if not hasattr(self, "questions"):
            self._init_export_data()

        # For open questions
        for question in self.questions.filter(is_open=True):
            virtual[(question.id, True)] = f"(q{question.id}) {question.label}"

        # For choice questions
        for question in self.questions.filter(is_open=False):
            for choice in question.choices.all():
                virtual[(choice.id, False)] = (
                    f"(q{question.id}){question.label} - (c{choice.id}) {choice.label}"
                )
                if choice.is_other_choice:
                    virtual[(choice.id, True)] = (
                        f"(q{question.id}){question.label} - Other (specify)"
                    )

        return virtual

    def get_field_data(self, item, field):
        """Final corrected implementation that handles all cases properly."""
        index, voter = item

        # Handle voter ID
        if field == "voter_id":
            return str(index + 1) if hasattr(voter, "pk") else f"Anon{index + 1}"

        # Get unified user key
        user_key = str(voter.pk) if hasattr(voter, "pk") else f"anon_{voter}"

        field_id, is_text = field

        # First check if this is an open question answer
        if any(q.id == field_id and q.is_open for q in self.questions):
            answer = self._user_answers.get(user_key, {}).get(field_id)
            if is_text:
                return answer.answer if answer else ""
            return 1 if answer else 0

        # Then handle choice questions
        vote = self._user_votes.get(user_key, {}).get(field_id)
        if not is_text:
            return 1 if vote else 0
        return self._other_votes_map.get(vote.id, "") if vote else ""

    def get_permission_object(self):
        return self.module

    @property
    def raise_exception(self):
        return self.request.user.is_authenticated


class HumanReadablePollExportView(PollExportView):
    """Export poll answers as one readable column per question.

    In contrast to :class:`PollExportView`, which adds one binary column per
    answer option and prefixes every header with internal question and choice
    ids, this export consolidates each question into a single column:

    * single choice questions show the selected answer label,
    * multiple choice questions show a pipe separated list of labels,
    * "other" answers are combined with the free text ("Other: ..."),
    * open questions show the given free text.

    Questions without an answer stay empty and partial submissions are kept,
    so moderators can still review incomplete participation. Respondents are
    listed and numbered in the order in which they took part.
    """

    @property
    def _question_map(self):
        if not hasattr(self, "_questions_by_id"):
            self._questions_by_id = {q.id: q for q in self.questions}
        return self._questions_by_id

    def get_object_list(self):
        participants = []
        for voter in self.get_voters():
            user_key = str(voter.pk) if hasattr(voter, "pk") else f"anon_{voter}"
            participants.append((self._first_participation(user_key), user_key, voter))

        participants.sort(key=lambda participant: (participant[0], participant[1]))
        return [(index, voter) for index, (_, _, voter) in enumerate(participants)]

    def _first_participation(self, user_key):
        timestamps = [
            vote.created for vote in self._user_votes.get(user_key, {}).values()
        ]
        timestamps += [
            answer.created for answer in self._user_answers.get(user_key, {}).values()
        ]
        return min(timestamps, default=timezone.now())

    def get_virtual_fields(self, virtual):
        if not hasattr(self, "questions"):
            self._init_export_data()

        virtual["respondent"] = _("Respondent")
        for question in self.questions:
            virtual[question.id] = question.label

        return virtual

    def get_field_data(self, item, field):
        index, voter = item

        if field == "respondent":
            return self._respondent_label(index, voter)

        user_key = str(voter.pk) if hasattr(voter, "pk") else f"anon_{voter}"
        question = self._question_map.get(field)
        if question is None:
            return ""

        if question.is_open:
            answer = self._user_answers.get(user_key, {}).get(question.id)
            return answer.answer if answer else ""

        return self._choice_answer(user_key, question)

    def _respondent_label(self, index, voter):
        number = index + 1
        if hasattr(voter, "pk"):
            return _("Respondent %(number)s") % {"number": number}
        return _("Anonymous %(number)s") % {"number": number}

    def _choice_answer(self, user_key, question):
        is_likert = question.question_type == poll_models.Question.QuestionType.LIKERT
        likert_values = {}
        if is_likert:
            scale_number = 0
            for choice in question.choices.all():
                if choice.is_likert_no_answer:
                    likert_values[choice.id] = str(_("No answer"))
                else:
                    scale_number += 1
                    likert_values[choice.id] = scale_number

        selected = []
        for choice in question.choices.all():
            vote = self._user_votes.get(user_key, {}).get(choice.id)
            if not vote:
                continue

            if is_likert:
                selected.append(likert_values[choice.id])
            elif choice.is_other_choice:
                other_text = self._other_votes_map.get(vote.id, "")
                if other_text:
                    selected.append(_("Other: %(answer)s") % {"answer": other_text})
                else:
                    selected.append(_("Other"))
            else:
                selected.append(choice.label)

        if is_likert:
            if not selected:
                return ""
            if len(selected) == 1:
                return selected[0]
            return " | ".join(str(value) for value in selected)

        return " | ".join(selected)

    def get_likert_summary_rows(self):
        """Build the rows for the Likert summary worksheet."""
        if not hasattr(self, "questions"):
            self._init_export_data()

        rows = []
        likert_questions = [
            question
            for question in self.questions
            if question.question_type == poll_models.Question.QuestionType.LIKERT
        ]
        for question in likert_questions:
            scale_choices = [
                choice
                for choice in question.choices.all()
                if not choice.is_likert_no_answer
            ]
            no_answer_choice = next(
                (
                    choice
                    for choice in question.choices.all()
                    if choice.is_likert_no_answer
                ),
                None,
            )

            scale_total = sum(
                self._choice_counts.get(choice.id, 0) for choice in scale_choices
            )
            no_answer_total = (
                self._choice_counts.get(no_answer_choice.id, 0)
                if no_answer_choice
                else 0
            )
            answered_total = scale_total + no_answer_total

            rows.append([question.label, "", "", ""])
            rows.append(
                [
                    str(_("Scale point")),
                    str(_("Count")),
                    str(_("Share of scale answers")),
                    str(_("Share of all answers")),
                ]
            )
            for scale_number, choice in enumerate(scale_choices, start=1):
                count = self._choice_counts.get(choice.id, 0)
                share = (count / scale_total * 100) if scale_total else 0
                rows.append([scale_number, count, f"{share:.1f} %", ""])
            if no_answer_choice:
                share = (
                    (no_answer_total / answered_total * 100) if answered_total else 0
                )
                rows.append(
                    [
                        str(_("No answer")),
                        no_answer_total,
                        "",
                        f"{share:.1f} %",
                    ]
                )
            rows.append([str(_("Answered")), answered_total, "", ""])
            rows.append(["", "", "", ""])

        return rows

    def write_extra_worksheets(self, workbook):
        rows = self.get_likert_summary_rows()
        if not rows:
            return

        worksheet = workbook.add_worksheet(_safe_worksheet_name(_("Likert summary")))
        for row_index, row in enumerate(rows):
            for col_index, value in enumerate(row):
                worksheet.write(row_index, col_index, self._clean_field(value))
        worksheet.set_column(0, 0, 50)
        worksheet.set_column(1, 1, 12)
        worksheet.set_column(2, 2, 12)
