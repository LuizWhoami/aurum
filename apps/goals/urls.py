from django.urls import path
from . import views

app_name = "goals"

urlpatterns = [
    path("", views.goal_list_view, name="list"),
    path("nova/", views.goal_create_view, name="create"),
    path("<uuid:pk>/", views.goal_detail_view, name="detail"),
    path("<uuid:pk>/editar/", views.goal_update_view, name="update"),
    path("<uuid:pk>/movimentar/", views.goal_movement_view, name="movement"),
    path("<uuid:pk>/excluir/", views.goal_delete_view, name="delete"),
]
