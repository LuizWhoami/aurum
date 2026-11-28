from django.urls import path
from . import views

app_name = "categories"

urlpatterns = [
    path("", views.category_list_view, name="list"),
    path("nova/", views.category_create_view, name="create"),
    path("<uuid:pk>/editar/", views.category_update_view, name="update"),
    path("<uuid:pk>/excluir/", views.category_delete_view, name="delete"),
]
