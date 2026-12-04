"""Formato de `details` nos erros de validação de edições (#359)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.editions.factories import EditionFactory


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(UserFactory(role=UserRole.ADMIN))
    return client


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload", [{"min_members": 5, "max_members": 4}, {"min_members": 20}]
)
def test_limites_invertidos_devolvem_details_em_non_field_errors(admin_client, payload):
    """Erro de validação sem campo único vai em details.non_field_errors."""
    edition = EditionFactory()
    before = (edition.min_members, edition.max_members)

    response = admin_client.patch(
        f"/api/admin/editions/{edition.pk}", payload, format="json"
    )

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == {"non_field_errors": [error["message"]]}
    edition.refresh_from_db()
    assert (edition.min_members, edition.max_members) == before
