from django.contrib import admin
from .models import Debt, DebtPayment

@admin.register(Debt)
class DebtAdmin(admin.ModelAdmin):
    list_display = ["name", "creditor", "debt_type", "current_balance", "original_amount", "status", "user"]
    list_filter = ["debt_type", "status"]

@admin.register(DebtPayment)
class DebtPaymentAdmin(admin.ModelAdmin):
    list_display = ["debt", "payment_date", "principal_paid", "interest_paid", "total_paid", "wallet"]
