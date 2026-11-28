from django.contrib import admin
from .models import Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent", "flow_type", "user", "is_system", "is_active"]
    list_filter = ["flow_type", "is_system", "is_active"]
    search_fields = ["name", "user__email"]
