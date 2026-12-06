"""UC06 — Define a ordem de desempate da edição (RF06, RF15, Art. 24)."""

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.models import Criterion, Edition, TiebreakChange
from apps.editions.rules import ensure_edition_not_closed, ensure_tiebreak_criteria
from apps.editions.selectors import list_tiebreak_snapshot


@transaction.atomic
def set_tiebreak_order(
    *, actor: User, edition: Edition, criterion_ids: list[int]
) -> bool:
    """Troca a ordem inteira; quem fica fora da lista deixa de desempatar.

    Vale com avaliações existentes e edição publicada, até a homologação. Nome e
    rubrica não passam por aqui. O ranking já calculado (e o pódio) é refeito;
    os finalistas não são trocados. Devolve se o ranking foi recalculado.

    Levanta NotAdminActor, EditionClosed, ResultsAlreadyApproved e
    ValidationError se a lista repetir critério ou trouxer um de outra edição.
    """
    # results está acima de editions: import tardio para não fechar o ciclo.
    from apps.results.models import ProjectResult
    from apps.results.rules import ensure_results_not_approved
    from apps.results.use_cases.calculate_results import calculate_results
    from apps.results.use_cases.compute_awards import compute_awards

    ensure_actor_is_admin(actor)
    edition = Edition.objects.select_for_update().get(pk=edition.pk)
    ensure_edition_not_closed(edition)
    ensure_results_not_approved(edition)
    ensure_tiebreak_criteria(edition, criterion_ids)

    previous = list_tiebreak_snapshot(edition)
    if [item["id"] for item in previous] == criterion_ids:
        return False

    now = timezone.now()
    criteria = Criterion.objects.filter(edition=edition)
    # Zera antes de gravar: a posição é única na edição e a troca a repetiria.
    criteria.update(tiebreak_order=None, updated_at=now)
    for position, criterion_id in enumerate(criterion_ids, start=1):
        criteria.filter(pk=criterion_id).update(tiebreak_order=position)
    TiebreakChange.objects.create(
        edition=edition,
        changed_by=actor,
        previous=previous,
        current=list_tiebreak_snapshot(edition),
    )

    results = ProjectResult.objects.filter(project__edition=edition)
    if not results.filter(final_score__isnull=False).exists():
        return False
    had_awards = results.filter(category_rank__isnull=False).exists()
    calculate_results(actor=actor, edition=edition)
    # O pódio usa o mesmo desempate; deixado como estava, seria homologado velho.
    if had_awards and results.filter(finalist=True).exists():
        compute_awards(actor=actor, edition=edition)
    return True
