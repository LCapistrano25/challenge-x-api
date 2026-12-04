"""GET /api/me/invitable-students: busca antes de criar a equipe (#399, item 6)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import EditionFactory
from apps.teams.factories import TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db

URL = "/api/me/invitable-students?search=Mar"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def names(response):
    return {s["name"] for s in response.json()["results"]}


@pytest.fixture
def edition():
    return EditionFactory(status=EditionStatus.PUBLISHED)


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
