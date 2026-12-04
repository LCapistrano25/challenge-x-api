"""Mensagem no convite e no pedido de entrada (#399, item 3)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.factories import StageFactory
from apps.teams.enums import MemberRole
from apps.teams.factories import TeamFactory
from apps.teams.models import Invitation, JoinRequest
from apps.teams.serializers import TeamCreateSerializer

pytestmark = pytest.mark.django_db


@pytest.fixture
def team():
    team = TeamFactory()
    now = timezone.now()
    StageFactory(
        edition=team.edition,
        formation=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=7),
    )
    return team


def _client(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def _leader(team):
    return team.members.get(role=MemberRole.LEADER, active=True).student.user


def test_convite_leva_a_mensagem_sem_espacos_nas_pontas(team):
    student = StudentFactory()
    response = _client(_leader(team)).post(
        f"/api/teams/{team.pk}/invitations",
        {"student_id": student.pk, "message": "  Vem para a equipe!  "},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["message"] == "Vem para a equipe!"
    assert mismatches(response.json(), schema("Invitation")) == []
    assert Invitation.objects.get().message == "Vem para a equipe!"


def test_convite_sem_mensagem_devolve_texto_vazio(team):
    response = _client(_leader(team)).post(
        f"/api/teams/{team.pk}/invitations",
        {"student_id": StudentFactory().pk},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["message"] == ""


@pytest.mark.parametrize("value", ["x" * 301, 123])
def test_convite_recusa_mensagem_invalida(team, value):
    response = _client(_leader(team)).post(
        f"/api/teams/{team.pk}/invitations",
        {"student_id": StudentFactory().pk, "message": value},
        format="json",
    )
    assert response.status_code == 400
    assert "message" in response.json()["error"]["details"]
    assert not Invitation.objects.exists()


def test_criar_equipe_aceita_mensagem_nos_convites():
    serializer = TeamCreateSerializer(
        data={"name": "Aurora", "invitations": [{"student_id": 1, "message": "Oi"}]}
    )
    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["invitations"][0]["message"] == "Oi"


def test_pedido_de_entrada_leva_a_mensagem(team):
    student = StudentFactory()
    response = _client(student.user).post(
        f"/api/teams/{team.pk}/join-requests",
        {"message": "Sou de Direito e quero ajudar."},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["message"] == "Sou de Direito e quero ajudar."
    assert mismatches(response.json(), schema("JoinRequest")) == []
    assert JoinRequest.objects.get().message == "Sou de Direito e quero ajudar."


def test_pedido_de_entrada_sem_corpo_continua_valendo(team):
    response = _client(StudentFactory().user).post(
        f"/api/teams/{team.pk}/join-requests"
    )
    assert response.status_code == 201
    assert response.json()["message"] == ""


@pytest.mark.parametrize(
    "body", [{"message": "x" * 301}, {"message": 123}, {"outro": "campo"}]
)
def test_pedido_de_entrada_recusa_corpo_invalido(team, body):
    response = _client(StudentFactory().user).post(
        f"/api/teams/{team.pk}/join-requests", body, format="json"
    )
    assert response.status_code == 400
    assert not JoinRequest.objects.exists()
