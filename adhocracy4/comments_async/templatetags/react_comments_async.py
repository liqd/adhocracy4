import json

from django import template
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.utils.html import format_html

register = template.Library()


@register.simple_tag(takes_context=True)
def react_comments_async(context, obj, with_categories=False, no_control_bar=False):
    request = context["request"]
    anchored_comment_id = request.GET.get("comment", "")

    contenttype = ContentType.objects.get_for_model(obj)
    with_categories = bool(with_categories)

    use_moderator_marked = getattr(settings, "A4_COMMENTS_USE_MODERATOR_MARKED", False)
    show_placeholder = getattr(settings, "A4_COMMENTS_SHOW_PLACEHOLDER", True)
    compact_layout = getattr(settings, "A4_COMMENTS_COMPACT_LAYOUT", True)

    attributes = {
        "subjectType": contenttype.pk,
        "subjectId": obj.pk,
        "anchoredCommentId": anchored_comment_id,
        "withCategories": with_categories,
        "useModeratorMarked": use_moderator_marked,
        "noControlBar": no_control_bar,
        "showPlaceholder": show_placeholder,
        "compactLayout": compact_layout,
    }

    widget_class = "a4-comments__widget"
    if compact_layout:
        widget_class += " a4-comments__widget--compact"

    return format_html(
        '<div data-a4-widget="comment_async" class="{}" data-attributes="{}"></div>',
        widget_class,
        json.dumps(attributes),
    )
