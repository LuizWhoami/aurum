from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("tutorial/", views.tutorial_view, name="tutorial"),
    path("", views.home_redirect, name="home"),
    path("healthz/", views.healthz, name="healthz"),
]
