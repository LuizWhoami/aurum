from django.contrib import admin
from .models import InvestmentAsset, InvestmentOperation

@admin.register(InvestmentAsset)
class InvestmentAssetAdmin(admin.ModelAdmin):
    list_display = ["ticker", "name", "asset_class", "invested_amount", "current_value", "user"]
    list_filter = ["asset_class", "is_active"]

@admin.register(InvestmentOperation)
class InvestmentOperationAdmin(admin.ModelAdmin):
    list_display = ["asset", "op_type", "operation_date", "total_amount", "wallet"]
