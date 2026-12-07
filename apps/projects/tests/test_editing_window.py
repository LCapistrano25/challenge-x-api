"""Prazo de edição dos textos do projeto ao longo do desafio (RF30)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import ChallengeFactory, EditionFactory, StageFactory
from apps.projects.exceptions import FormationClosed, ProjectEditingClosed
from apps.projects.factories import DeadlineExtensionFactory, ProjectFactory
from apps.projects.selectors import get_details_editable_until
from apps.projects.tests.test_api import client_for, error_code, url
from apps.projects.use_cases.save_project_details import save_project_details
from apps.projects.use_cases.select_category import select_category
from apps.projects.use_cases.select_challenge import select_challenge
from apps.teams.enums import MemberRole, TeamStatus
from apps.teams.factories import TeamFactory

pytestmark = pytest.mark.django_db


def days(n):
    return timezone.now() + timedelta(days=n)


def formation(edition, starts, ends):
    return StageFactory(
        formation=True, edition=edition, starts_at=days(starts), ends_at=days(ends)
    )


def delivery(edition, starts, ends):
    return StageFactory(edition=edition, starts_at=days(starts), ends_at=days(ends))


@pytest.fixture
def team():
    """Equipe com a formação já encerrada."""
    team = TeamFactory()
    formation(team.edition, -20, -10)
    return team


@pytest.fixture
def leader(team):
    return team.members.get(role=MemberRole.LEADER).student.user


@pytest.fixture
def project(team):
    return ProjectFactory(team=team, declaration_accepted_at=timezone.now())


def save(team, leader, **fields):
    return save_project_details(
        actor=leader, team=team, **{"title": "Novo", "summary": "Resumo", **fields}
    )


def assert_editable_until(project, expected):
    project.refresh_from_db()
    assert get_details_editable_until(project) == expected


def assert_closed(team, leader, project):
    title = project.title
    assert_editable_until(project, None)
    with pytest.raises(ProjectEditingClosed):
        save(team, leader)
    project.refresh_from_db()
    assert project.title == title


def test_edita_depois_da_formacao_com_entrega_futura(team, leader, project):
    stage = delivery(team.edition, 5, 15)

    save(team, leader, problem="Vazamentos.")

    project.refresh_from_db()
    assert (project.title, project.problem) == ("Novo", "Vazamentos.")
    assert_editable_until(project, stage.ends_at)


def test_edita_entre_duas_entregas(team, leader, project):
    delivery(team.edition, -9, -5)
    last = delivery(team.edition, 5, 15)

    save(team, leader)

    assert_editable_until(project, last.ends_at)


def test_prorrogacao_depois_da_ultima_etapa_estende_o_prazo(team, leader, project):
    stage = delivery(team.edition, -9, -1)
    extension = DeadlineExtensionFactory(project=project, stage=stage, ends_at=days(2))

    save(team, leader)

    assert_editable_until(project, extension.ends_at)


def test_prorrogacao_de_outra_equipe_nao_vale(team, leader, project):
    stage = delivery(team.edition, -9, -1)
    other = ProjectFactory(team=TeamFactory(edition=team.edition))
    DeadlineExtensionFactory(project=other, stage=stage, ends_at=days(2))

    assert_closed(team, leader, project)


def test_recusa_depois_do_ultimo_prazo(team, leader, project):
    delivery(team.edition, -9, -1)

    assert_closed(team, leader, project)


def test_recusa_antes_da_formacao_mesmo_com_entrega_marcada():
    team = TeamFactory()
    formation(team.edition, 1, 3)
    delivery(team.edition, 5, 15)
    leader = team.members.get(role=MemberRole.LEADER).student.user

    assert_closed(team, leader, ProjectFactory(team=team))


@pytest.mark.parametrize("status", [EditionStatus.SETUP, EditionStatus.CLOSED])
def test_recusa_em_edicao_nao_publicada(team, leader, project, status):
    delivery(team.edition, 5, 15)
    team.edition.status = status
    team.edition.save(update_fields=["status"])

    assert_closed(team, leader, project)


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (TeamStatus.DISQUALIFIED, "team_disqualified"),
        (TeamStatus.DISBANDED, "project_editing_closed"),
    ],
)
def test_equipe_fora_da_disputa_nao_edita(team, leader, project, status, code):
    delivery(team.edition, 5, 15)
    if status == TeamStatus.DISQUALIFIED:
        team.disqualification_reason = "Desclassificada no teste."
        team.disqualified_at = timezone.now()
        team.disqualified_by = UserFactory(role=UserRole.ADMIN)
    team.status = status
    team.save()

    response = client_for(leader).put(
        url(team, "/details"), {"title": "Novo", "summary": "x"}, format="json"
    )

    assert response.status_code == 409
    assert error_code(response) == code
    assert_editable_until(project, None)


def test_janela_extra_de_formacao_continua_editando(team, leader, project):
    team.formation_extended_until = days(1)
    team.save(update_fields=["formation_extended_until"])

    save(team, leader)

    assert_editable_until(project, team.formation_extended_until)


def test_sem_entrega_o_prazo_e_o_fim_da_formacao():
    team = TeamFactory()
    stage = formation(team.edition, -1, 3)

    assert_editable_until(ProjectFactory(team=team), stage.ends_at)


def test_desafio_e_categoria_seguem_presos_a_formacao(team, leader, project):
    delivery(team.edition, 5, 15)
    course = team.members.get(role=MemberRole.LEADER).student.course
    challenge = ChallengeFactory(edition=team.edition, course=course)

    with pytest.raises(FormationClosed):
        select_challenge(actor=leader, team=team, challenge=challenge)
    with pytest.raises(FormationClosed):
        select_category(actor=leader, team=team, category=project.category)


def test_declaracao_continua_exigida_na_edicao_posterior(team, leader):
    delivery(team.edition, 5, 15)
    ProjectFactory(team=team)

    response = client_for(leader).put(
        url(team, "/details"), {"title": "Novo", "summary": "x"}, format="json"
    )

    assert response.status_code == 400
    assert "accept_declaration" in response.data["error"]["details"]


def test_api_devolve_o_prazo_ou_nulo(team, leader, project):
    stage = delivery(team.edition, 5, 15)

    response = client_for(leader).get(url(team))

    assert response.json()["details_editable_until"] is not None
    assert response.data["details_editable_until"].startswith(
        f"{timezone.localtime(stage.ends_at):%Y-%m-%dT%H:%M}"
    )
    assert mismatches(response.json(), schema("Project")) == []

    stage.delete()
    response = client_for(leader).get(url(team))

    assert response.json()["details_editable_until"] is None
    assert mismatches(response.json(), schema("Project")) == []

    refused = client_for(leader).put(
        url(team, "/details"), {"title": "Novo", "summary": "x"}, format="json"
    )
    assert refused.status_code == 409
    assert error_code(refused) == "project_editing_closed"


def test_entrega_de_outra_edicao_nao_estende_o_prazo(team, leader, project):
    delivery(team.edition, -9, -1)
    delivery(EditionFactory(), 5, 15)

    assert_closed(team, leader, project)


def test_painel_do_aluno_traz_o_mesmo_prazo_do_projeto(team, leader, project):
    delivery(team.edition, 5, 15)
    client = client_for(leader)

    dashboard = client.get("/api/me/dashboard").json()

    until = client.get(url(team)).json()["details_editable_until"]
    assert until is not None
    assert dashboard["project"]["details_editable_until"] == until
