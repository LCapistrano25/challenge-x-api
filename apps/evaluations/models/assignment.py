from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class ProjectEvaluator(TimeStampedModel):
    """Professor sorteado para avaliar o projeto, em todas as etapas (RF37, RF38).

    A saída preenche removed_at: o histórico fica e as avaliações finalizadas
    continuam valendo.
    """

    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.PROTECT,
        related_name="evaluators",
        verbose_name="projeto",
    )
    teacher = models.ForeignKey(
        "accounts.Teacher",
        on_delete=models.PROTECT,
        related_name="assignments",
        verbose_name="professor",
    )
    # Curso do desafio no sorteio: se o desafio mudar de curso, o vínculo caduca.
    course = models.ForeignKey(
        "core.Course",
        on_delete=models.PROTECT,
        related_name="project_evaluators",
        verbose_name="curso",
    )
    assigned_at = models.DateTimeField("atribuído em", default=timezone.now)
    removed_at = models.DateTimeField("removido em", null=True, blank=True)

    class Meta:
        verbose_name = "avaliador do projeto"
        verbose_name_plural = "avaliadores dos projetos"
        constraints = [
            models.UniqueConstraint(
                fields=["project", "teacher"],
                condition=Q(removed_at__isnull=True),
                name="unique_active_project_evaluator",
            ),
        ]

    def __str__(self):
        return f"{self.project} — {self.teacher}"
