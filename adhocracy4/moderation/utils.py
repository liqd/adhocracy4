import re
from collections import defaultdict

from django.apps import apps
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import FieldDoesNotExist
from django.db.models import CharField
from django.db.models import Count
from django.db.models import Max
from django.db.models import Min
from django.db.models import OuterRef
from django.db.models import Q
from django.db.models import Subquery
from django.db.models import Value
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext as _

from adhocracy4 import transforms
from adhocracy4.comments.models import Comment
from adhocracy4.projects.models import Project
from adhocracy4.reports.models import Report

TRUNCATE_LENGTH = 500

STATE_ALL = "all"
STATE_READ = "read"
STATE_RESOLVED = "resolved"
STATE_UNREAD = "unread"
STATES = (STATE_ALL, STATE_UNREAD, STATE_RESOLVED, STATE_READ)

CONTENT_TYPE_ALL = "all"
CONTENT_TYPE_COMMENTS = "comments"
CONTENT_TYPE_ITEMS = "items"
CONTENT_TYPES = (CONTENT_TYPE_ALL, CONTENT_TYPE_COMMENTS, CONTENT_TYPE_ITEMS)

ORDERING_NEWEST = "newest"
ORDERING_OLDEST = "oldest"
ORDERINGS = (ORDERING_NEWEST, ORDERING_OLDEST)


def get_item_models():
    """Return the models configured as moderatable items."""
    itemables = getattr(settings, "A4_MODERATION_ITEMABLES", ())
    return [
        apps.get_model(app_label, model_name) for app_label, model_name in itemables
    ]


def get_moderated_projects(user):
    """Return all projects the user is allowed to moderate."""
    if not user or not user.is_authenticated:
        return Project.objects.none()

    if user.is_superuser:
        return Project.objects.select_related(
            "organisation", "administrative_district"
        ).order_by("name")

    query = Q(moderators=user) | Q(group__in=user.groups.all())

    # Discovery must match is_context_initiator/has_initiator. The default
    # organisation implementation exposes organisation_set; swapped models may
    # expose `organisations` instead. If neither exists, fall back to the same
    # has_initiator check as the access rule (slower, but keeps discovery and
    # access in sync).
    initiator_organisations = getattr(user, "organisation_set", None)
    if initiator_organisations is None:
        initiator_organisations = getattr(user, "organisations", None)
    if initiator_organisations is not None:
        if hasattr(initiator_organisations, "all"):
            initiator_organisations = initiator_organisations.all()
        query |= Q(organisation__in=initiator_organisations)
    elif user.is_staff:
        # The default organisation implementation treats staff as initiators.
        return Project.objects.select_related(
            "organisation", "administrative_district"
        ).order_by("name")
    else:
        organisation_model = apps.get_model(settings.A4_ORGANISATIONS_MODEL)
        organisation_ids = [
            organisation.pk
            for organisation in organisation_model.objects.all()
            if organisation.has_initiator(user)
        ]
        if organisation_ids:
            query |= Q(organisation_id__in=organisation_ids)

    return (
        Project.objects.filter(query)
        .select_related("organisation", "administrative_district")
        .distinct()
        .order_by("name")
    )


def user_moderates_any_project(user):
    return get_moderated_projects(user).exists()


def is_comment_item(item):
    """Return if the item is a comment."""
    return isinstance(item, Comment)


def is_reply_comment(item):
    """Return if the comment is a reply to another comment."""
    if not isinstance(item, Comment):
        return False
    comment_ct = ContentType.objects.get_for_model(Comment)
    return item.content_type_id == comment_ct.id


def supports_feedback(item):
    """Return if feedback can be given for the item.

    Comments do not have official feedback fields. Feedback for a comment is
    stored as a child comment instead. Replies cannot receive feedback, since
    the discussion has only one reply level.
    """
    if isinstance(item, Comment):
        return not is_reply_comment(item)
    field_names = {field.name for field in item._meta.get_fields()}
    return "moderator_status" in field_names or "moderator_feedback_text" in field_names


def _filter_state(queryset, state):
    if state == STATE_RESOLVED:
        return queryset.filter(is_resolved=True)
    if state == STATE_READ:
        return queryset.filter(is_reviewed=True, is_resolved=False)
    if state == STATE_UNREAD:
        return queryset.filter(is_resolved=False)
    return queryset


def _comment_base_queryset(project_ids):
    return (
        Comment.objects.filter(project_id__in=project_ids)
        .exclude(is_moderation_feedback=True)
        .exclude(is_removed=True)
        .exclude(is_censored=True)
    )


