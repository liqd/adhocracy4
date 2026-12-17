from django.conf import settings
from rest_framework import serializers

from adhocracy4.api.dates import get_datetime_display

from .models import Report


class ReportSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=False, source="creator.username")
    created = serializers.SerializerMethodField(required=False)

    def get_created(self, report):
        return get_datetime_display(datetime=report.created)

    class Meta:
        model = Report
        fields = [
            "username",
            "created",
            "object_pk",
            "description",
            "content_type",
        ]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        content_type = attrs.get("content_type")
        object_pk = attrs.get("object_pk")
        if content_type is None or object_pk is None:
            return attrs

        reportable_types = set(getattr(settings, "A4_REPORTABLES", ())) | {
            ("a4comments", "comment")
        }
        if (content_type.app_label, content_type.model) not in reportable_types:
            raise serializers.ValidationError(
                {"content_type": ["This content type cannot be reported."]}
            )

        model_class = content_type.model_class()
        content_object = (
            model_class.objects.filter(pk=object_pk).first()
            if model_class is not None
            else None
        )
        if content_object is None:
            raise serializers.ValidationError(
                {"object_pk": ["The referenced object does not exist."]}
            )

        project = getattr(content_object, "project", None)
        request = self.context.get("request")
        if project is None or (
            request and not request.user.has_perm("a4projects.view_project", project)
        ):
            raise serializers.ValidationError(
                {"object_pk": ["You do not have permission to report this object."]}
            )
        return attrs
