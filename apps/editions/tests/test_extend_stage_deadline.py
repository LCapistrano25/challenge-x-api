from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import StageDeadlineExtensionFactory, StageFactory
from apps.editions.models import StageDeadlineExtension

pytestmark = pytest.mark.django_db


def url(stage_id):
    return f"/api/admin/stages/{stage_id}/deadline-extensions"


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


@pytest.fixture
def client(admin):
    client = APIClient()
    client.force_authenticate(admin)
    return client


def published_stage(**kwargs):
    kwargs.setdefault("edition__status", EditionStatus.PUBLISHED)
    stage = StageFactory(**kwargs)
    stage.refresh_from_db()
    return stage


@pytest.fixture
def stage():
    return published_stage()


def post(client, stage, **body):
    body.setdefault("reason", "Calendário")
    body = {
        key: value.isoformat() if hasattr(value, "isoformat") else value
        for key, value in body.items()
    }
    return client.post(url(stage.pk), body, format="json")


def assert_refused(response, stage, status):
    assert response.status_code == status, response.content
    before = (stage.ends_at, stage.evaluation_ends_at)
    stage.refresh_from_db()
    assert (stage.ends_at, stage.evaluation_ends_at) == before
    assert not StageDeadlineExtension.objects.exists()


def test_adia_e_guarda_historico(client, admin, stage):
    old_end, old_evaluation = stage.ends_at, stage.evaluation_ends_at
    later = old_end + timedelta(days=2)

    response = post(client, stage, ends_at=later)

    assert response.status_code == 201, response.content
    data = response.json()
    assert mismatches(data, schema("StageDeadlineExtension")) == []
    assert parse_datetime(data["previous_ends_at"]) == old_end
    assert data["granted_by"] == admin.pk
    assert data["stage_id"] == stage.pk
    stage.refresh_from_db()
    assert (stage.ends_at, stage.evaluation_ends_at) == (later, old_evaluation)


def test_adia_tambem_o_fim_da_avaliacao(client, stage):
    later = stage.evaluation_ends_at + timedelta(days=1)
    evaluation = later + timedelta(days=5)

    response = post(client, stage, ends_at=later, evaluation_ends_at=evaluation)

    assert response.status_code == 201, response.content
    stage.refresh_from_db()
    assert (stage.ends_at, stage.evaluation_ends_at) == (later, evaluation)


def test_segundo_adiamento_acumula_historico(client, stage):
    first = stage.ends_at + timedelta(days=1)
    post(client, stage, ends_at=first)
    post(client, stage, ends_at=first + timedelta(days=1))

    records = StageDeadlineExtension.objects.order_by("pk")
    assert records.count() == 2
    assert records[1].previous_ends_at == first


def test_etapa_ainda_nao_iniciada(client):
    stage = published_stage(starts_at=timezone.now() + timedelta(days=3))

    response = post(client, stage, ends_at=stage.ends_at + timedelta(days=1))

    assert response.status_code == 201, response.content


def test_formacao_sem_avaliacao(client):
    stage = published_stage(formation=True)

    response = post(client, stage, ends_at=stage.ends_at + timedelta(days=1))

    assert response.status_code == 201, response.content
    assert response.json()["evaluation_ends_at"] is None


@pytest.mark.parametrize("delta", [timedelta(0), timedelta(days=-1)])
def test_data_que_nao_adia(client, stage, delta):
    response = post(client, stage, ends_at=stage.ends_at + delta)

    assert_refused(response, stage, 400)
    assert "ends_at" in response.json()["error"]["details"]


def test_avaliacao_ficaria_antes_das_entregas(client, stage):
    response = post(client, stage, ends_at=stage.evaluation_ends_at)

    assert_refused(response, stage, 400)
    assert "evaluation_ends_at" in response.json()["error"]["details"]


def test_avaliacao_que_nao_adia(client, stage):
    response = post(
        client,
        stage,
        ends_at=stage.ends_at + timedelta(days=1),
        evaluation_ends_at=stage.evaluation_ends_at,
    )

    assert_refused(response, stage, 400)
    assert "evaluation_ends_at" in response.json()["error"]["details"]


