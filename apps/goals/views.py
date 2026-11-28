from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from apps.core.money import ZERO
from .forms import FinancialGoalForm, GoalMovementForm
from .models import FinancialGoal
from .selectors import get_goals_summary
from .services import create_goal, register_goal_movement

@require_GET
def goal_list_view(request):
    return render(request, "goals/goal_list.html", {"summary": get_goals_summary(request.user)})

@require_http_methods(["GET", "POST"])
def goal_create_view(request):
    form = FinancialGoalForm(request.POST or None, user=request.user, is_edit=False)
    if request.method == "POST" and form.is_valid():
        try:
            goal = create_goal(
                user=request.user, name=form.cleaned_data["name"], purpose=form.cleaned_data["purpose"],
                target_amount=form.cleaned_data["target_amount"], initial_amount=form.cleaned_data.get("initial_amount") or ZERO,
                target_date=form.cleaned_data["target_date"], linked_wallet=form.cleaned_data["linked_wallet"],
                color=form.cleaned_data["color"], notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Meta financeira criada com sucesso.")
            return redirect("goals:detail", pk=goal.pk)
        except ValidationError as exc:
            form.add_error(None, exc.message)
    return render(request, "goals/goal_form.html", {"form": form, "is_edit": False})

@require_http_methods(["GET", "POST"])
def goal_update_view(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    form = FinancialGoalForm(request.POST or None, instance=goal, user=request.user, is_edit=True)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        if updated.current_amount >= updated.target_amount and updated.status == FinancialGoal.Status.ACTIVE:
            updated.status = FinancialGoal.Status.COMPLETED
        updated.save()
        messages.success(request, "Meta atualizada com sucesso.")
        return redirect("goals:detail", pk=goal.pk)
    return render(request, "goals/goal_form.html", {"form": form, "goal": goal, "is_edit": True})

@require_GET
def goal_detail_view(request, pk):
    goal = get_object_or_404(FinancialGoal.objects.select_related("linked_wallet"), pk=pk, user=request.user)
    contributions = goal.contributions.select_related("wallet").all()
    movement_form = GoalMovementForm(user=request.user, initial={"wallet": goal.linked_wallet_id})
    return render(request, "goals/goal_detail.html", {"goal": goal, "contributions": contributions, "movement_form": movement_form})

@require_POST
def goal_movement_view(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    form = GoalMovementForm(request.POST, user=request.user)
    if form.is_valid():
        try:
            register_goal_movement(
                user=request.user, goal=goal, movement_type=form.cleaned_data["movement_type"],
                amount=form.cleaned_data["amount"], movement_date=form.cleaned_data["movement_date"],
                wallet=form.cleaned_data["wallet"], notes=form.cleaned_data["notes"],
            )
            messages.success(request, "Movimentação na meta registrada com sucesso.")
        except ValidationError as exc:
            messages.error(request, exc.message)
    else:
        messages.error(request, "Dados inválidos para movimentação da meta.")
    return redirect("goals:detail", pk=goal.pk)

@require_POST
def goal_delete_view(request, pk):
    goal = get_object_or_404(FinancialGoal, pk=pk, user=request.user)
    goal.delete()
    messages.success(request, "Meta financeira excluída.")
    return redirect("goals:list")
