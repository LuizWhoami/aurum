from django.urls import path
from . import views

app_name = "debts"

urlpatterns = [
    path("", views.debt_list_view, name="list"),
    path("nova/", views.debt_create_view, name="create"),
    path("<uuid:pk>/", views.debt_detail_view, name="detail"),
    path("<uuid:pk>/editar/", views.debt_update_view, name="update"),
    path("<uuid:pk>/pagar/", views.debt_pay_view, name="pay"),
    path("<uuid:pk>/excluir/", views.debt_delete_view, name="delete"),
]