def _comment_rows(project, state):
    comments = _comment_base_queryset([project.pk])
    comments = _filter_state(comments, state)
    return (
        comments.annotate(
            item_type=Value(Comment._meta.label_lower, output_field=CharField())
        )
        .values("pk", "created", "item_type")
        .order_by()
    )


def _item_base_queryset(model, project_ids):
    return model.objects.filter(module__project_id__in=project_ids)


def _item_rows(model, project, state):
    items = _item_base_queryset(model, [project.pk])
    items = _filter_state(items, state)
    return (
        items.annotate(
            item_type=Value(model._meta.label_lower, output_field=CharField())
        )
        .values("pk", "created", "item_type")
        .order_by()
    )


def get_moderation_queryset(
    project,
    content_type=CONTENT_TYPE_ALL,
    state=STATE_ALL,
    ordering=ORDERING_NEWEST,
):
    """Return a union of comments and items for a project.

    The result is a queryset of rows with the columns ``pk``, ``created``
    and ``item_type`` so it can be paginated and sorted in the database.
    """
    row_sets = []
    if content_type in (CONTENT_TYPE_ALL, CONTENT_TYPE_COMMENTS):
        row_sets.append(_comment_rows(project, state))
    if content_type in (CONTENT_TYPE_ALL, CONTENT_TYPE_ITEMS):
        for model in get_item_models():
            row_sets.append(_item_rows(model, project, state))

    if not row_sets:
        return Comment.objects.none()

    rows = row_sets[0]
    if len(row_sets) > 1:
        rows = rows.union(*row_sets[1:], all=True)

    if ordering == ORDERING_OLDEST:
        return rows.order_by("created", "pk")
    return rows.order_by("-created", "-pk")


def _related_fields(model):
    related = ["creator", "module__project"]
    field_names = {field.name for field in model._meta.get_fields()}
    if "moderator_feedback_text" in field_names:
        related.append("moderator_feedback_text")
    return related


def _prime_content_object_caches(comments):
    """Batch-load generic content objects used by comment links and parents."""
    comments = list(comments)
    if not comments:
        return

    targets = defaultdict(set)
    for comment in comments:
        if comment.content_type_id and comment.object_pk:
            targets[comment.content_type_id].add(comment.object_pk)

    parent_comments = []
    for content_type_id, pks in targets.items():
        content_type = ContentType.objects.get_for_id(content_type_id)
        model = content_type.model_class()
        if model is None:
            continue
        objects = model.objects.filter(pk__in=pks)
        if issubclass(model, Comment):
            objects = objects.select_related("creator")
        else:
            try:
                model._meta.get_field("module")
            except FieldDoesNotExist:
                pass
            else:
                objects = objects.select_related("module__project")
        objects_by_pk = {obj.pk: obj for obj in objects}
        for comment in comments:
            if comment.content_type_id != content_type_id:
                continue
            target = objects_by_pk.get(comment.object_pk)
            if target is None:
                continue
            comment._state.fields_cache["content_object"] = target
            if isinstance(target, Comment):
                parent_comments.append(target)

    if parent_comments:
        _prime_content_object_caches(parent_comments)


def resolve_moderation_items(rows):
    """Load the objects referenced by moderation rows in bulk."""
    rows = list(rows)
    pks_by_type = defaultdict(list)
    for row in rows:
        pks_by_type[row["item_type"]].append(row["pk"])

    objects = {}
    comment_label = Comment._meta.label_lower
    if pks_by_type.get(comment_label):
        comments = Comment.objects.filter(pk__in=pks_by_type[comment_label])
        related = ["creator", "content_type"]
        comments = list(
            comments.select_related(*related).prefetch_related(
                "child_comments__creator"
            )
        )
        _prime_content_object_caches(comments)
        for comment in comments:
            objects[(comment_label, comment.pk)] = comment

    for model in get_item_models():
        label = model._meta.label_lower
        pks = pks_by_type.get(label)
        if not pks:
            continue
        items = model.objects.filter(pk__in=pks).select_related(*_related_fields(model))
        for item in items:
            objects[(label, item.pk)] = item

    items = [
        objects[(row["item_type"], row["pk"])]
        for row in rows
        if (row["item_type"], row["pk"]) in objects
    ]
    return attach_report_counts(items)


def _item_label(item):
    name = item.__class__.__name__
    return re.sub(r"(?<!^)(?=[A-Z])", " ", name)


