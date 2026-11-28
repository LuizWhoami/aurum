from django.urls import path
from . import views

app_name = "credit_cards"

urlpatterns = [
    path("", views.card_list_view, name="list"),
    path("novo/", views.card_create_view, name="create"),
    path("compra/", views.card_purchase_create_view, name="purchase_create"),
    path("<uuid:pk>/", views.card_detail_view, name="detail"),
    path("<uuid:pk>/editar/", views.card_update_view, name="update"),
    path("<uuid:pk>/excluir/", views.card_delete_view, name="delete"),
    path("faturas/<uuid:pk>/pagar/", views.statement_pay_view, name="statement_pay"),
    path("faturas/<uuid:pk>/excluir/", views.statement_delete_view, name="statement_delete"),
]
