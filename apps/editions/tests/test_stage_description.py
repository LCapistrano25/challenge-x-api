"""Descrição da etapa: o admin explica o que entregar e o aluno lê (#399, item 1)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.factories import EditionFactory, StageFactory
from apps.projects.serializers import StageScheduleSerializer as ProjectSchedule
from apps.public.serializers import StageScheduleSerializer as PublicSchedule

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    client = APIClient()
    client.force_authenticate(UserFactory(role=UserRole.ADMIN))
    return client


def _payload(**extra):
    start = timezone.now()
    return {
        "order": 1,
        "name": "Ideia",
        "kind": "SUBMISSION",
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(days=1)).isoformat(),
        "evaluation_ends_at": (start + timedelta(days=2)).isoformat(),
        "max_score": "3.00",
        **extra,
    }


def test_criar_etapa_grava_descricao_sem_espacos_nas_pontas(admin_client):
    edition = EditionFactory()
    response = admin_client.post(
        f"/api/admin/editions/{edition.pk}/stages",
        _payload(description="  Envie o resumo da ideia.  "),
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["description"] == "Envie o resumo da ideia."
    assert mismatches(response.json(), schema("Stage")) == []


def test_criar_etapa_sem_descricao_devolve_texto_vazio(admin_client):
    edition = EditionFactory()
    response = admin_client.post(
        f"/api/admin/editions/{edition.pk}/stages", _payload(), format="json"
    )
    assert response.status_code == 201
    assert response.json()["description"] == ""


def test_patch_altera_so_a_descricao(admin_client):
    stage = StageFactory()
    response = admin_client.patch(
        f"/api/admin/stages/{stage.pk}",
        {"description": "Vídeo de 2 a 5 minutos."},
        format="json",
    )
    assert response.status_code == 200
    stage.refresh_from_db()
    assert stage.description == "Vídeo de 2 a 5 minutos."


@pytest.mark.parametrize("value", [123, "x" * 2001])
def test_descricao_invalida_e_recusada(admin_client, value):
    stage = StageFactory()
    response = admin_client.patch(
        f"/api/admin/stages/{stage.pk}", {"description": value}, format="json"
    )
    assert response.status_code == 400
    assert "description" in response.json()["error"]["details"]


@pytest.mark.parametrize("serializer", [ProjectSchedule, PublicSchedule])
def test_cronograma_do_aluno_e_publico_mostra_descricao(serializer):
    stage = StageFactory(description="Resumo da proposta.")
    data = serializer(stage).data
    assert data["description"] == "Resumo da proposta."
    assert mismatches(dict(data), schema("StageSchedule")) == []


@pytest.mark.parametrize("extra", [{"formats": "pdf"}, {"max_size_mb": 5}])
def test_campo_de_texto_nao_aceita_formato_nem_tamanho(admin_client, extra):
    edition = EditionFactory()
    response = admin_client.post(
        f"/api/admin/editions/{edition.pk}/stages",
        _payload(submission_fields=[{"kind": "TEXT", **extra}]),
        format="json",
    )
    assert response.status_code == 400


def test_etapa_aceita_campo_de_texto(admin_client):
    edition = EditionFactory()
    response = admin_client.post(
        f"/api/admin/editions/{edition.pk}/stages",
        _payload(submission_fields=[{"kind": "TEXT", "label": "Resumo da ideia"}]),
        format="json",
    )
    assert response.status_code == 201, response.json()
    assert response.json()["submission_fields"][0]["kind"] == "TEXT"
