from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .forms import RecurringRuleForm
from .models import RecurringRule
from .selectors import get_financial_forecast, get_recurrences_summary
from .services import create_recurring_rule, generate_due_recurrences

@require_GET
def recurrence_list_view(request):
    return render(request, "recurrences/recurrence_list.html", {"summary": get_recurrences_summary(request.user)})

@require_http_methods(["GET", "POST"])
def recurrence_create_view(request):
    form = RecurringRuleForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            create_recurring_rule(
                user=request.user, title=form.cleaned_data["title"], tx_type=form.cleaned_data["tx_type"],
                amount=form.cleaned_data["amount"], frequency=form.cleaned_data["frequency"],
                start_date=form.cleaned_data["start_date"], end_date=form.cleaned_data["end_date"],
                wallet=form.cleaned_data["wallet"], category=form.cleaned_data["category"],
                auto_settle=form.cleaned_data["auto_settle"], notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Regra recorrente criada com sucesso.")
            return redirect("recurrences:list")
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "recurrences/recurrence_form.html", {"form": form, "is_edit": False})

@require_http_methods(["GET", "POST"])
def recurrence_update_view(request, pk):
    rule = get_object_or_404(RecurringRule, pk=pk, user=request.user)
    form = RecurringRuleForm(request.POST or None, instance=rule, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Regra recorrente atualizada.")
        return redirect("recurrences:list")
    return render(request, "recurrences/recurrence_form.html", {"form": form, "rule": rule, "is_edit": True})

@require_POST
def recurrence_generate_view(request):
    count = generate_due_recurrences(user=request.user)
    if count:
        messages.success(request, f"{count} lançamento(s) recorrente(s) gerado(s) com sucesso.")
    else:
        messages.info(request, "Nenhuma recorrência vencida pendente de geração.")
    return redirect("recurrences:list")

@require_POST
def recurrence_toggle_view(request, pk):
    rule = get_object_or_404(RecurringRule, pk=pk, user=request.user)
    rule.is_active = not rule.is_active
    rule.save(update_fields=["is_active", "updated_at"])
    messages.success(request, "Status da recorrência alterado.")
    return redirect("recurrences:list")

@require_POST
def recurrence_delete_view(request, pk):
    rule = get_object_or_404(RecurringRule, pk=pk, user=request.user)
    rule.delete()
    messages.success(request, "Regra recorrente excluída.")
    return redirect("recurrences:list")

@require_GET
def forecast_view(request):
    try:
        months = int(request.GET.get("months", 6))
        if months not in (3, 6, 12):
            months = 6
    except ValueError:
        months = 6
    return render(request, "recurrences/forecast.html", {"forecast": get_financial_forecast(request.user, months=months), "months": months})
