"""GET /api/me/invitable-students: busca antes de criar a equipe (#399, item 6)."""

from datetime import timedelta

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import EditionFactory, StageFactory
from apps.teams.factories import TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db

URL = "/api/me/invitable-students?search=Mar"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def names(response):
    return {s["name"] for s in response.json()["results"]}


def formation(edition, *, open=True):
    now = timezone.now()
    StageFactory(
        edition=edition,
        formation=True,
        starts_at=now - timedelta(days=10),
        ends_at=now + timedelta(days=7) if open else now - timedelta(days=1),
    )


@pytest.fixture
def edition():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    formation(edition)
    return edition


def test_aluno_sem_equipe_busca_colegas_sem_aparecer_na_lista(edition):
    me = StudentFactory(user__name="Marcos Dias")
    StudentFactory(user__name="Maria Souza")
    in_team = StudentFactory(user__name="Mariana Lima")
    TeamMemberFactory(team=TeamFactory(edition=edition), student=in_team)

    response = client_for(me.user).get(URL)

    assert response.status_code == 200, response.json()
    assert mismatches(response.json(), schema("PaginatedInvitableStudent")) == []
    assert names(response) == {"Maria Souza"}


def test_aluno_que_ja_tem_equipe_recebe_409(edition):
    me = StudentFactory(user__name="Marcos Dias")
    TeamMemberFactory(team=TeamFactory(edition=edition), student=me)

    response = client_for(me.user).get(URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "student_already_in_team"


def test_sem_edicao_vigente_recebe_409():
    me = StudentFactory()

    response = client_for(me.user).get(URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_current_edition"


def test_busca_curta_recebe_400(edition):
    me = StudentFactory()

    response = client_for(me.user).get("/api/me/invitable-students?search=Ma")

    assert response.status_code == 400


def test_so_aluno_usa_a_busca(edition):
    from apps.accounts.enums import UserRole
    from apps.accounts.factories import UserFactory

    response = client_for(UserFactory(role=UserRole.TEACHER)).get(URL)

    assert response.status_code == 403


def test_formacao_encerrada_recebe_409_como_no_criar_equipe():
    formation(EditionFactory(status=EditionStatus.PUBLISHED), open=False)
    StudentFactory(user__name="Maria Souza")

    response = client_for(StudentFactory().user).get(URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "formation_closed"


def test_pagina_limitada_a_20_mesmo_pedindo_mais(edition):
    for n in range(21):
        StudentFactory(user__name=f"Maria {n:02d}")

    response = client_for(StudentFactory().user).get(URL + "&page_size=100")

    assert response.status_code == 200
    assert response.json()["count"] == 21
    assert len(response.json()["results"]) == 20


def test_busca_e_limitada_por_minuto_por_aluno(edition):
    rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["invitable_students"]
    limit = int(rate.split("/")[0])
    client = client_for(StudentFactory().user)
    for _ in range(limit):
        assert client.get(URL).status_code == 200

    response = client.get(URL)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "throttled"
    # O limite é de cada aluno: outro aluno continua buscando.
    assert client_for(StudentFactory().user).get(URL).status_code == 200


def test_limite_da_busca_sobrevive_a_enxurrada_de_logins(edition):
    rate = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["invitable_students"]
    client = client_for(StudentFactory().user)
    for _ in range(int(rate.split("/")[0])):
        client.get(URL)
    # Cada e-mail novo no login vira uma entrada no cache; o anônimo não pode
    # encher o cache a ponto de apagar o contador do aluno.
    anonymous = APIClient()
    for n in range(400):
        anonymous.post("/api/auth/sessions/password", {"email": f"x{n}@lixo"})

    assert client.get(URL).status_code == 429
