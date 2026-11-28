from django.db import models
from apps.core.models import UserOwnedModel

class ImportBatch(UserOwnedModel):
    class FileFormat(models.TextChoices):
        CSV = "CSV", "Arquivo CSV"
        OFX = "OFX", "Extrato Bancário OFX"

    file_name = models.CharField("Nome do arquivo", max_length=255)
    file_format = models.CharField("Formato", max_length=10, choices=FileFormat.choices)
    wallet = models.ForeignKey("wallets.Wallet", on_delete=models.PROTECT, related_name="import_batches", verbose_name="Carteira destino")
    total_rows = models.PositiveIntegerField("Total lido", default=0)
    imported_count = models.PositiveIntegerField("Importados", default=0)
    duplicate_count = models.PositiveIntegerField("Duplicados ignorados", default=0)
    error_count = models.PositiveIntegerField("Linhas inválidas", default=0)
    notes = models.CharField("Observações", max_length=255, blank=True)

    class Meta:
        verbose_name = "Lote de Importação"
        verbose_name_plural = "Lotes de Importação"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.file_name} ({self.imported_count} importados)"