def _creator_name(item):
    if isinstance(item, Comment) and (item.is_removed or item.is_censored):
        return _("unknown user")
    if not item.creator_id:
        return _("unknown user")
    return item.creator.get_short_name()


def _moderator_status(item):
    display = getattr(item, "get_moderator_status_display", None)
    if callable(display):
        try:
            return display()
        except (AttributeError, IndexError):
            return ""
    status = getattr(item, "moderator_status", "")
    return status or ""


def _moderator_feedback(item):
    feedback = getattr(item, "moderator_feedback_text", None)
    if feedback is None:
        return ""
    return getattr(feedback, "feedback_text", "") or ""


def _shorten(text):
    text = text or ""
    short_text = Truncator(text).chars(TRUNCATE_LENGTH, html=True)
    return short_text, short_text != text


def _comment_feedback(item):
    """Return moderation feedback stored as child comments."""
    return [
        {
            "author": _creator_name(comment),
            "created": comment.created,
            "text": transforms.clean_html_all(comment.comment),
        }
        for comment in item.child_comments.all()
        if comment.is_moderation_feedback
        and not comment.is_censored
        and not comment.is_removed
    ]


def _comment_parent(item):
    """Return display information for the parent of a reply."""
    parent = item.content_object
    if not isinstance(parent, Comment):
        return None
    text = Truncator(transforms.clean_html_all(parent.comment)).chars(80)
    return {
        "author": _creator_name(parent),
        "detail_url": parent.get_absolute_url(),
        "short_text": text,
    }


def build_moderation_item(item):
    """Create the template representation of a comment or item."""
    is_comment = isinstance(item, Comment)
    is_reply = is_reply_comment(item)
    if is_comment:
        title = ""
        text = transforms.clean_html_all(item.comment)
        detail_url = item.get_absolute_url()
        status = ""
        feedback_items = _comment_feedback(item)
        feedback = "\n".join(feedback["text"] for feedback in feedback_items)
        parent = _comment_parent(item) if is_reply else None
        is_blocked = item.is_blocked
        is_highlighted = item.is_moderator_marked
        image = None
    else:
        title = getattr(item, "name", "")
        text = transforms.clean_html_field(getattr(item, "description", ""))
        detail_url = item.get_absolute_url()
        status = _moderator_status(item)
        feedback = transforms.clean_html_field(_moderator_feedback(item))
        feedback_items = []
        parent = None
        is_blocked = False
        is_highlighted = False
        image = getattr(item, "image", None)

    short_text, is_truncated = _shorten(text)

    image_width = getattr(image, "width", None) if image else None
    image_height = getattr(image, "height", None) if image else None
    image_thumb_width = 330 if image_width else None
    image_thumb_height = (
        round(image_thumb_width * image_height / image_width)
        if image_width and image_height
        else image_height
    )

    moderator_status = getattr(item, "moderator_status", None)
    status_value = "" if moderator_status is None else str(moderator_status).lower()

    return {
        "pk": item.pk,
        "key": "{}-{}".format(item._meta.label_lower.replace(".", "_"), item.pk),
        "type": item._meta.label_lower,
        "label": _("Comment") if is_comment else _item_label(item),
        "title": title,
        "author": _creator_name(item),
        "created": item.created,
        "modified": item.modified,
        "text": text,
        "short_text": short_text,
        "is_truncated": is_truncated,
        "image": image,
        "image_width": image_width,
        "image_height": image_height,
        "image_thumb_width": image_thumb_width,
        "image_thumb_height": image_thumb_height,
        "status": status,
        "status_value": status_value,
        "is_comment": is_comment,
        "is_reply": is_reply,
        "parent": parent,
        "feedback": feedback,
        "feedback_items": feedback_items,
        "num_reports": getattr(item, "_report_count", 0),
        "is_reviewed": bool(getattr(item, "is_reviewed", False)),
        "is_resolved": bool(getattr(item, "is_resolved", False)),
        "resolved_at": getattr(item, "resolved_at", None),
        "is_blocked": is_blocked,
        "is_deleted": getattr(item, "is_censored", False),
        "is_highlighted": is_highlighted,
        "detail_url": detail_url,
        "can_edit": True,
        "can_delete": True,
        "can_edit_feedback": supports_feedback(item),
    }


