"""UC11 — Vincular avaliador externo à edição. RF11."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.models import ExternalReviewer, User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.exceptions import ReviewerAlreadyLinked
from apps.editions.models import Edition, EditionReviewer
from apps.editions.rules import ensure_course_is_active, ensure_edition_not_closed
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification


@transaction.atomic
def link_reviewer_to_edition(
    *, actor: User, edition: Edition, evaluator_id: int, course_id: int | None
) -> EditionReviewer:
    """Vincula o avaliador à edição; course_id nulo = todos os cursos.

    Levanta NotAdminActor, EditionClosed, ValidationError (avaliador ou curso
    inválido) ou ReviewerAlreadyLinked.
    """
    ensure_actor_is_admin(actor)

    # Trava a edição: o encerramento e outro vínculo simultâneo esperam este.
    edition = Edition.objects.select_for_update().get(pk=edition.pk)
    ensure_edition_not_closed(edition)

    reviewer = (
        ExternalReviewer.objects.select_related("user").filter(pk=evaluator_id).first()
    )
    if reviewer is None:
        raise ValidationError({"evaluator_id": "Avaliador externo não encontrado."})
    if course_id is not None:
        ensure_course_is_active(course_id)
    if EditionReviewer.objects.filter(
        edition=edition, reviewer_id=evaluator_id
    ).exists():
        raise ReviewerAlreadyLinked()

    link = EditionReviewer.objects.create(
        edition=edition, reviewer=reviewer, course_id=course_id
    )
    create_notification(
        user=reviewer.user,
        notification_type=NotificationType.EVALUATION,
        title="Convite para a etapa final",
        message=f"Você foi convidado para avaliar os finalistas da edição {edition}.",
        link="/evaluator/finalists",
    )
    return link
