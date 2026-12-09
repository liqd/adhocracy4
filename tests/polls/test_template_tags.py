import pytest

from adhocracy4.test.helpers import render_template


@pytest.mark.django_db
def test_react_polls(rf, user, poll):
    request = rf.get("/")
    request.user = user
    template = "{% load react_polls %}{% react_polls poll %}"
    context = {"request": request, "poll": poll}

    rendered = render_template(template, context)

    assert rendered.startswith('<div data-a4-widget="polls" data-attributes="')


@pytest.mark.django_db
def test_react_poll_form(poll):
    template = "{% load react_polls %}{% react_poll_form poll %}"
    context = {"poll": poll}

    rendered = render_template(template, context)

    assert rendered.startswith('<div data-a4-widget="poll-management"')


@pytest.mark.django_db
def test_react_poll_form_passes_likert_flag(poll, settings):
    template = "{% load react_polls %}{% react_poll_form poll %}"
    context = {"poll": poll}

    settings.A4_POLL_ENABLE_LIKERT = False
    rendered = render_template(template, context)
    assert "&quot;likertEnabled&quot;: false" in rendered

    settings.A4_POLL_ENABLE_LIKERT = True
    rendered = render_template(template, context)
    assert "&quot;likertEnabled&quot;: true" in rendered
