"""Bordas do resumo do projeto: e-mail da orientadora, limites e queries."""

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.editions.factories import StageFactory
from apps.projects.factories import ProjectFactory
from apps.teams.factories import JoinRequestFactory, TeamFactory

pytestmark = pytest.mark.django_db

EMAIL = "orientadora-secreta@exemplo.com"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def leader_of(team):
    return team.members.get(role="LEADER", active=True).student.user


def test_email_da_orientadora_nao_sai_em_nenhuma_rota_de_equipe_ou_pedido():
    team = TeamFactory()
    ProjectFactory(team=team, advisor_email=EMAIL, advisor_name="Dra. X")
    join = JoinRequestFactory(team=team, student=StudentFactory())
    outsider = StudentFactory()
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=7),
    )
    leader = client_for(leader_of(team))
    student = client_for(join.student.user)

    responses = [
        client_for(outsider.user).get("/api/teams"),
        client_for(outsider.user).get(f"/api/teams?search={team.name}"),
        leader.get(f"/api/teams/{team.pk}/join-requests"),
        student.get("/api/me/join-requests"),
        client_for(outsider.user).post(
            f"/api/teams/{team.pk}/join-requests", {"message": "oi"}, format="json"
        ),
        leader.post(
            f"/api/join-requests/{join.pk}/respond",
            {"status": "REJECTED"},
            format="json",
        ),
        leader.get("/api/me/invitations"),
        leader.get(f"/api/teams/{team.pk}/invitations"),
        APIClient().get("/api/teams"),
    ]

    assert [r.status_code for r in responses[4:6]] == [201, 200]
    for response in responses:
        assert "advisor_email" not in response.content.decode()
        assert EMAIL not in response.content.decode()


def test_campos_no_limite_maximo_voltam_inteiros():
    team = TeamFactory()
    ProjectFactory(
        team=team,
        target_audience="a" * 200,
        location="l" * 200,
        advisor_name="n" * 150,
        reference_url="https://e.com/" + "x" * 986,
        problem="p" * 5000,
    )

    project = _listing(team)["project"]

    assert len(project["target_audience"]) == 200
    assert len(project["location"]) == 200
    assert len(project["advisor_name"]) == 150
    assert len(project["reference_url"]) == 1000
    assert len(project["problem"]) == 5000


def test_esquema_estranho_gravado_no_banco_volta_como_texto():
    team = TeamFactory()
    project = ProjectFactory(team=team)
    type(project).objects.filter(pk=project.pk).update(
        reference_url="javascript:alert(1)"
    )

    response = client_for(StudentFactory().user).get("/api/teams")

    assert response.status_code == 200
    assert _row(response, team)["project"]["reference_url"] == "javascript:alert(1)"


def test_pedidos_nao_consultam_o_projeto_por_equipe():
    student = StudentFactory()
    for _ in range(4):
        join = JoinRequestFactory(team=TeamFactory(), student=student)
        ProjectFactory(team=join.team)
    client = client_for(student.user)

    with CaptureQueriesContext(connection) as queries:
        response = client.get("/api/me/join-requests")

    assert len(response.json()) == 4
    assert [q for q in queries if 'FROM "projects_project"' in q["sql"]] == []


def test_pedidos_tem_o_mesmo_numero_de_queries_com_mais_equipes():
    student = StudentFactory()
    client = client_for(student.user)

    def count():
        with CaptureQueriesContext(connection) as queries:
            client.get("/api/me/join-requests")
        return len(queries)

    ProjectFactory(team=JoinRequestFactory(student=student).team)
    few = count()
    for _ in range(5):
        ProjectFactory(team=JoinRequestFactory(student=student).team)

    assert count() == few


def test_permissoes_da_listagem_continuam():
    assert APIClient().get("/api/teams").status_code in (200, 401, 403)
    assert APIClient().get("/api/me/join-requests").status_code == 401
    team = TeamFactory()
    outsider = client_for(StudentFactory().user)
    assert outsider.get(f"/api/teams/{team.pk}/join-requests").status_code in (403, 404)


