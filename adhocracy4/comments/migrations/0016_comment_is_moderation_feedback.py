from django.db import migrations
from django.db import models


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
    ]
