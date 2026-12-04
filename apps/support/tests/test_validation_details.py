"""Formato de `details` nos erros de validação dos chamados (#359)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.support.factories import SupportTicketFactory

pytestmark = pytest.mark.django_db


def client_for(role):
    client = APIClient()
    client.force_authenticate(UserFactory(role=role))
    return client


def assert_details(response, details):
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == details


def test_filtro_status_dos_meus_chamados():
    response = client_for(UserRole.STUDENT).get("/api/support/tickets?status=FOO")

    assert_details(response, {"status": ["Status inválido."]})


@pytest.mark.parametrize(
    ("query", "details"),
    [
        ("status=FOO", {"status": ["Status inválido."]}),
        ("priority=FOO", {"priority": ["Prioridade inválida."]}),
        ("assigned_to=abc", {"assigned_to": ["Informe um ID numérico válido."]}),
    ],
)
def test_filtros_da_lista_do_admin(query, details):
    response = client_for(UserRole.ADMIN).get(f"/api/admin/support/tickets?{query}")

    assert_details(response, details)


def test_atribuir_a_usuario_inexistente():
    ticket = SupportTicketFactory()

    response = client_for(UserRole.ADMIN).patch(
        f"/api/admin/support/tickets/{ticket.id}",
        {"assigned_to": 999999},
        format="json",
    )

    assert_details(response, {"assigned_to": ["Usuário não encontrado."]})
    ticket.refresh_from_db()
    assert ticket.assigned_to is None
