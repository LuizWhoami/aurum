from django.contrib import admin
from .models import Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "wallet_type", "institution", "current_balance", "is_archived"]
    list_filter = ["wallet_type", "is_archived", "include_in_net_worth"]
    search_fields = ["name", "institution", "user__email"]
    readonly_fields = ["id", "initial_balance", "current_balance", "created_at", "updated_at"]