def test_avaliacao_em_etapa_nao_pontuada(client):
    stage = published_stage(formation=True)

    response = post(
        client,
        stage,
        ends_at=stage.ends_at + timedelta(days=1),
        evaluation_ends_at=stage.ends_at + timedelta(days=9),
    )

    assert_refused(response, stage, 400)
    assert "evaluation_ends_at" in response.json()["error"]["details"]


@pytest.mark.parametrize(
    ("extra", "key"),
    [
        ({"reason": "   "}, "reason"),
        ({"starts_at": "2026-01-01T00:00:00Z"}, "starts_at"),
    ],
)
def test_corpo_invalido(client, stage, extra, key):
    response = post(client, stage, ends_at=stage.ends_at + timedelta(days=1), **extra)

    assert_refused(response, stage, 400)
    assert key in response.json()["error"]["details"]


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        (
            {
                "starts_at": timezone.now() - timedelta(days=30),
                "ends_at": timezone.now() - timedelta(minutes=1),
            },
            "stage_deadline_closed",
        ),
        ({"edition__status": EditionStatus.SETUP}, "edition_not_published"),
        ({"edition__status": EditionStatus.CLOSED}, "edition_closed"),
    ],
)
def test_conflitos(client, kwargs, code):
    stage = published_stage(**kwargs)

    response = post(client, stage, ends_at=timezone.now() + timedelta(days=60))

    assert_refused(response, stage, 409)
    assert response.json()["error"]["code"] == code


def test_professor_recebe_403(stage):
    client = APIClient()
    client.force_authenticate(UserFactory(role=UserRole.TEACHER))

    response = post(client, stage, ends_at=stage.ends_at + timedelta(days=1))

    assert_refused(response, stage, 403)


def test_sem_sessao_recebe_401(stage):
    response = post(APIClient(), stage, ends_at=stage.ends_at + timedelta(days=1))

    assert_refused(response, stage, 401)


def test_etapa_inexistente(client):
    response = client.post(
        url(999999),
        {"ends_at": "2027-01-01T00:00:00Z", "reason": "x"},
        format="json",
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("kwargs", "constraint"),
    [
        (
            {"ends_at": timezone.now(), "previous_ends_at": timezone.now()},
            "stage_extension_postpones_end",
        ),
        ({"reason": ""}, "stage_extension_has_reason"),
    ],
)
def test_constraints_do_historico(kwargs, constraint):
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        StageDeadlineExtensionFactory(**kwargs)


def test_historico_lista_os_adiamentos_da_etapa_em_ordem():
    segundo = StageDeadlineExtensionFactory(granted_at=timezone.now())
    primeiro = StageDeadlineExtensionFactory(
        stage=segundo.stage, granted_at=timezone.now() - timedelta(days=1)
    )
    StageDeadlineExtensionFactory()  # de outra etapa
    client = APIClient()
    client.force_login(UserFactory(role=UserRole.ADMIN))
    rota = f"/api/admin/stages/{segundo.stage_id}/deadline-extensions"

    response = client.get(rota)

    assert response.status_code == 200
    assert [linha["id"] for linha in response.json()] == [primeiro.pk, segundo.pk]
    for linha in response.json():
        assert mismatches(linha, schema("StageDeadlineExtension")) == []


def test_historico_da_etapa_e_so_do_admin():
    extension = StageDeadlineExtensionFactory()
    rota = f"/api/admin/stages/{extension.stage_id}/deadline-extensions"
    client = APIClient()
    assert client.get(rota).status_code == 401
    client.force_login(UserFactory(role=UserRole.STUDENT))
    assert client.get(rota).status_code == 403
    client.force_login(UserFactory(role=UserRole.ADMIN))
    ausente = "/api/admin/stages/999999/deadline-extensions"
    assert client.get(ausente).status_code == 404
