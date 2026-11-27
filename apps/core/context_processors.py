from datetime import date


def aurum_global_context(request):
    today = date.today()
    try:
        selected_year = int(request.GET.get("year") or request.session.get("aurum_year", today.year))
        selected_month = int(request.GET.get("month") or request.session.get("aurum_month", today.month))
        if not (1 <= selected_month <= 12):
            selected_month = today.month
        if not (2000 <= selected_year <= 2100):
            selected_year = today.year
    except (TypeError, ValueError):
        selected_year = today.year
        selected_month = today.month

    if hasattr(request, "session"):
        request.session["aurum_year"] = selected_year
        request.session["aurum_month"] = selected_month

    return {
        "AURUM_APP_NAME": "AURUM",
        "selected_year": selected_year,
        "selected_month": selected_month,
        "today": today,
        "unread_notifications_count": 0,
    }
