"""UC18 — Excluir edição em configuração (RF47, #355)."""

from django.db import transaction
from django.db.models.deletion import ProtectedError

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.enums import EditionStatus
from apps.editions.exceptions import EditionInUse, EditionNotInSetup
from apps.editions.models import Edition


@transaction.atomic
def delete_edition(*, actor: User, edition: Edition) -> None:
    """Apaga a configuração e a edição; equipe, projeto ou resultado barram."""
    ensure_actor_is_admin(actor)
    edition = Edition.objects.select_for_update().get(pk=edition.pk)
    if edition.status != EditionStatus.SETUP:
        raise EditionNotInSetup("Somente edições em configuração podem ser excluídas.")
    try:
        # Ordem de baixo para cima: o PROTECT recusa o que ainda tem dependente.
        if hasattr(edition, "final_form"):
            edition.final_form.delete()
        edition.reviewers.all().delete()
        edition.challenges.all().delete()
        edition.sdg_links.all().delete()
        edition.categories.all().delete()
        edition.stages.all().delete()
        edition.tiebreak_changes.all().delete()
        edition.criteria.all().delete()
        edition.delete()
    except ProtectedError as error:
        # A exceção sai do atomic e desfaz as exclusões já feitas.
        raise EditionInUse() from error
