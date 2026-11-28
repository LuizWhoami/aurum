from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.categories.services import seed_default_categories
from .forms import BudgetForm
from .models import Budget
from .selectors import get_monthly_budget_overview
from .services import copy_previous_month_budgets, delete_budget, upsert_budget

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
def budget_list_view(request):
    seed_default_categories(request.user)
    year, month = _resolve_period(request)
    overview = get_monthly_budget_overview(request.user, year, month)
    return render(request, "budgets/budget_list.html", {"overview": overview, "selected_year": year, "selected_month": month})

@require_http_methods(["GET", "POST"])
def budget_create_view(request):
    seed_default_categories(request.user)
    year, month = _resolve_period(request)
    form = BudgetForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            upsert_budget(
                user=request.user,
                category=form.cleaned_data["category"],
                year=year,
                month=month,
                planned_amount=form.cleaned_data["planned_amount"],
                alert_threshold_pct=form.cleaned_data["alert_threshold_pct"],
                notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Orçamento salvo para a competência selecionada.")
            return redirect("budgets:list")
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "budgets/budget_form.html", {"form": form, "is_edit": False, "selected_year": year, "selected_month": month})

@require_http_methods(["GET", "POST"])
def budget_update_view(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    form = BudgetForm(
        request.POST or None,
        user=request.user,
        lock_category=True,
        initial={
            "category": budget.category,
            "planned_amount": f"{budget.planned_amount:.2f}".replace(".", ","),
            "alert_threshold_pct": budget.alert_threshold_pct,
            "notes": budget.notes,
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            upsert_budget(
                user=request.user,
                category=budget.category,
                year=budget.reference_month.year,
                month=budget.reference_month.month,
                planned_amount=form.cleaned_data["planned_amount"],
                alert_threshold_pct=form.cleaned_data["alert_threshold_pct"],
                notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Orçamento atualizado com sucesso.")
            return redirect("budgets:list")
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "budgets/budget_form.html", {"form": form, "budget": budget, "is_edit": True, "selected_year": budget.reference_month.year, "selected_month": budget.reference_month.month})

@require_POST
def budget_copy_previous_view(request):
    year, month = _resolve_period(request)
    copied = copy_previous_month_budgets(user=request.user, target_year=year, target_month=month)
    if copied:
        messages.success(request, f"{copied} orçamento(s) copiado(s) do mês anterior.")
    else:
        messages.info(request, "Nenhum orçamento novo encontrado no mês anterior para copiar.")
    return redirect("budgets:list")

@require_POST
def budget_delete_view(request, pk):
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    delete_budget(user=request.user, budget=budget)
    messages.success(request, "Orçamento removido.")
    return redirect("budgets:list")
