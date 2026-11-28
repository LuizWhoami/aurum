from django.contrib import admin
from .models import LedgerAccount, LedgerEntry, LedgerLine, Transaction


class LedgerLineInline(admin.TabularInline):
    model = LedgerLine
    extra = 0
    readonly_fields = ["ledger_account", "debit", "credit"]


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ["reference_code", "entry_date", "description", "user", "is_reversal"]
    search_fields = ["reference_code", "description", "user__email"]
    readonly_fields = ["id", "reference_code", "entry_date", "description", "source_transaction", "is_reversal"]
    inlines = [LedgerLineInline]


@admin.register(LedgerAccount)
class LedgerAccountAdmin(admin.ModelAdmin):
    list_display = ["name", "account_class", "user", "wallet", "is_system"]
    list_filter = ["account_class", "is_system"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["competence_date", "tx_type", "status", "description", "amount", "wallet", "user"]
    list_filter = ["tx_type", "status"]
    search_fields = ["description", "user__email"]
    readonly_fields = ["id", "idempotency_key", "created_at", "updated_at"]
