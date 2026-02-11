from django.urls import path
from . import views

app_name = "ofac"

urlpatterns = [
    path("", views.home, name="home"),
    path("programs/", views.programs, name="programs"),
    path("apply/", views.apply, name="apply"),
    path("status/", views.status, name="status"),
    path("support/", views.support, name="support"),
    path("terms/", views.terms, name="terms"),
    path("privacy/", views.privacy, name="privacy"),
    path("accessibility/", views.accessibility, name="accessibility"),
]
