from django.urls import path
from . import views

app_name = "wallets"

urlpatterns = [
    path("", views.wallet_list_view, name="list"),
    path("nova/", views.wallet_create_view, name="create"),
    path("<uuid:pk>/editar/", views.wallet_update_view, name="update"),
]
