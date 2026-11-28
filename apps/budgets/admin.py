from django.contrib import admin
from .models import Budget

@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ["category", "reference_month", "planned_amount", "alert_threshold_pct", "user"]
    list_filter = ["reference_month"]
