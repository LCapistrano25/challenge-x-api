"""Resumo do projeto na busca e nos pedidos; `about` só para quem deve (item 4 e 8)."""

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import StageFactory
from apps.projects.factories import ProjectFactory
from apps.teams.factories import JoinRequestFactory, TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db

SECRET = "SEGREDO-DE-APRESENTACAO"
NEW = (
    "problem",
    "methodology",
    "target_audience",
    "location",
    "advisor_name",
    "reference_url",
)


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def leader_of(team):
    return team.members.get(role="LEADER", active=True).student.user


def listing(team=None):
    viewer = StudentFactory()
    response = client_for(viewer.user).get("/api/teams")
    assert response.status_code == 200
    rows = response.json()["results"]
    return rows if team is None else next(r for r in rows if r["id"] == team.pk)


@pytest.fixture
def team():
    team = TeamFactory()
    ProjectFactory(
        team=team, title="Sensor", summary="Resumo.", objective="Reduzir perdas."
    )
    return team


def test_listagem_traz_o_resumo_do_projeto(team):
    row = listing(team)

    project = row["project"]
    assert mismatches(row, schema("TeamListing")) == []
    assert project["title"] == "Sensor"
    assert project["summary"] == "Resumo."
    assert project["objective"] == "Reduzir perdas."
    assert project["challenge"]["course"]["name"]
    assert project["challenge"]["sdg"]["number"]
    assert project["category"]["name"]
    assert set(project) == {
        "title",
        "summary",
        "objective",
        "challenge",
        "category",
        *NEW,
    }


def test_resumo_traz_os_campos_descritivos_sem_o_email_do_orientador():
    team = TeamFactory()
    ProjectFactory(
        team=team,
        problem="P",
        methodology="M",
        target_audience="A",
        location="L",
        advisor_name="Orientadora",
        advisor_email="orientadora@exemplo.com",
        reference_url="https://exemplo.com/ref",
    )
    join = JoinRequestFactory(team=team, student=StudentFactory())

    row = listing(team)
    mine = client_for(join.student.user).get("/api/me/join-requests")
    received = client_for(leader_of(team)).get(f"/api/teams/{team.pk}/join-requests")

    for project in (
        row["project"],
        mine.json()[0]["team"]["project"],
        received.json()[0]["team"]["project"],
    ):
        assert project["problem"] == "P"
        assert project["methodology"] == "M"
        assert project["target_audience"] == "A"
        assert project["location"] == "L"
        assert project["advisor_name"] == "Orientadora"
        assert project["reference_url"] == "https://exemplo.com/ref"
        assert "advisor_email" not in project
    assert "orientadora@exemplo.com" not in mine.content.decode()
    assert mismatches(row, schema("TeamListing")) == []


def test_campos_descritivos_vazios_voltam_como_texto_vazio():
    team = TeamFactory()
    ProjectFactory(
        team=team,
        problem="",
        methodology="",
        target_audience="",
        location="",
        advisor_name="",
        reference_url="",
    )

    project = listing(team)["project"]

    assert {project[f] for f in NEW} == {""}


def test_sem_projeto_ou_sem_desafio_o_resumo_e_nulo():
    no_project = TeamFactory()
    no_challenge = TeamFactory()
    ProjectFactory(team=no_challenge, challenge=None)

    assert listing(no_project)["project"] is None
    assert listing(no_challenge)["project"] is None


def test_sem_titulo_o_resumo_vem_com_titulo_vazio():
    team = TeamFactory()
    ProjectFactory(team=team, title="", summary="")

    project = listing(team)["project"]

    assert project["title"] == ""
    assert project["challenge"] is not None


def test_sem_categoria_o_resumo_vem_com_categoria_nula():
    team = TeamFactory()
    ProjectFactory(team=team, category=None)

    assert listing(team)["project"]["category"] is None


def test_listagem_nao_consulta_o_projeto_por_equipe():
    for _ in range(3):
        ProjectFactory(team=TeamFactory())
    client = client_for(StudentFactory().user)

    with CaptureQueriesContext(connection) as queries:
        response = client.get("/api/teams")

    assert len(response.json()["results"]) == 3
    separate = [q for q in queries if 'FROM "projects_project"' in q["sql"]]
    assert separate == []


def test_about_nao_vaza_na_busca_de_equipes_nem_na_de_alunos(team):
    team.edition.status = EditionStatus.PUBLISHED
    team.edition.save()
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=7),
    )
    StudentFactory(about=SECRET, user__name="Beto Solto")
    TeamMemberFactory(
        team=team, student=StudentFactory(about=SECRET, user__name="Beto Silva")
    )
    viewer = leader_of(team)

    teams = client_for(StudentFactory().user).get("/api/teams")
    searcher = StudentFactory(user__name="Ana Busca")
    mine = client_for(searcher.user).get("/api/me/invitable-students?search=Beto")
    other = client_for(viewer).get(
        f"/api/teams/{team.pk}/invitable-students?search=Beto"
    )

    assert SECRET not in teams.content.decode()
    assert mine.status_code == 200 and "Beto Solto" in mine.content.decode()
    assert SECRET not in mine.content.decode()
    assert other.status_code == 200 and "Beto Solto" in other.content.decode()
    assert SECRET not in other.content.decode()


def test_pedido_recebido_traz_o_projeto_e_a_apresentacao(team):
    student = StudentFactory(about=SECRET)
    JoinRequestFactory(team=team, student=student)

    response = client_for(leader_of(team)).get(f"/api/teams/{team.pk}/join-requests")

    assert response.status_code == 200
    [row] = response.json()
    assert mismatches(row, schema("JoinRequest")) == []
    assert row["student"]["about"] == SECRET
    assert row["team"]["project"]["title"] == "Sensor"


def test_meus_pedidos_trazem_o_projeto_da_equipe(team):
    student = StudentFactory()
    JoinRequestFactory(team=team, student=student)
    JoinRequestFactory(team=TeamFactory(), student=student)  # equipe sem projeto

    response = client_for(student.user).get("/api/me/join-requests")

    rows = {r["team"]["id"]: r for r in response.json()}
    assert (
        mismatches(response.json(), {"type": "array", "items": schema("JoinRequest")})
        == []
    )
    assert rows[team.pk]["team"]["project"]["title"] == "Sensor"
    assert [r["team"]["project"] for r in rows.values()].count(None) == 1


def test_detalhe_da_equipe_traz_o_about_dos_integrantes(team):
    member = TeamMemberFactory(team=team, student=StudentFactory(about=SECRET))

    response = client_for(leader_of(team)).get(f"/api/teams/{team.pk}")

    assert response.status_code == 200
    assert mismatches(response.json(), schema("Team")) == []
    abouts = {
        m["student"]["user_id"]: m["student"]["about"]
        for m in response.json()["members"]
    }
    assert abouts[member.student.user_id] == SECRET
    assert abouts[leader_of(team).pk] == ""