def get_report_stats(project):
    """Return report count and timestamp of the most recent report."""
    reports = Report.objects.none()
    comment_ct = ContentType.objects.get_for_model(Comment)
    reports = reports | Report.objects.filter(
        content_type=comment_ct,
        object_pk__in=_comment_base_queryset([project.pk]).values("pk"),
    )
    for model in get_item_models():
        content_type = ContentType.objects.get_for_model(model)
        reports = reports | Report.objects.filter(
            content_type=content_type,
            object_pk__in=_item_base_queryset(model, [project.pk]).values("pk"),
        )
    latest = reports.order_by("-created").values_list("created", flat=True).first()
    return reports.count(), latest


def _report_sources(project_ids):
    yield (
        ContentType.objects.get_for_model(Comment),
        _comment_base_queryset(project_ids),
        "project_id",
    )
    for model in get_item_models():
        yield (
            ContentType.objects.get_for_model(model),
            _item_base_queryset(model, project_ids),
            "module__project_id",
        )


def get_moderation_counts_by_project(projects):
    """Return moderation counts for all given projects in bulk."""
    project_ids = [project.pk for project in projects]
    counts = {
        project_id: {"total": 0, "unread": 0, "resolved": 0}
        for project_id in project_ids
    }
    if not project_ids:
        return counts

    sources = [("project_id", _comment_base_queryset(project_ids))]
    for model in get_item_models():
        sources.append(("module__project_id", _item_base_queryset(model, project_ids)))

    for group_field, queryset in sources:
        rows = queryset.values(group_field).annotate(
            total=Count("pk"),
            unread=Count("pk", filter=Q(is_resolved=False)),
            resolved=Count("pk", filter=Q(is_resolved=True)),
        )
        for row in rows:
            project_counts = counts[row[group_field]]
            project_counts["total"] += row["total"]
            project_counts["unread"] += row["unread"]
            project_counts["resolved"] += row["resolved"]
    return counts


def get_report_stats_by_project(projects):
    """Return report count and latest report per project in bulk."""
    project_ids = [project.pk for project in projects]
    stats = {project_id: {"count": 0, "last": None} for project_id in project_ids}
    if not project_ids:
        return stats

    for content_type, queryset, project_field in _report_sources(project_ids):
        rows = (
            Report.objects.filter(
                content_type=content_type,
                object_pk__in=queryset.values("pk"),
            )
            .annotate(
                project_id=Subquery(
                    queryset.filter(pk=OuterRef("object_pk")).values(project_field)[:1]
                )
            )
            .values("project_id")
            .annotate(count=Count("pk"), last=Max("created"))
        )
        for row in rows:
            project_stats = stats.get(row["project_id"])
            if project_stats is None:
                continue
            project_stats["count"] += row["count"]
            if row["last"] and (
                project_stats["last"] is None or row["last"] > project_stats["last"]
            ):
                project_stats["last"] = row["last"]
    return stats


def get_active_phase_ends_by_project(projects, now=None):
    """Return the end date of the active phase that ends next per project."""
    from adhocracy4.phases.models import Phase

    project_ids = [project.pk for project in projects]
    if not project_ids:
        return {}

    now = now or timezone.now()
    return dict(
        Phase.objects.filter(
            module__project_id__in=project_ids,
            module__is_draft=False,
            start_date__lte=now,
            end_date__gt=now,
        )
        .values("module__project_id")
        .annotate(next_end=Min("end_date"))
        .values_list("module__project_id", "next_end")
    )


def get_report_count(project):
    """Return the number of reports for comments and items of a project."""
    return get_report_stats(project)[0]


def attach_report_counts(objects):
    """Attach the number of reports to each object as ``_report_count``."""
    objects = list(objects)
    by_model = defaultdict(list)
    for obj in objects:
        obj._report_count = 0
        by_model[type(obj)].append(obj)

    for model, model_objects in by_model.items():
        content_type = ContentType.objects.get_for_model(model)
        counts = dict(
            Report.objects.filter(
                content_type=content_type,
                object_pk__in=[obj.pk for obj in model_objects],
            )
            .values_list("object_pk")
            .annotate(report_count=Count("pk"))
        )
        for obj in model_objects:
            obj._report_count = counts.get(obj.pk, 0)

    return objects


def get_moderation_item(project, item_type, pk):
    """Return a comment or item of the project or raise Http404."""
    from django.http import Http404

    if item_type == Comment._meta.label_lower:
        try:
            return Comment.objects.get(pk=pk, project=project)
        except Comment.DoesNotExist:
            raise Http404

    for model in get_item_models():
        if model._meta.label_lower != item_type:
            continue
        try:
            return model.objects.get(pk=pk, module__project=project)
        except model.DoesNotExist:
            raise Http404

    raise Http404
