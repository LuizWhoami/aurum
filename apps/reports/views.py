from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from .exporters import build_transactions_csv
from .forms import StatementImportForm
from .models import ImportBatch
from .selectors import get_analytical_report
from .services import import_statement_file

def _resolve_period(request) -> tuple[int, int]:
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year") or request.session.get("aurum_year", today.year))
        month = int(request.GET.get("month") or request.session.get("aurum_month", today.month))
        if not (1 <= month <= 12 and 2000 <= year <= 2100):
            raise ValueError
    except ValueError:
        year, month = today.year, today.month
    request.session["aurum_year"] = year
    request.session["aurum_month"] = month
    return year, month

@require_GET
def report_dashboard_view(request):
    year, month = _resolve_period(request)
    report = get_analytical_report(request.user, year, month)
    return render(request, "reports/dashboard.html", {"report": report, "selected_year": year, "selected_month": month})

@require_GET
def export_csv_view(request):
    scope = request.GET.get("scope", "month")
    if scope == "all":
        csv_content = build_transactions_csv(request.user)
        filename = "aurum_extrato_completo.csv"
    else:
        year, month = _resolve_period(request)
        csv_content = build_transactions_csv(request.user, year=year, month=month)
        filename = f"aurum_extrato_{year}_{month:02d}.csv"
    response = HttpResponse(csv_content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response

@require_http_methods(["GET", "POST"])
def import_statement_view(request):
    form = StatementImportForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            batch = import_statement_file(
                user=request.user,
                wallet=form.cleaned_data["wallet"],
                uploaded_file=form.cleaned_data["statement_file"],
                file_format=form.cleaned_data["file_format"],
                default_expense_category=form.cleaned_data["default_expense_category"],
                default_income_category=form.cleaned_data["default_income_category"],
            )
            messages.success(
                request,
                f"Importação concluída: {batch.imported_count} novo(s), {batch.duplicate_count} duplicado(s) ignorado(s), {batch.error_count} inválido(s).",
            )
            return redirect("reports:import_statement")
        except ValidationError as exc:
            form.add_error(None, exc.message)
    batches = ImportBatch.objects.filter(user=request.user).select_related("wallet")[:15]
    return render(request, "reports/import_statement.html", {"form": form, "batches": batches})
