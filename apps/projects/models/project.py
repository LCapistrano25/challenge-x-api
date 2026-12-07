from uuid import uuid4

from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.core.models import TimeStampedModel
from apps.projects.enums import ProjectStatus
from apps.projects.rules import ensure_project_in_team_edition


def new_verification_code():
    return uuid4().hex


class Project(TimeStampedModel):
    """Projeto da equipe; curso e ODS vêm do desafio (RF29, RF30, RF34)."""

    team = models.OneToOneField(
        "teams.Team", on_delete=models.PROTECT, related_name="project"
    )
    # Repetido da equipe para a unicidade do título; rules garante que não diverge.
    edition = models.ForeignKey(
        "editions.Edition", on_delete=models.PROTECT, related_name="projects"
    )
    # Título, resumo e desafio ficam em branco até a equipe preencher: o desafio
    # vem antes (RF29) e some quando o curso perde representante (RF26). P-25.
    title = models.CharField(max_length=200, blank=True)
    summary = models.TextField(blank=True)
    objective = models.TextField(blank=True)
    # Dados descritivos, todos opcionais (RF30, #417).
    problem = models.TextField("problema identificado", blank=True)
    methodology = models.TextField("metodologia e plano de desenvolvimento", blank=True)
    target_audience = models.CharField(
        "público beneficiado", max_length=200, blank=True
    )
    location = models.CharField("local de aplicação", max_length=200, blank=True)
    advisor_name = models.CharField("docente orientadora", max_length=150, blank=True)
    # Dado pessoal de terceiro: nunca sai em rota pública (#417).
    advisor_email = models.EmailField("e-mail da orientadora", blank=True)
    # O URLField sozinho aceita ftp, e o admin só valida pelo model (#417).
    reference_url = models.URLField(
        "link de referência",
        max_length=1000,
        blank=True,
        validators=[URLValidator(schemes=["http", "https"])],
    )
    # Declaração marcada pela liderança; vale uma vez por projeto (#418).
    declaration_accepted_at = models.DateTimeField(
        "declaração aceita em", null=True, blank=True
    )
    declaration_accepted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        verbose_name="declaração aceita por",
    )
    challenge = models.ForeignKey(
        "editions.Challenge",
        on_delete=models.PROTECT,
        related_name="projects",
        null=True,
        blank=True,
    )
    category = models.ForeignKey(
        "editions.Category",
        on_delete=models.PROTECT,
        related_name="projects",
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=20, choices=ProjectStatus, default=ProjectStatus.IN_PROGRESS
    )

    class Meta:
        verbose_name = "projeto"
        verbose_name_plural = "projetos"
        constraints = [
            # Título único na edição sem diferenciar maiúsculas (RN03); os
            # espaços extras saem no save. Título em branco não conta.
            models.UniqueConstraint(
                "edition",
                Lower("title"),
                condition=~Q(title=""),
                name="unique_project_title_per_edition",
            ),
        ]

    def save(self, *args, **kwargs):
        self.title = " ".join(self.title.split())
        super().save(*args, **kwargs)

    def clean(self):
        if self.team_id and self.edition_id:
            ensure_project_in_team_edition(self)

    def __str__(self):
        return self.title or f"Projeto de {self.team}"
