from django.db import models

from apps.core.models import TimeStampedModel


class TiebreakChange(TimeStampedModel):
    """Mudança da ordem de desempate: quem, quando, antes e depois (RF06, RF15)."""

    edition = models.ForeignKey(
        "editions.Edition",
        on_delete=models.PROTECT,
        related_name="tiebreak_changes",
        verbose_name="edição",
    )
    changed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="tiebreak_changes",
        verbose_name="alterado por",
    )
    # Listas de {"id", "name"} na ordem do desempate; o nome é o da época.
    previous = models.JSONField("ordem anterior", default=list)
    current = models.JSONField("ordem nova", default=list)

    class Meta:
        verbose_name = "mudança do desempate"
        verbose_name_plural = "mudanças do desempate"

    def __str__(self):
        return f"{self.edition} em {self.created_at:%d/%m/%Y %H:%M}"
