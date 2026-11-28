from django.utils import timezone

MONTH_LABELS = [
    "", "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
]

def aurum_global_context(request):
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year") or request.session.get("aurum_year", today.year))
        month = int(request.GET.get("month") or request.session.get("aurum_month", today.month))
        if not (1 <= month <= 12 and 2000 <= year <= 2100):
            raise ValueError
    except ValueError:
        year, month = today.year, today.month

    if hasattr(request, "session"):
        request.session["aurum_year"] = year
        request.session["aurum_month"] = month

    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)

    return {
        "selected_year": year,
        "selected_month": month,
        "selected_month_label": f"{MONTH_LABELS[month]} {year}",
        "prev_year": prev_year,
        "prev_month": prev_month,
        "next_year": next_year,
        "next_month": next_month,
        "aurum_today": today,
    }
