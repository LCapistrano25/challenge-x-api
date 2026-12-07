from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("profile", views.MyProfileView.as_view(), name="my-profile"),
]
