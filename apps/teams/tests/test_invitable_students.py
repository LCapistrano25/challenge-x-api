"""GET /api/teams/{team_id}/invitable-students (#232)."""

from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.factories import StageFactory
from apps.teams.factories import InvitationFactory, TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db


def url(team, search="Mar"):
    return f"/api/teams/{team.pk}/invitable-students?search={search}"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def leader_of(team):
    return team.members.get(role="LEADER", active=True).student.user


def team_in_formation(**kwargs):
    team = TeamFactory(**kwargs)
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=7),
    )
    return team


def student(name, **kwargs):
    return StudentFactory(user__name=name, **kwargs)


def names(response):
    return [s["name"] for s in response.json()["results"]]


def test_lista_alunos_que_podem_ser_convidados_e_segue_o_contrato():
    team = team_in_formation()
    maria = student("Maria Souza")
    student("Mariana Lima")
    student("João Pereira")

    response = client_for(leader_of(team)).get(url(team))

    assert response.status_code == 200
    assert mismatches(response.json(), schema("PaginatedInvitableStudent")) == []
    # A ordem por nome segue a collation do banco; aqui basta o conjunto.
    assert set(names(response)) == {"Maria Souza", "Mariana Lima"}
    [row] = [r for r in response.json()["results"] if r["id"] == maria.pk]
    assert row == {
        "id": maria.pk,
        "name": "Maria Souza",
        "course": {"id": maria.course_id, "name": maria.course.name},
    }


def test_fica_de_fora_quem_nao_pode_receber_convite():
    team = team_in_formation()
    student("Maria Ativa")
    student("Maria Inativa", user__is_active=False)
    student("Maria Sem Confirmar", user__email_confirmed=False)
    TeamMemberFactory(
        team=TeamFactory(edition=team.edition), student=student("Maria Com Equipe")
    )
    InvitationFactory(team=team, student=student("Maria Convidada"))

    response = client_for(leader_of(team)).get(url(team))

    assert names(response) == ["Maria Ativa"]


def test_aluno_de_equipe_de_outra_edicao_aparece():
    team = team_in_formation()
    TeamMemberFactory(team=TeamFactory(), student=student("Maria Outra Edicao"))

    response = client_for(leader_of(team)).get(url(team))

    assert names(response) == ["Maria Outra Edicao"]


@pytest.mark.parametrize("search", ["", "Ma", "%20%20Ma%20%20"])
def test_busca_exige_3_caracteres(search):
    team = team_in_formation()

    response = client_for(leader_of(team)).get(url(team, search))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "search" in response.json()["error"]["details"]


def test_busca_obrigatoria():
    team = team_in_formation()

    response = client_for(leader_of(team)).get(
        f"/api/teams/{team.pk}/invitable-students"
    )

    assert response.status_code == 400


def test_integrante_que_nao_e_lider_recebe_403():
    team = TeamFactory()
    member = TeamMemberFactory(team=team)

    response = client_for(member.student.user).get(url(team))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "not_team_leader"


def test_equipe_inexistente_recebe_404():
    team = TeamFactory()

    response = client_for(leader_of(team)).get(
        "/api/teams/999999/invitable-students?search=Mar"
    )

    assert response.status_code == 404


def test_sem_login_recebe_401():
    assert APIClient().get(url(TeamFactory())).status_code == 401


def test_formacao_encerrada_recebe_409_como_no_convite():
    team = TeamFactory()
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=10),
        ends_at=now - timedelta(days=1),
    )
    student("Maria Souza")

    response = client_for(leader_of(team)).get(url(team))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "formation_closed"


def test_janela_extra_da_equipe_mantem_a_busca_aberta():
    # Mesma regra do convite: vale a janela extra mesmo com a etapa encerrada.
    team = TeamFactory(formation_extended_until=timezone.now() + timedelta(hours=1))
    student("Maria Souza")

    response = client_for(leader_of(team)).get(url(team))

    assert response.status_code == 200
    assert names(response) == ["Maria Souza"]


def test_pagina_limitada_a_20_mesmo_pedindo_mais():
    team = team_in_formation()
    for n in range(21):
        student(f"Maria {n:02d}")

    response = client_for(leader_of(team)).get(url(team) + "&page_size=100")

    assert response.status_code == 200
    assert response.json()["count"] == 21
    assert len(response.json()["results"]) == 20


def test_busca_e_limitada_por_minuto_por_lider():
    rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["invitable_students"]
    limit = int(rate.split("/")[0])
    team = team_in_formation()
    client = client_for(leader_of(team))
    for _ in range(limit):
        assert client.get(url(team)).status_code == 200

    response = client.get(url(team))

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "throttled"
