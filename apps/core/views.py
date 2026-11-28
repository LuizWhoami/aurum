from django.contrib.auth.decorators import login_required
from decimal import Decimal
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from apps.budgets.selectors import get_monthly_budget_overview
from apps.core.money import ZERO, quantize_money
from apps.credit_cards.selectors import get_total_open_invoices
from apps.debts.selectors import get_debts_summary
from apps.goals.selectors import get_goals_summary
from apps.investments.selectors import get_portfolio_summary
from apps.recurrences.selectors import get_financial_forecast
from apps.reports.selectors import get_analytical_report
from apps.transactions.models import Transaction
from apps.transactions.selectors import get_period_flow_totals
from apps.wallets.selectors import get_consolidated_balance, get_user_wallets

@require_GET
def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "error", "database": "unreachable"}, status=503)
    return JsonResponse({"status": "ok", "database": "connected"}, status=200)

@require_GET
def home_redirect(request):
    today = timezone.localdate()
    year = request.session.get("aurum_year", today.year)
    month = request.session.get("aurum_month", today.month)
    flow = get_period_flow_totals(request.user, year=year, month=month)
    income = flow.get("income") or ZERO
    expense = flow.get("expense") or ZERO
    commitment_pct = min(int((expense / income) * 100), 999) if income > ZERO else 0
    monthly_savings = quantize_money(income - expense)

    recent_txs = list(
        Transaction.objects.filter(user=request.user)
        .select_related("category", "wallet", "credit_card")
        .order_by("-competence_date", "-created_at")[:7]
    )
    upcoming_bills = list(
        Transaction.objects.filter(user=request.user, status=Transaction.Status.PENDING, tx_type=Transaction.TxType.EXPENSE)
        .select_related("category", "wallet")
        .order_by("due_date", "competence_date")[:5]
    )

    return render(
        request,
        "core/home.html",
        {
            "consolidated_balance": get_consolidated_balance(request.user),
            "flow_totals": flow,
            "commitment_pct": commitment_pct,
            "monthly_savings": monthly_savings,
            "open_invoices": get_total_open_invoices(request.user),
            "budget_overview": get_monthly_budget_overview(request.user, year, month),
            "goals_summary": get_goals_summary(request.user),
            "debts_summary": get_debts_summary(request.user),
            "portfolio_summary": get_portfolio_summary(request.user),
            "forecast_summary": get_financial_forecast(request.user, months=6),
            "analytical_report": get_analytical_report(request.user, year, month),
            "wallets": get_user_wallets(request.user, include_archived=False)[:4],
            "recent_txs": recent_txs,
            "upcoming_bills": upcoming_bills,
        },
    )

def error_400(request, exception=None):
    return render(request, "errors/400.html", status=400)

def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)

def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)

def error_500(request):
    return render(request, "errors/500.html", status=500)


@login_required
def tutorial_view(request):
    guide_steps = [
        {
            "step": "01",
            "title": "Contas & Reserva",
            "summary": "Cadastre conta corrente e reserva de liquidez com saldo inicial e instituição.",
            "example": "Ex.: Conta Principal Nubank (R$ 6.450,00) + Reserva CDI (R$ 18.500,00).",
        },
        {
            "step": "02",
            "title": "Categorias & Orçamentos",
            "summary": "Separe receitas e despesas e defina tetos mensais por categoria para evitar estouros.",
            "example": "Ex.: Teto mensal de R$ 1.600,00 em Alimentação com alerta em 80%.",
        },
        {
            "step": "03",
            "title": "Lançamentos & Cartões",
            "summary": "Registre entradas, saídas, compras parceladas e acompanhe faturas antes do vencimento.",
            "example": "Ex.: Salário CLT (R$ 8.500,00) na conta e compra no Cartão Obsidian (venc. dia 12).",
        },
        {
            "step": "04",
            "title": "Metas, Dívidas, Investimentos & Projeção",
            "summary": "Acompanhe progresso de objetivos, amortização de dívidas, carteira e fluxo futuro.",
            "example": "Ex.: Meta Reserva de Emergência (R$ 18.500 / R$ 30.000) + Projeção 30/60/90 dias.",
        },
    ]
    return render(request, "core/tutorial.html", {"guide_steps": guide_steps})
