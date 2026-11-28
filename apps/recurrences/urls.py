from django.urls import path
from . import views

app_name = "recurrences"

urlpatterns = [
    path("", views.recurrence_list_view, name="list"),
    path("nova/", views.recurrence_create_view, name="create"),
    path("gerar/", views.recurrence_generate_view, name="generate"),
    path("projecao/", views.forecast_view, name="forecast"),
    path("<uuid:pk>/editar/", views.recurrence_update_view, name="update"),
    path("<uuid:pk>/alternar/", views.recurrence_toggle_view, name="toggle"),
    path("<uuid:pk>/excluir/", views.recurrence_delete_view, name="delete"),
]
