from django.db import migrations
from django.db import models


class Migration(migrations.Migration):

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("a4comments", "0015_comment_resolved_fields"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    "ALTER TABLE a4comments_comment ADD COLUMN "
                    "is_moderation_feedback boolean NOT NULL DEFAULT FALSE;",
                    reverse_sql="ALTER TABLE a4comments_comment "
                    "DROP COLUMN is_moderation_feedback;",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="comment",
                    name="is_moderation_feedback",
                    field=models.BooleanField(default=False),
                ),
            ],
        ),
    ]
