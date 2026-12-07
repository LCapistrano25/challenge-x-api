from apps.accounts.views.admin_users import (
    ExternalReviewerDetailView,
    ExternalReviewerListView,
    ExternalReviewerStatusView,
    StudentDetailView,
    StudentListView,
    StudentStatusView,
    TeacherDetailView,
    TeacherListView,
    TeacherStatusView,
)
from apps.accounts.views.email_domains import (
    EmailDomainDetailView,
    EmailDomainListCreateView,
)
from apps.accounts.views.external_review_profile import ExternalReviewProfileView
from apps.accounts.views.login import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    MicrosoftLoginView,
)
from apps.accounts.views.my_profile import MyProfileView
from apps.accounts.views.student_profile import StudentProfileView
from apps.accounts.views.teacher_profile import TeacherProfileView
from apps.accounts.views.terms import TermsAcceptanceView

__all__ = [
    "CsrfView",
    "EmailDomainDetailView",
    "EmailDomainListCreateView",
    "LoginView",
    "LogoutView",
    "MeView",
    "MyProfileView",
    "MicrosoftLoginView",
    "StudentProfileView",
    "TeacherProfileView",
    "ExternalReviewProfileView",
    "ExternalReviewerDetailView",
    "ExternalReviewerListView",
    "ExternalReviewerStatusView",
    "StudentDetailView",
    "StudentListView",
    "StudentStatusView",
    "TeacherDetailView",
    "TeacherListView",
    "TeacherStatusView",
    "TermsAcceptanceView",
]
