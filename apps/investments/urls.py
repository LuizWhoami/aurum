from django.urls import path
from . import views

app_name = "investments"

urlpatterns = [
    path("", views.asset_list_view, name="list"),
    path("novo/", views.asset_create_view, name="create"),
    path("<uuid:pk>/", views.asset_detail_view, name="detail"),
    path("<uuid:pk>/editar/", views.asset_update_view, name="update"),
    path("<uuid:pk>/operacao/", views.asset_operation_view, name="operation"),
    path("<uuid:pk>/excluir/", views.asset_delete_view, name="delete"),
]
