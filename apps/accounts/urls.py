from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("entrar/", views.login_view, name="login"),
    path("criar-conta/", views.register_view, name="register"),
    path("sair/", views.logout_view, name="logout"),
    path("configuracoes/", views.profile_view, name="profile"),
    path("privacidade/alternar/", views.toggle_privacy_view, name="toggle_privacy"),
    path("lgpd/exportar/", views.export_lgpd_data_view, name="export_lgpd"),
    path("lgpd/excluir-conta/", views.delete_account_view, name="delete_account"),
]
