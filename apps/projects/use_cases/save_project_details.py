"""UC33 — Cadastrar os dados do projeto. RF30. Regras: RN03."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.projects.exceptions import ChallengeNotSelected, ProjectTitleTaken
from apps.projects.models import Project, ProjectRevision
from apps.projects.rules import (
    ensure_actor_is_team_leader,
    ensure_declaration_is_accepted,
    ensure_project_details_editable,
    ensure_project_has_challenge,
    ensure_project_title_is_free,
    ensure_team_not_disqualified,
)
from apps.teams.models import Team


@transaction.atomic
def save_project_details(
    *,
    actor: User,
    team: Team,
    title: str,
    summary: str,
    objective: str = "",
    problem: str = "",
    methodology: str = "",
    target_audience: str = "",
    location: str = "",
    advisor_name: str = "",
    advisor_email: str = "",
    reference_url: str = "",
    accept_declaration: bool = False,
) -> Project:
    """Grava os dados do projeto; serve para cadastrar e para atualizar.

    Não mexe no desafio nem na categoria. O título sai sem espaços extras.
    Campo opcional omitido fica vazio. A declaração é registrada no primeiro envio
    com accept_declaration; depois disso o registro não muda (#418). Texto alterado
    depois do primeiro cadastro gera uma revisão com o anterior e o novo.

    Levanta NotTeamLeader se o actor não for o líder ativo, TeamDisqualified se a
    equipe estiver desclassificada, ProjectEditingClosed antes da formação ou depois
    do último prazo de entrega, ChallengeNotSelected se a equipe ainda não escolheu o
    desafio, ValidationError se título ou resumo ficarem em branco ou se faltar a
    declaração e ProjectTitleTaken se outro projeto da edição já tem o título.
    """
    # Trava a equipe: duas gravações ao mesmo tempo viram uma depois da outra.
    team = Team.objects.select_for_update().select_related("edition").get(pk=team.pk)

    ensure_actor_is_team_leader(team, actor)
    ensure_team_not_disqualified(team)

    project = Project.objects.filter(team=team).first()
    if project is None:
        raise ChallengeNotSelected()
    ensure_project_details_editable(project)
    ensure_project_has_challenge(project)

    title = " ".join(title.split())
    summary = summary.strip()
    blank = {
        field: "Este campo não pode ficar em branco."
        for field, value in (("title", title), ("summary", summary))
        if not value
    }
    if blank:
        raise ValidationError(blank)
    ensure_declaration_is_accepted(project, accept_declaration)
    ensure_project_title_is_free(project, title)

    details = {
        "title": title,
        "summary": summary,
        "objective": objective.strip(),
        "problem": problem.strip(),
        "methodology": methodology.strip(),
        "target_audience": target_audience.strip(),
        "location": location.strip(),
        "advisor_name": advisor_name.strip(),
        "advisor_email": advisor_email.strip(),
        "reference_url": reference_url.strip(),
    }
    # O primeiro cadastro (título e resumo em branco) não entra no histórico.
    changes = [
        {"field": field, "previous": getattr(project, field), "current": value}
        for field, value in details.items()
        if (project.title or project.summary)
        and getattr(project, field).strip() != value
    ]
    if project.declaration_accepted_at is None:
        details["declaration_accepted_at"] = timezone.now()
        details["declaration_accepted_by"] = actor
    for field, value in details.items():
        setattr(project, field, value)
    try:
        # Savepoint próprio: o IntegrityError não deixa a transação inutilizável.
        with transaction.atomic():
            project.save(update_fields=[*details, "updated_at"])
    except IntegrityError:
        # Duas requisições passam pela checagem acima; o banco desempata.
        if (
            Project.objects.filter(edition=project.edition, title__iexact=title)
            .exclude(pk=project.pk)
            .exists()
        ):
            raise ProjectTitleTaken() from None
        raise
    if changes:
        ProjectRevision.objects.create(
            project=project, edited_by_id=actor.pk, changes=changes
        )
    return project
