from django.db import migrations
from django.db.migrations.recorder import MigrationRecorder


def clear_inferred_feedback(apps, schema_editor):
    """Undo the historical read-state backfill from the old 0016 migration.

    Comments created before 0016 was applied cannot have been explicitly
    flagged as moderation feedback, because the field did not exist yet.
    Clearing only those rows keeps genuine feedback created afterwards.
    """
    Comment = apps.get_model("a4comments", "Comment")
    applied = (
        MigrationRecorder(schema_editor.connection)
        .migration_qs.filter(
            app="a4comments", name="0016_comment_is_moderation_feedback"
        )
        .values_list("applied", flat=True)
        .first()
    )
    if applied is None:
        return
    Comment.objects.filter(is_moderation_feedback=True, created__lt=applied).update(
        is_moderation_feedback=False
    )


class Migration(migrations.Migration):

    dependencies = [
        ("a4comments", "0016_comment_is_moderation_feedback"),
    ]

    operations = [
        migrations.RunPython(clear_inferred_feedback, migrations.RunPython.noop),
    ]
