from django.urls import path
from . import views

app_name = "transactions"

urlpatterns = [
    path("", views.transaction_list_view, name="list"),
    path("novo/", views.transaction_create_view, name="create"),
    path("<uuid:pk>/", views.transaction_detail_view, name="detail"),
    path("<uuid:pk>/efetivar/", views.transaction_settle_view, name="settle"),
    path("<uuid:pk>/estornar/", views.transaction_reverse_view, name="reverse"),
    path("<uuid:pk>/excluir/", views.transaction_delete_view, name="delete"),
]
