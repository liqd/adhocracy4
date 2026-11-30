from django.urls import re_path

from . import views

app_name = "a4registrations"

urlpatterns = [
    re_path(
        r"^(?P<module_slug>[-\w_]+)/register/$",
        views.EventRegistrationCreateView.as_view(),
        name="register",
    ),
    re_path(
        r"^confirm/(?P<token>[-\w_]+)/$",
        views.EventRegistrationConfirmView.as_view(),
        name="confirm",
    ),
    re_path(
        r"^cancel/(?P<token>[-\w_]+)/$",
        views.EventRegistrationCancelView.as_view(),
        name="cancel",
    ),
]
