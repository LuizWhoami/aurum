from django.contrib import admin
from .models import FinancialGoal, GoalContribution

@admin.register(FinancialGoal)
class FinancialGoalAdmin(admin.ModelAdmin):
    list_display = ["name", "purpose", "current_amount", "target_amount", "target_date", "status", "user"]
    list_filter = ["purpose", "status"]

@admin.register(GoalContribution)
class GoalContributionAdmin(admin.ModelAdmin):
    list_display = ["goal", "movement_type", "amount", "movement_date", "wallet"]
