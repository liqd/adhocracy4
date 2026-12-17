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
        if content_type is not None and object_pk is not None:
            model_class = content_type.model_class()
            if (
                model_class is None
                or not model_class.objects.filter(pk=object_pk).exists()
            ):
                raise serializers.ValidationError(
                    {"object_pk": ["The referenced object does not exist."]}
                )
        return attrs