def _row(response, team):
    return next(r for r in response.json()["results"] if r["id"] == team.pk)


def _listing(team):
    response = client_for(StudentFactory().user).get("/api/teams")
    assert response.status_code == 200
    return _row(response, team)


SUMMARY_KEYS = {
    "title",
    "summary",
    "objective",
    "problem",
    "methodology",
    "target_audience",
    "location",
    "advisor_name",
    "reference_url",
    "challenge",
    "category",
}


def test_toda_rota_com_resumo_traz_exatamente_os_campos_do_contrato():
    team = TeamFactory()
    ProjectFactory(team=team, advisor_email=EMAIL, advisor_name="Dra. X")
    join = JoinRequestFactory(team=team, student=StudentFactory())
    applicant = StudentFactory()
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=7),
    )
    leader = client_for(leader_of(team))

    listing = client_for(applicant.user).get("/api/teams")
    received = leader.get(f"/api/teams/{team.pk}/join-requests")
    mine = client_for(join.student.user).get("/api/me/join-requests")
    created = client_for(applicant.user).post(
        f"/api/teams/{team.pk}/join-requests", {"message": "oi"}, format="json"
    )
    responded = leader.post(
        f"/api/join-requests/{join.pk}/respond", {"status": "REJECTED"}, format="json"
    )

    responses = (listing, received, mine, created, responded)
    assert [r.status_code for r in responses] == [200, 200, 200, 201, 200]
    projects = [
        _row(listing, team)["project"],
        received.json()[0]["team"]["project"],
        mine.json()[0]["team"]["project"],
        created.json()["team"]["project"],
        responded.json()["team"]["project"],
    ]
    for project in projects:
        assert set(project) == SUMMARY_KEYS
        assert project["advisor_name"] == "Dra. X"


def test_pedido_para_equipe_sem_projeto_traz_resumo_nulo():
    team = TeamFactory()
    join = JoinRequestFactory(team=team, student=StudentFactory())

    mine = client_for(join.student.user).get("/api/me/join-requests")
    received = client_for(leader_of(team)).get(f"/api/teams/{team.pk}/join-requests")

    assert mine.json()[0]["team"]["project"] is None
    assert received.json()[0]["team"]["project"] is None


def test_pedido_para_equipe_com_projeto_sem_desafio_traz_resumo_nulo():
    team = TeamFactory()
    ProjectFactory(team=team, challenge=None, advisor_email=EMAIL)
    join = JoinRequestFactory(team=team, student=StudentFactory())

    mine = client_for(join.student.user).get("/api/me/join-requests")

    assert mine.json()[0]["team"]["project"] is None
    assert EMAIL not in mine.content.decode()


def test_pedidos_recebidos_tem_o_mesmo_numero_de_queries_com_mais_pedidos():
    team = TeamFactory()
    ProjectFactory(team=team)
    client = client_for(leader_of(team))

    def count():
        with CaptureQueriesContext(connection) as queries:
            response = client.get(f"/api/teams/{team.pk}/join-requests")
        assert response.status_code == 200
        return len(queries)

    JoinRequestFactory(team=team, student=StudentFactory())
    few = count()
    for _ in range(5):
        JoinRequestFactory(team=team, student=StudentFactory())

    assert count() == few


def test_resumo_do_projeto_nao_soma_queries_na_listagem():
    # Integrantes e cursos já custam queries por equipe (antes desta entrega);
    # aqui só se mede o custo do resumo: com e sem projeto, mesmo número.
    client = client_for(StudentFactory().user)
    teams = [TeamFactory() for _ in range(4)]

    def count():
        with CaptureQueriesContext(connection) as queries:
            response = client.get("/api/teams")
        assert response.status_code == 200
        return len(queries)

    without = count()
    for team in teams:
        ProjectFactory(team=team)

    assert count() == without
