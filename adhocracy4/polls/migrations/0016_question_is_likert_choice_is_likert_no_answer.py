from django.db import migrations
from django.db import models


class Migration(migrations.Migration):
    dependencies = [
        ("a4polls", "0015_merge_20261118_1200"),
    ]

    operations = [
        migrations.AddField(
            model_name="question",
            name="is_likert",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Participants rate a statement on a fixed five point "
                    "agreement scale."
                ),
                verbose_name="Likert scale",
            ),
        ),
        migrations.AddField(
            model_name="choice",
            name="is_likert_no_answer",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Only for Likert scales: shown separately from the scale and "
                    "excluded from the scale results."
                ),
                verbose_name="No answer option",
            ),
        ),
    ]
