from django.contrib import admin
from .models import ImportBatch

@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ["file_name", "file_format", "wallet", "imported_count", "duplicate_count", "created_at", "user"]
    list_filter = ["file_format"]
