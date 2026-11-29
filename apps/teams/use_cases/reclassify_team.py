"""Reclassificar a situação da equipe pelo administrador (#324, S6). RF51."""

from django.db import transaction

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.rules import ensure_edition_not_closed
from apps.teams.enums import TeamStatus
from apps.teams.exceptions import TeamNotActive, TeamReclassifyRejected
from apps.teams.models import Team
from apps.teams.use_cases.flag_team_status import (
    FlagTeamStatusRejected,
    flag_team_status,
)


@transaction.atomic
def reclassify_team(*, actor: User, team: Team) -> Team:
    """Apura de novo a situação da equipe com a regra do fim da formação.

    Para a equipe marcada incompleta por engano: o admin corrige o que faltava
    (integrante, dados do projeto) e reclassifica. Sem rota no contrato: ação do
    Django admin. Levanta NotAdminActor, TeamNotActive, EditionClosed e
    TeamReclassifyRejected (formação ainda aberta para a equipe).
    """
    ensure_actor_is_admin(actor)
    team = Team.objects.select_for_update().select_related("edition").get(pk=team.pk)
    if team.status != TeamStatus.ACTIVE:
        raise TeamNotActive()
    ensure_edition_not_closed(team.edition)
    team.situation = None
    team.save(update_fields=["situation", "updated_at"])
    try:
        return flag_team_status(team_id=team.pk)
    except FlagTeamStatusRejected as error:
        raise TeamReclassifyRejected(str(error)) from error
