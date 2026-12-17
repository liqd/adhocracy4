import pytest
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
def test_anonymous_user_can_not_get_report_list(apiclient):
    url = reverse("reports-list")
    response = apiclient.get(url, format="json")
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_authenticated_user_can_not_get_report_list(apiclient, user):
    url = reverse("reports-list")
    apiclient.force_authenticate(user=user)
    response = apiclient.get(url, format="json")
    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db
def test_anonymous_user_can_not_report(apiclient):
    url = reverse("reports-list")
    data = {}
    response = apiclient.post(url, data, format="json")
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_authenticated_user_can_not_post_invalid_data(user, apiclient):
    apiclient.force_authenticate(user=user)
    url = reverse("reports-list")
    data = {}
    response = apiclient.post(url, data, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_authenticated_user_can_post_valid_data(user, apiclient, question, admin):
    apiclient.force_authenticate(user=user)
    url = reverse("reports-list")
    question_ct = ContentType.objects.get_for_model(question)
    data = {
        "content_type": question_ct.pk,
        "object_pk": question.pk,
        "description": "This comment sucks",
    }
    response = apiclient.post(url, data, format="json")
    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["description"] == "This comment sucks"
    assert len(mail.outbox) == 1
    assert mail.outbox[0].subject.startswith("Moderation request in")


@pytest.mark.django_db
def test_report_rejects_missing_object(user, apiclient, question):
    apiclient.force_authenticate(user=user)
    url = reverse("reports-list")
    question_ct = ContentType.objects.get_for_model(question)
    data = {
        "content_type": question_ct.pk,
        "object_pk": 999999,
        "description": "This does not exist",
    }

    response = apiclient.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_report_rejects_non_reportable_content_type(user, apiclient):
    apiclient.force_authenticate(user=user)
    url = reverse("reports-list")
    user_ct = ContentType.objects.get_for_model(user)
    data = {
        "content_type": user_ct.pk,
        "object_pk": user.pk,
        "description": "This should not be reportable",
    }

    response = apiclient.post(url, data, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "content_type" in response.data


@pytest.mark.django_db
def test_reported_comment_is_marked_not_reviewed(
    user, apiclient, question, comment_factory
):
    comment = comment_factory(content_object=question, is_reviewed=True)
    assert comment.is_reviewed
    assert not comment.modified
    apiclient.force_authenticate(user=user)
    url = reverse("reports-list")
    comment_ct = ContentType.objects.get_for_model(comment)
    data = {
        "content_type": comment_ct.pk,
        "object_pk": comment.pk,
        "description": "This comment sucks",
    }
    response = apiclient.post(url, data, format="json")
    assert response.status_code == status.HTTP_201_CREATED

    comment.refresh_from_db()
    assert not comment.is_reviewed
    assert not comment.modified
