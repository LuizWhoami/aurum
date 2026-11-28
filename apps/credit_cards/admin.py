from django.contrib import admin
from .models import CreditCard, CreditCardStatement, InstallmentPlan


@admin.register(CreditCard)
class CreditCardAdmin(admin.ModelAdmin):
    list_display = ["name", "brand", "last_four_digits", "credit_limit", "closing_day", "due_day", "user", "is_active"]
    list_filter = ["brand", "is_active"]
    search_fields = ["name", "user__email"]


@admin.register(CreditCardStatement)
class CreditCardStatementAdmin(admin.ModelAdmin):
    list_display = ["credit_card", "reference_month", "due_date", "total_amount", "paid_amount", "status"]
    list_filter = ["status"]


@admin.register(InstallmentPlan)
class InstallmentPlanAdmin(admin.ModelAdmin):
    list_display = ["description", "credit_card", "total_amount", "installments_count", "purchase_date"]
