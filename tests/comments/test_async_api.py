from unittest.mock import patch

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings
from django.urls import reverse
from rest_framework import status

from tests.apps.questions.models import Question
from tests.apps.questions.phases import AskPhase
from tests.helpers import active_phase


@pytest.mark.django_db
@pytest.fixture
def question_ct():
    return ContentType.objects.get_for_model(Question)


@pytest.mark.django_db
def test_anonymous_user_api_is_reachable(apiclient, question_ct, question):
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    response = apiclient.get(url)
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_anonymous_user_can_not_comment(apiclient, question_ct, question):
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {
        "comment": "no comment",
    }
    response = apiclient.post(url, data, format="json")
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_authenticated_user_can_not_post_invalid_data(
    user, apiclient, question_ct, question
):
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {}

    with active_phase(question.module, AskPhase):
        response = apiclient.post(url, data, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_authenticated_user_can_post_valid_data(user, question_ct, question, apiclient):
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment"}

    with active_phase(question.module, AskPhase):
        response = apiclient.post(url, data, format="json")
        assert response.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_authenticated_user_post_valid_category(user, question_ct, question, apiclient):
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment", "comment_categories": "QUE"}

    with active_phase(question.module, AskPhase):
        response = apiclient.post(url, data, format="json")
        assert response.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_authenticated_user_post_invalid_categories(
    user, question_ct, question, apiclient
):
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment", "comment_categories": "[]"}

    with active_phase(question.module, AskPhase):
        response = apiclient.post(url, data, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["comment_categories"][0].title() == (
            "Please Choose One " "Or More Categories."
        )


@pytest.mark.django_db
def test_authenticated_user_can_edit_own_comment(comment, apiclient):
    apiclient.force_authenticate(user=comment.creator)
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    data = {"comment": "comment comment comment"}

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.patch(url, data, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["comment"] == "comment comment comment"


@pytest.mark.django_db
def test_comment_edit_ignores_protected_fields(comment, apiclient, project_factory):
    other_project = project_factory()
    comment.is_blocked = True
    comment.save()
    original_project_id = comment.project_id
    apiclient.force_authenticate(user=comment.creator)
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    data = {
        "comment": "edited comment",
        "is_blocked": False,
        "is_censored": True,
        "is_removed": True,
        "is_reviewed": True,
        "is_moderator_marked": True,
        "project": other_project.pk,
    }

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.patch(url, data, format="json")

    assert response.status_code == status.HTTP_200_OK
    comment.refresh_from_db()
    assert comment.comment == "edited comment"
    assert comment.is_blocked is True
    assert comment.is_censored is False
    assert comment.is_removed is False
    assert comment.is_reviewed is False
    assert comment.is_moderator_marked is False
    assert comment.project_id == original_project_id


@pytest.mark.django_db
def test_anonymous_user_cannot_list_comments_of_draft_project(
    question_ct, question, comment_factory, apiclient
):
    comment_factory(content_object=question)
    project = question.module.project
    project.is_draft = True
    project.save(update_fields=["is_draft"])
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )

    response = apiclient.get(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_user_can_not_edit_comment_of_other_user(another_user, comment, apiclient):
    apiclient.force_authenticate(user=another_user)
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    data = {"comment": "comment comment comment"}

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.patch(url, data, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_anonymous_user_can_not_edit_comment(comment, apiclient):
    apiclient.force_authenticate(user=None)
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    data = {"comment": "comment comment comment"}

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.patch(url, data, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_authenticated_user_can_reply_to_comment(another_user, comment, apiclient):
    comment_contenttype = ContentType.objects.get_for_model(comment).pk

    original_url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    response = apiclient.get(original_url)
    assert len(response.data["child_comments"]) == 0

    apiclient.force_authenticate(user=another_user)
    reply_url = reverse(
        "comments_async-list",
        kwargs={"content_type": comment_contenttype, "object_pk": comment.pk},
    )
    data = {
        "comment": "comment-reply1",
    }

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.post(reply_url, data, format="json")
    assert response.status_code == status.HTTP_201_CREATED

    data = {
        "comment": "comment-reply2",
    }
    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.post(reply_url, data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    response = apiclient.get(original_url)
    assert len(response.data["child_comments"]) == 2
    assert "child_comments" not in response.data["child_comments"][0]
    assert response.data["child_comments"][0]["comment"] == "comment-reply1"
    assert response.data["child_comments"][1]["comment"] == "comment-reply2"


@pytest.mark.django_db
def test_anonymous_user_can_not_delete_comment(comment, apiclient):
    apiclient.force_authenticate(user=None)
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    response = apiclient.delete(url)
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_authenticated_user_can_not_delete_comment(comment, another_user, apiclient):
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    apiclient.force_authenticate(user=another_user)
    response = apiclient.delete(url)
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_creater_of_comment_can_set_removed_flag(comment, user, apiclient):
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    apiclient.force_authenticate(user=user)

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.delete(url)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_deleted"] is True
    assert response.data["comment"] == ""


@pytest.mark.django_db
def test_admin_of_comment_can_set_censored_flag(comment, admin, apiclient):
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    apiclient.force_authenticate(user=admin)
    response = apiclient.delete(url)
    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_deleted"] is True
    assert response.data["comment"] == ""


@pytest.mark.django_db
def test_admin_of_comment_can_edit(comment, admin, apiclient):
    url = reverse(
        "comments_async-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    data = {"comment": "comment comment comment"}
    apiclient.force_authenticate(user=admin)
    response = apiclient.patch(url, data)
    assert response.status_code == status.HTTP_200_OK
    assert response.data["comment"] == "comment comment comment"


@pytest.mark.django_db
def test_rating_info(comment, user, another_user, apiclient):
    ct = ContentType.objects.get_for_model(comment)
    pk = comment.pk
    ratings_url = reverse(
        "ratings-list", kwargs={"content_type": ct.pk, "object_pk": pk}
    )
    apiclient.force_authenticate(user)
    data = {"value": 1}

    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.post(ratings_url, data, format="json")
        assert response.status_code == status.HTTP_201_CREATED

    comment_url = reverse(
        "comments-detail",
        kwargs={
            "pk": comment.pk,
            "content_type": comment.content_type.pk,
            "object_pk": comment.object_pk,
        },
    )
    response = apiclient.get(comment_url, format="json")
    assert response.data["ratings"]["positive_ratings"] == 1
    assert response.data["ratings"]["current_user_rating_value"] == 1
    apiclient.force_authenticate(another_user)
    response = apiclient.get(comment_url, format="json")
    assert response.data["ratings"]["positive_ratings"] == 1
    assert response.data["ratings"]["current_user_rating_value"] is None

    data = {"value": -1}
    with active_phase(comment.content_object.module, AskPhase):
        response = apiclient.post(ratings_url, data, format="json")
        response.status_code == status.HTTP_201_CREATED
    response = apiclient.get(comment_url, format="json")
    assert response.data["ratings"]["positive_ratings"] == 1
    assert response.data["ratings"]["current_user_rating_value"] == -1


@pytest.mark.django_db
def test_pagination_comment_link(
    user, apiclient, question_ct, question, comment_factory
):
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    url += "?commentID=no_number"
    response = apiclient.get(url)
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    url += "?commentID=-1"
    response = apiclient.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert not response.data["comment_found"]

    commentID = 0
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment"}
    with active_phase(question.module, AskPhase):
        response = apiclient.post(url, data, format="json")
        commentID = response.data["id"]
        assert commentID > 0

    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    url += "?commentID={}".format(commentID)
    response = apiclient.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert response.data["comment_found"]

    comment = comment_factory(content_object=question)
    child_comment = comment_factory(content_object=comment)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    url += "?commentID={}".format(child_comment.id)
    response = apiclient.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert response.data["comment_found"]
    assert response.data["comment_parent"] == comment.id


@pytest.mark.django_db
def test_comment_pagination(apiclient, question_ct, question, comment_factory):
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    comment_factory(content_object=question)

    response = apiclient.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert "count" in response.data
    assert "next" in response.data
    assert "previous" in response.data
    assert len(response.data["results"]) == 1

    with patch("adhocracy4.comments_async.api.CommentSetPagination.page_size", None):
        response = apiclient.get(url)
        assert response.status_code == status.HTTP_200_OK
        assert "count" not in response.data
        assert "next" not in response.data
        assert "previous" not in response.data
        assert len(response.data["results"]) == 1


@pytest.mark.django_db
def test_fields(user, apiclient, question_ct, question):
    """Adapt this whenever things change."""
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment"}
    with active_phase(question.module, AskPhase):
        apiclient.post(url, data, format="json")

    response = apiclient.get(url)

    assert len(response.data) == 11
    assert "count" in response.data
    assert "next" in response.data
    assert "previous" in response.data
    assert "results" in response.data
    assert "has_commenting_permission" in response.data
    assert "would_have_commenting_permission" in response.data
    assert "project_is_public" in response.data
    assert "user_image" in response.data
    assert "user_image_fallback" in response.data
    assert "categories" not in response.data
    assert response.data["count"] == 1
    assert "use_org_terms_of_use" in response.data
    assert not response.data["use_org_terms_of_use"]

    commentDict = response.data["results"][0]
    assert len(commentDict) == 24
    assert "child_comments" in commentDict
    assert "comment" in commentDict
    assert "comment_categories" in commentDict
    assert "content_type" in commentDict
    assert "created" in commentDict
    assert "id" in commentDict
    assert "is_deleted" in commentDict
    assert "author_is_moderator" in commentDict
    assert "is_moderator_marked" in commentDict
    assert "last_discussed" in commentDict
    assert "modified" in commentDict
    assert "object_pk" in commentDict
    assert "ratings" in commentDict
    assert "user_name" in commentDict
    assert "user_profile_url" in commentDict
    assert "user_image" in commentDict
    assert "is_blocked" in commentDict
    assert "is_reviewed" in commentDict
    assert "project" in commentDict


@pytest.mark.django_db
def test_fields_with_categories(user, apiclient, question_ct, question):
    """Adapt this whenever things change."""
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    data = {"comment": "comment comment"}
    with active_phase(question.module, AskPhase):
        apiclient.post(url, data, format="json")

    response = apiclient.get(url + "?categories=true")

    assert len(response.data) == 12
    assert "count" in response.data
    assert "next" in response.data
    assert "previous" in response.data
    assert "results" in response.data
    assert "has_commenting_permission" in response.data
    assert "would_have_commenting_permission" in response.data
    assert "project_is_public" in response.data
    assert "user_image" in response.data
    assert "user_image_fallback" in response.data
    assert "categories" in response.data
    assert len(response.data["categories"]) == 2
    assert response.data["count"] == 1
    assert "use_org_terms_of_use" in response.data
    assert not response.data["use_org_terms_of_use"]

    commentDict = response.data["results"][0]
    assert len(commentDict) == 24
    assert "child_comments" in commentDict
    assert "comment" in commentDict
    assert "comment_categories" in commentDict
    assert "content_type" in commentDict
    assert "created" in commentDict
    assert "id" in commentDict
    assert "is_deleted" in commentDict
    assert "author_is_moderator" in commentDict
    assert "is_moderator_marked" in commentDict
    assert "last_discussed" in commentDict
    assert "modified" in commentDict
    assert "object_pk" in commentDict
    assert "ratings" in commentDict
    assert "user_name" in commentDict
    assert "user_profile_url" in commentDict
    assert "user_image" in commentDict
    assert "is_blocked" in commentDict
    assert "is_reviewed" in commentDict
    assert "project" in commentDict


@override_settings(A4_COMMENT_CATEGORIES=None)
@pytest.mark.django_db
def test_missing_categories_settings_raises_exception(
    user, apiclient, question_ct, question
):
    apiclient.force_authenticate(user=user)
    url = reverse(
        "comments_async-list",
        kwargs={"content_type": question_ct.pk, "object_pk": question.pk},
    )
    with pytest.raises(ImproperlyConfigured):
        apiclient.get(url + "?categories=true")
