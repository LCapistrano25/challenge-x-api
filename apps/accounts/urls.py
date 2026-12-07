from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("sessions/password", views.LoginView.as_view(), name="password-session"),
    path(
        "sessions/microsoft",
        views.MicrosoftLoginView.as_view(),
        name="microsoft-session",
    ),
    path("logout", views.LogoutView.as_view(), name="logout"),
    path("me", views.MeView.as_view(), name="me"),
    path("csrf", views.CsrfView.as_view(), name="csrf"),
    path("students", views.StudentProfileView.as_view(), name="student-profile"),
    path("teachers", views.TeacherProfileView.as_view(), name="teacher-profile"),
    path(
        "terms-acceptance",
        views.TermsAcceptanceView.as_view(),
        name="terms-acceptance",
    ),
    path(
        "external-evaluators",
        views.ExternalReviewProfileView.as_view(),
        name="external-evaluators-profile",
    ),
]
