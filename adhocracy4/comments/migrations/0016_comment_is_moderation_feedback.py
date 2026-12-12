from django.db import migrations
from django.db import models


def mark_existing_feedback(apps, schema_editor):
    Comment = apps.get_model("a4comments", "Comment")
    ContentType = apps.get_model("contenttypes", "ContentType")
    comment_ct = ContentType.objects.filter(
        app_label="a4comments", model="comment"
    ).first()
    if comment_ct is None:
        return
    Comment.objects.filter(
        content_type=comment_ct,
        is_reviewed=True,
        is_removed=False,
        is_censored=False,
    ).update(is_moderation_feedback=True)


class Migration(migrations.Migration):

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("a4comments", "0015_comment_resolved_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="comment",
            name="is_moderation_feedback",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(mark_existing_feedback, migrations.RunPython.noop),
    ]
