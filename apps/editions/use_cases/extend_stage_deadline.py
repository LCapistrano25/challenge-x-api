"""UC07 (adiamento) — Adiar o prazo de uma etapa publicada. RF07, #333."""

from datetime import datetime

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.enums import EditionStatus
from apps.editions.exceptions import EditionNotPublished
from apps.editions.models import Edition, Stage, StageDeadlineExtension
from apps.editions.rules import (
    ensure_edition_not_closed,
    ensure_stage_deadline_can_be_extended,
)
from apps.editions.selectors import list_active_team_members
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification


@transaction.atomic
def extend_stage_deadline(
    *,
    actor: User,
    stage: Stage,
    ends_at: datetime,
    reason: str,
    evaluation_ends_at: datetime | None = None,
) -> StageDeadlineExtension:
    """Adia o prazo da etapa para todas as equipes e grava o histórico.

    Levanta NotAdminActor se o actor não for admin, EditionClosed ou
    EditionNotPublished conforme a edição, StageDeadlinePassed se o prazo atual
    venceu e ValidationError se as datas não adiam ou a justificativa for vazia.
    """
    ensure_actor_is_admin(actor)
    edition = Edition.objects.select_for_update().get(pk=stage.edition_id)
    ensure_edition_not_closed(edition)
    if edition.status != EditionStatus.PUBLISHED:
        raise EditionNotPublished(
            "Somente edições publicadas têm o prazo adiado por esta rota."
        )
    stage = Stage.objects.select_for_update().get(pk=stage.pk)
    ensure_stage_deadline_can_be_extended(
        stage, ends_at=ends_at, evaluation_ends_at=evaluation_ends_at
    )

    extension = StageDeadlineExtension(
        stage=stage,
        previous_ends_at=stage.ends_at,
        ends_at=ends_at,
        previous_evaluation_ends_at=stage.evaluation_ends_at,
        evaluation_ends_at=evaluation_ends_at or stage.evaluation_ends_at,
        reason=reason.strip(),
        granted_by=actor,
    )
    extension.full_clean()
    extension.save()
    stage.ends_at = extension.ends_at
    stage.evaluation_ends_at = extension.evaluation_ends_at
    stage.save(update_fields=["ends_at", "evaluation_ends_at", "updated_at"])
    _notify_teams(stage)
    return extension


def _notify_teams(stage: Stage) -> None:
    until = f"{timezone.localtime(stage.ends_at):%d/%m/%Y às %H:%M}"
    for member in list_active_team_members(stage.edition_id):
        create_notification(
            user=member.student.user,
            notification_type=NotificationType.DELIVERABLE,
            title="Prazo prorrogado",
            message=f"O prazo da etapa {stage.name} agora vai até {until}.",
            link=f"/equipes/{member.team_id}",
        )
