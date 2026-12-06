from django.db import models


class ProjectRevision(models.Model):
    """Alteração dos textos do projeto; nunca editada, apagada nem pública (RF30)."""

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="revisions",
        verbose_name="projeto",
    )
    edited_by = models.ForeignKey(
        "accounts.Student",
        on_delete=models.PROTECT,
        related_name="project_revisions",
        verbose_name="alterado por",
    )
    # Lista de {"field", "previous", "current"}, um item por texto alterado.
    changes = models.JSONField("alterações")
    created_at = models.DateTimeField("alterado em", auto_now_add=True)

    class Meta:
        verbose_name = "alteração do projeto"
        verbose_name_plural = "alterações do projeto"

    def __str__(self):
        return f"{self.project} em {self.created_at:%d/%m/%Y %H:%M}"
