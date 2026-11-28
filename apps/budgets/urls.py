from django.urls import path
from . import views

app_name = "budgets"

urlpatterns = [
    path("", views.budget_list_view, name="list"),
    path("novo/", views.budget_create_view, name="create"),
    path("copiar-anterior/", views.budget_copy_previous_view, name="copy_previous"),
    path("<uuid:pk>/editar/", views.budget_update_view, name="update"),
    path("<uuid:pk>/excluir/", views.budget_delete_view, name="delete"),
]
