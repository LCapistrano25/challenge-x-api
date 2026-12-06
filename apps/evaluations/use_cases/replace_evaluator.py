"""Troca de um avaliador do projeto pelo admin. RF37."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.editions.models import Edition
from apps.editions.rules import ensure_edition_not_closed
from apps.evaluations.exceptions import EvaluatorNotAssigned
from apps.evaluations.models import ProjectEvaluator
from apps.evaluations.rules import (
    ensure_project_can_be_drawn,
    ensure_substitute_is_available,
)
from apps.evaluations.use_cases.draw_evaluators import notify_assigned_teachers
from apps.projects.models import Project


@transaction.atomic
def replace_evaluator(
    *, actor: User, project: Project, teacher_id: int, substitute_id: int
) -> ProjectEvaluator:
    """Encerra o vínculo do professor e atribui o substituto escolhido.

    As avaliações finalizadas de quem sai continuam contando na nota.

    Levanta EditionClosed, EvaluatorNotAssigned se o professor não está atribuído
    e ValidationError se o substituto não é um professor disponível do curso ou já
    está no projeto.
    """
    # Mesma trava do sorteio: cron e admin não mexem no projeto ao mesmo tempo.
    edition = Edition.objects.select_for_update().get(pk=project.edition_id)
    ensure_edition_not_closed(edition)
    project = Project.objects.select_related("team", "challenge").get(pk=project.pk)
    link = project.evaluators.filter(
        teacher_id=teacher_id, removed_at__isnull=True
    ).first()
    if link is None:
        raise EvaluatorNotAssigned()
    ensure_project_can_be_drawn(project, edition)
    ensure_substitute_is_available(project, substitute_id)

    link.removed_at = timezone.now()
    link.save(update_fields=["removed_at", "updated_at"])
    substitute = ProjectEvaluator.objects.create(
        project=project, teacher_id=substitute_id, course_id=project.challenge.course_id
    )
    notify_assigned_teachers([substitute])
    return substitute
