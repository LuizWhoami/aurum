from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_dashboard_view, name="dashboard"),
    path("exportar-csv/", views.export_csv_view, name="export_csv"),
    path("importar/", views.import_statement_view, name="import_statement"),
]
