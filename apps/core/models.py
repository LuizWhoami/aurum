import uuid
from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Modelo abstrato base com chave primária UUIDv4 e carimbos temporais."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField("Criado em", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        abstract = True


class UserOwnedModel(TimeStampedModel):
    """Modelo abstrato para entidades pertencentes exclusivamente a um usuário."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Usuário",
        db_index=True,
    )

    class Meta:
        abstract = True
