from django.contrib import admin
from .models import RecurrenceOccurrence, RecurringRule

@admin.register(RecurringRule)
class RecurringRuleAdmin(admin.ModelAdmin):
    list_display = ["title", "tx_type", "amount", "frequency", "next_due_date", "is_active", "user"]
    list_filter = ["tx_type", "frequency", "is_active"]

@admin.register(RecurrenceOccurrence)
class RecurrenceOccurrenceAdmin(admin.ModelAdmin):
    list_display = ["rule", "scheduled_date", "transaction"]
