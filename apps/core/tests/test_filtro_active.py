"""Filtro `active` das listas de administração do catálogo (#359)."""

import pytest
from rest_framework import status
from rest_framework.test import APIClient

ROTAS = ["/api/admin/courses", "/api/admin/sdgs"]


@pytest.fixture
def admin_client(admin_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    return client


@pytest.mark.django_db
@pytest.mark.parametrize("rota", ROTAS)
@pytest.mark.parametrize("valor", ["abc", "talvez", "1", "yes"])
def test_filtro_active_invalido_devolve_details_em_lista(admin_client, rota, valor):
    """Erro de validação traz campo -> lista de mensagens, como no contrato."""
    response = admin_client.get(rota, {"active": valor})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["error"] == {
        "code": "validation_error",
        "message": "Dados inválidos.",
        "details": {"active": ["Use true ou false."]},
    }


@pytest.mark.django_db
@pytest.mark.parametrize("rota", ROTAS)
@pytest.mark.parametrize("valor", ["true", "false", "TRUE", ""])
def test_filtro_active_continua_aceitando_os_mesmos_valores(admin_client, rota, valor):
    response = admin_client.get(rota, {"active": valor})

    assert response.status_code == status.HTTP_200_OK
