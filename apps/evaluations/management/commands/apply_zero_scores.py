from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.editions.enums import EditionStatus, StageKind
from apps.editions.models import Stage
from apps.evaluations.enums import ScoreStatus
from apps.evaluations.models import StageScore
from apps.evaluations.use_cases.apply_zero_for_missing_submission import (
    apply_zero_for_missing_submission,
)
from apps.projects.models import Project
from apps.teams.enums import TeamStatus


class Command(BaseCommand):
    help = (
        "Grava a nota zero das equipes que não entregaram a etapa no prazo (RN24). "
        "Agendar de hora em hora; repetir não muda nada."
    )

    def handle(self, *args, **options):
        stages = Stage.objects.filter(
            edition__status=EditionStatus.PUBLISHED,
            kind=StageKind.SUBMISSION,
            scored=True,
            # A prorrogação só adia o prazo; o caso de uso confere cada equipe.
            ends_at__lt=timezone.now(),
        )
        applied = 0
        for stage in stages:
            for project in Project.objects.filter(
                edition_id=stage.edition_id,
                team__status=TeamStatus.ACTIVE,
            ):
                was_zero = StageScore.objects.filter(
                    project=project,
                    stage=stage,
                    status=ScoreStatus.ZERO_NO_SUBMISSION,
                ).exists()
                if (
                    apply_zero_for_missing_submission(project=project, stage=stage)
                    and not was_zero
                ):
                    applied += 1
        self.stdout.write(f"Notas zero aplicadas: {applied}.")
