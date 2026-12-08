"""Bordas do prazo, do limite e da página nas duas buscas de colegas (#399)."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import StudentFactory, UserFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import EditionFactory, StageFactory
from apps.teams.factories import TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db

ME = "/api/me/invitable-students?search=Mar"
BRT = ZoneInfo("America/Sao_Paulo")
# 23:59:59 de Brasília = 02:59:59 UTC do dia seguinte.
STARTS = datetime(2026, 12, 1, 0, 0, 0, tzinfo=BRT)
ENDS = datetime(2026, 12, 10, 23, 59, 59, tzinfo=BRT)


def team_url(team, search="Mar"):
    return f"/api/teams/{team.pk}/invitable-students?search={search}"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def leader_of(team):
    return team.members.get(role="LEADER", active=True).student.user


def formation(edition, starts_at, ends_at):
    StageFactory(edition=edition, formation=True, starts_at=starts_at, ends_at=ends_at)


def open_now(edition):
    now = timezone.now()
    formation(edition, now - timedelta(days=1), now + timedelta(days=7))


def code(response):
    return response.json()["error"]["code"]


def freeze(monkeypatch, instant):
    monkeypatch.setattr(timezone, "now", lambda: instant)


# --- prazo: etapa ainda não aberta ------------------------------------------


def test_aluno_sem_equipe_com_formacao_ainda_por_abrir_recebe_409():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    now = timezone.now()
    formation(edition, now + timedelta(days=1), now + timedelta(days=8))
    StudentFactory(user__name="Maria Souza")

    response = client_for(StudentFactory().user).get(ME)

    assert response.status_code == 409
    assert code(response) == "formation_closed"


def test_lider_com_formacao_ainda_por_abrir_recebe_409():
    team = TeamFactory()
    now = timezone.now()
    formation(team.edition, now + timedelta(days=1), now + timedelta(days=8))

    response = client_for(leader_of(team)).get(team_url(team))

    assert response.status_code == 409
    assert code(response) == "formation_closed"


def test_edicao_publicada_sem_etapa_de_formacao_recebe_409():
    EditionFactory(status=EditionStatus.PUBLISHED)

    response = client_for(StudentFactory().user).get(ME)

    assert response.status_code == 409
    assert code(response) == "formation_closed"


# --- prazo: os limites exatos, no horário de Brasília -----------------------


@pytest.mark.parametrize(
    ("instant", "status"),
    [
        (STARTS - timedelta(microseconds=1), 409),
        (STARTS, 200),
        (ENDS, 200),
        (ENDS + timedelta(microseconds=1), 409),
    ],
)
def test_aluno_sem_equipe_nos_limites_da_etapa(monkeypatch, instant, status):
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    formation(edition, STARTS, ENDS)
    StudentFactory(user__name="Maria Souza")
    # Congela antes do login: a sessão expira em 30 min.
    freeze(monkeypatch, instant)
    client = client_for(StudentFactory().user)

    response = client.get(ME)

    assert response.status_code == status


@pytest.mark.parametrize(
    ("instant", "status"),
    [
        (STARTS - timedelta(microseconds=1), 409),
        (STARTS, 200),
        (ENDS, 200),
        (ENDS + timedelta(microseconds=1), 409),
    ],
)
def test_lider_nos_limites_da_etapa(monkeypatch, instant, status):
    team = TeamFactory()
    formation(team.edition, STARTS, ENDS)
    freeze(monkeypatch, instant)
    client = client_for(leader_of(team))

    response = client.get(team_url(team))

    assert response.status_code == status


# --- prazo: janela extra do líder -------------------------------------------


def test_lider_com_janela_extra_vencida_recebe_409():
    team = TeamFactory(formation_extended_until=timezone.now() - timedelta(minutes=1))
    now = timezone.now()
    formation(team.edition, now - timedelta(days=10), now - timedelta(days=1))

    response = client_for(leader_of(team)).get(team_url(team))

    assert response.status_code == 409
    assert code(response) == "formation_closed"


@pytest.mark.parametrize(("delta", "status"), [(0, 200), (1, 409)])
def test_lider_no_limite_exato_da_janela_extra(monkeypatch, delta, status):
    team = TeamFactory(formation_extended_until=ENDS)
    freeze(monkeypatch, ENDS + timedelta(microseconds=delta))
    client = client_for(leader_of(team))

    response = client.get(team_url(team))

    assert response.status_code == status


def test_janela_extra_nao_vale_para_quem_ainda_nao_tem_equipe():
    # A busca sem equipe segue a etapa (como o criar equipe), não a janela de outra.
    TeamFactory(formation_extended_until=timezone.now() + timedelta(hours=1))

    response = client_for(StudentFactory().user).get(ME)

    assert response.status_code == 409
    assert code(response) == "formation_closed"


def test_lider_de_equipe_em_edicao_encerrada_recebe_409():
    team = TeamFactory()
    open_now(team.edition)
    team.edition.status = EditionStatus.CLOSED
    team.edition.save(update_fields=["status"])

    response = client_for(leader_of(team)).get(team_url(team))

    assert response.status_code == 409
    assert code(response) == "formation_closed"


def test_formacao_encerrada_vem_antes_da_validacao_da_busca():
    team = TeamFactory()

    lider = client_for(leader_of(team)).get(team_url(team, search=""))
    aluno = client_for(StudentFactory().user).get("/api/me/invitable-students")

    assert lider.status_code == 409
    assert aluno.status_code == 409


# --- permissão antes do prazo: quem não pode buscar não descobre o prazo -----


def test_integrante_nao_lider_recebe_403_mesmo_fora_do_prazo():
    team = TeamFactory()
    member = TeamMemberFactory(team=team)

    response = client_for(member.student.user).get(team_url(team))

    assert response.status_code == 403
    assert code(response) == "not_team_leader"


def test_lider_de_outra_equipe_recebe_403_mesmo_fora_do_prazo():
    team = TeamFactory()
    outro_lider = leader_of(TeamFactory())

    response = client_for(outro_lider).get(team_url(team))

    assert response.status_code == 403
    assert code(response) == "not_team_leader"


def test_equipe_inexistente_fora_do_prazo_recebe_404_e_nao_409():
    team = TeamFactory()

    response = client_for(leader_of(team)).get(
        "/api/teams/999999/invitable-students?search=Mar"
    )

    assert response.status_code == 404


@pytest.mark.parametrize("role", [UserRole.TEACHER, UserRole.ADMIN])
def test_quem_nao_e_aluno_recebe_403_mesmo_fora_do_prazo(role):
    team = TeamFactory()
    EditionFactory(status=EditionStatus.PUBLISHED)
    client = client_for(UserFactory(role=role))

    assert client.get(ME).status_code == 403
    assert client.get(team_url(team)).status_code == 403


def test_sem_login_recebe_401_mesmo_fora_do_prazo():
    team = TeamFactory()
    EditionFactory(status=EditionStatus.PUBLISHED)

    assert APIClient().get(ME).status_code == 401
    assert APIClient().get(team_url(team)).status_code == 401


# --- limite por minuto ------------------------------------------------------


def limit():
    rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["invitable_students"]
    return int(rate.split("/")[0])


def test_limite_soma_as_duas_rotas_e_429_segue_o_formato_de_erro():
    team = TeamFactory()
    open_now(team.edition)
    client = client_for(leader_of(team))
    urls = [team_url(team), ME]
    for n in range(limit()):
        # A rota /me responde 409 (o líder já tem equipe), mas conta no limite.
        assert client.get(urls[n % 2]).status_code in (200, 409)

    for url in urls:
        response = client.get(url)
        assert response.status_code == 429
        body = response.json()
        assert set(body) == {"error"}
        assert body["error"]["code"] == "throttled"
        assert body["error"]["message"]
        assert "details" in body["error"]
        retry = response.headers["Retry-After"]
        assert retry.isdigit() and 0 < int(retry) <= 60


def test_limite_e_por_usuario_na_rota_do_lider():
    team, outra = TeamFactory(), TeamFactory()
    open_now(team.edition)
    open_now(outra.edition)
    client = client_for(leader_of(team))
    for _ in range(limit()):
        client.get(team_url(team))
    assert client.get(team_url(team)).status_code == 429

    assert client_for(leader_of(outra)).get(team_url(outra)).status_code == 200


# --- página -----------------------------------------------------------------


@pytest.fixture
def lider_com_21():
    team = TeamFactory()
    open_now(team.edition)
    for n in range(21):
        StudentFactory(user__name=f"Maria {n:02d}")
    return team, client_for(leader_of(team))


@pytest.mark.parametrize("page_size", ["0", "-1", "abc", "", "20", "21", "99999"])
def test_page_size_invalido_ou_alto_usa_20(lider_com_21, page_size):
    team, client = lider_com_21

    response = client.get(team_url(team) + f"&page_size={page_size}")

    assert response.status_code == 200
    assert len(response.json()["results"]) == 20


def test_page_size_menor_que_20_e_respeitado(lider_com_21):
    team, client = lider_com_21

    response = client.get(team_url(team) + "&page_size=5")

    assert len(response.json()["results"]) == 5


def test_segunda_pagina_com_o_teto_traz_o_resto(lider_com_21):
    team, client = lider_com_21

    response = client.get(team_url(team) + "&page=2&page_size=100")

    assert response.status_code == 200
    assert response.json()["count"] == 21
    assert [s["name"] for s in response.json()["results"]] == ["Maria 20"]
    assert response.json()["next"] is None


@pytest.mark.parametrize("page", ["3", "0", "abc"])
def test_pagina_inexistente_ou_invalida_recebe_404(lider_com_21, page):
    team, client = lider_com_21

    response = client.get(team_url(team) + f"&page={page}")

    assert response.status_code == 404
    assert code(response) == "not_found"


def test_aluno_sem_equipe_page_size_invalido_usa_20():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    open_now(edition)
    for n in range(21):
        StudentFactory(user__name=f"Maria {n:02d}")
    client = client_for(StudentFactory().user)

    for page_size in ("0", "-5", "x"):
        response = client.get(ME + f"&page_size={page_size}")
        assert response.status_code == 200
        assert len(response.json()["results"]) == 20

    response = client.get(ME + "&page=2&page_size=50")
    assert len(response.json()["results"]) == 1


def test_busca_muito_longa_nao_quebra():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    open_now(edition)

    response = client_for(StudentFactory().user).get(
        "/api/me/invitable-students?search=" + "a" * 5000
    )

    assert response.status_code in (200, 400)
