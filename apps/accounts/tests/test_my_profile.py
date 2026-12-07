"""Perfil do aluno: texto de apresentação (item 8 de perfil e equipes)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import StudentFactory, UserFactory
from apps.core.tests.contract import mismatches, schema

pytestmark = pytest.mark.django_db

URL = "/api/me/profile"


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_login(user)
    return client


@pytest.fixture
def student():
    return StudentFactory()


def test_aluno_le_o_proprio_perfil(student):
    response = client_for(student.user).get(URL)

    assert response.status_code == 200
    body = response.json()
    assert mismatches(body, schema("MyProfile")) == []
    assert body["about"] == ""
    assert body["registration_number"] == student.registration_number
    assert body["course"] == {"id": student.course_id, "name": student.course.name}


def test_grava_o_texto_aparado(student):
    response = client_for(student.user).patch(
        URL, {"about": "  Gosto de dados.\nE de campo.  "}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["about"] == "Gosto de dados.\nE de campo."
    student.refresh_from_db()
    assert student.about == "Gosto de dados.\nE de campo."
    assert client_for(student.user).get(URL).json()["about"] == student.about


@pytest.mark.parametrize("about", ["", "   ", " \n\n "])
def test_so_espacos_fica_vazio(student, about):
    student.about = "Antes."
    student.save()

    response = client_for(student.user).patch(URL, {"about": about}, format="json")

    assert response.status_code == 200
    assert response.json()["about"] == ""
    student.refresh_from_db()
    assert student.about == ""


def test_limite_de_500_caracteres_vale(student):
    response = client_for(student.user).patch(URL, {"about": "x" * 500}, format="json")

    assert response.status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"about": "x" * 501},
        {},
        {"about": "a", "term": 3},
        {"about": 1},
        {"about": None},
        {"about": ["a"]},
    ],
)
def test_corpo_invalido_e_400_e_nao_grava(student, body):
    student.about = "Antes."
    student.save()

    response = client_for(student.user).patch(URL, body, format="json")

    assert response.status_code == 400
    student.refresh_from_db()
    assert student.about == "Antes."


@pytest.mark.parametrize("role", [UserRole.TEACHER, UserRole.ADMIN])
@pytest.mark.parametrize("method", ["get", "patch"])
def test_so_aluno_acessa(role, method):
    user = UserFactory(role=role)

    response = getattr(client_for(user), method)(URL, {"about": "a"}, format="json")

    assert response.status_code == 403


@pytest.mark.parametrize("method", ["get", "patch"])
def test_sem_login_e_401(method):
    response = getattr(client_for(), method)(URL, {"about": "a"}, format="json")

    assert response.status_code == 401
