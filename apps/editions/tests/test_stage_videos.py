"""Vídeos de orientação por etapa: o admin publica e o aluno assiste."""

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.exceptions import StageNotFound
from apps.editions.factories import (
    EditionFactory,
    StageFactory,
    StageSubmissionFieldFactory,
)
from apps.editions.use_cases.set_stage_videos import set_stage_videos
from apps.projects.factories import ProjectFactory

pytestmark = pytest.mark.django_db

VIDEO = {"title": "Como montar o pitch", "url": "https://youtu.be/abc"}


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


@pytest.fixture
def admin_client(admin):
    return client_for(admin)


def url(stage):
    return f"/api/admin/stages/{stage.pk}/videos"


def put(client, stage, videos):
    return client.put(url(stage), {"videos": videos}, format="json")


def test_grava_substitui_e_lista_vazia_limpa(admin_client):
    stage = StageFactory()
    other = {"title": "Canvas", "url": "http://exemplo.com/canvas"}

    response = put(admin_client, stage, [VIDEO, other])

    assert response.status_code == 200
    assert response.json()["videos"] == [VIDEO, other]
    assert mismatches(response.json(), schema("Stage")) == []
    assert put(admin_client, stage, [other]).json()["videos"] == [other]
    assert put(admin_client, stage, []).json()["videos"] == []
    stage.refresh_from_db()
    assert stage.videos == []


def test_aceita_os_limites_e_remove_espacos_das_pontas(admin_client):
    stage = StageFactory()
    long_url = "https://exemplo.com/" + "a" * 480
    videos = [{"title": f"  {'t' * 150}  ", "url": long_url}] * 10

    response = put(admin_client, stage, videos)

    assert response.status_code == 200, response.json()
    assert response.json()["videos"] == [{"title": "t" * 150, "url": long_url}] * 10


INVALID = [
    [VIDEO] * 11,
    [{**VIDEO, "title": ""}],
    [{**VIDEO, "title": "   "}],
    [{**VIDEO, "title": "t" * 151}],
    [{**VIDEO, "title": 5}],
    [{**VIDEO, "url": "javascript:alert(1)"}],
    [{**VIDEO, "url": "ftp://x"}],
    [{**VIDEO, "url": "JavaScript:alert(1)"}],
    [{**VIDEO, "url": "data:text/html,<script>alert(1)</script>"}],
    [{**VIDEO, "url": "//exemplo.com/video"}],
    [{**VIDEO, "url": "https://exemplo.com/a b"}],
    [{**VIDEO, "url": ""}],
    [{**VIDEO, "url": None}],
    [{**VIDEO, "title": None}],
    [VIDEO, {**VIDEO, "url": "javascript:alert(1)"}],
    [{**VIDEO, "url": "https://exemplo.com/" + "a" * 481}],
    [{**VIDEO, "extra": "x"}],
    [{"title": "Sem link"}],
    [{"url": VIDEO["url"]}],
    ["texto"],
    "texto",
    None,
]


@pytest.mark.parametrize("videos", INVALID)
def test_entrada_invalida_da_400_e_nada_muda(admin_client, videos):
    stage = StageFactory(videos=[VIDEO])

    response = put(admin_client, stage, videos)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    stage.refresh_from_db()
    assert stage.videos == [VIDEO]


@pytest.mark.parametrize("body", [{}, {"videos": [], "name": "x"}, [VIDEO], "x"])
def test_corpo_sem_lista_ou_com_campo_extra_da_400(admin_client, body):
    stage = StageFactory()
    assert admin_client.put(url(stage), body, format="json").status_code == 400


# O Django admin grava pelo model, sem passar pelo serializer.
@pytest.mark.parametrize("videos", INVALID)
def test_model_e_caso_de_uso_recusam_o_mesmo(admin, videos):
    stage = StageFactory()
    with pytest.raises(ValidationError):
        set_stage_videos(actor=admin, stage=stage, videos=videos)
    stage.videos = videos
    with pytest.raises(ValidationError):
        stage.full_clean()


@pytest.mark.parametrize("status", [EditionStatus.SETUP, EditionStatus.PUBLISHED])
def test_vale_em_configuracao_e_publicada(admin_client, status):
    stage = StageFactory(edition=EditionFactory(status=status))
    assert put(admin_client, stage, [VIDEO]).status_code == 200


def test_edicao_encerrada_recusa(admin_client):
    edition = EditionFactory(status=EditionStatus.CLOSED, closed_at=timezone.now())
    stage = StageFactory(edition=edition)

    response = put(admin_client, stage, [VIDEO])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "edition_closed"
    stage.refresh_from_db()
    assert stage.videos == []


@pytest.mark.parametrize(
    "role", [UserRole.STUDENT, UserRole.TEACHER, UserRole.EXTERNAL_REVIEWER]
)
def test_so_admin_grava(role):
    stage = StageFactory()
    assert put(client_for(UserFactory(role=role)), stage, [VIDEO]).status_code == 403


def test_sem_login_da_401():
    assert put(APIClient(), StageFactory(), [VIDEO]).status_code == 401


def test_etapa_inexistente_da_404(admin, admin_client):
    response = admin_client.put(
        "/api/admin/stages/999999/videos", {"videos": []}, format="json"
    )
    assert response.status_code == 404
    stage = StageFactory()
    stage.pk = 999999
    with pytest.raises(StageNotFound):
        set_stage_videos(actor=admin, stage=stage, videos=[])


def test_patch_da_etapa_preserva_e_recusa_videos(admin_client):
    stage = StageFactory(videos=[VIDEO])
    detail = f"/api/admin/stages/{stage.pk}"

    changed = admin_client.patch(detail, {"name": "Outro nome"}, format="json")
    refused = admin_client.patch(detail, {"videos": []}, format="json")

    assert changed.status_code == 200
    assert changed.json()["videos"] == [VIDEO]
    assert refused.status_code == 400
    assert "videos" in refused.json()["error"]["details"]
    stage.refresh_from_db()
    assert stage.videos == [VIDEO]


def test_cronograma_publico_mostra_os_videos():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    StageFactory(edition=edition, videos=[VIDEO])

    response = APIClient().get("/api/public/editions/current")

    assert response.status_code == 200
    stage = response.json()["stages"][0]
    assert stage["videos"] == [VIDEO]
    assert mismatches(stage, schema("StageSchedule")) == []


def test_entregas_e_painel_do_aluno_mostram_os_videos():
    project = ProjectFactory()
    stage = StageFactory(edition=project.edition, videos=[VIDEO])
    StageSubmissionFieldFactory(stage=stage)
    leader = project.team.members.get().student.user

    response = client_for(leader).get(f"/api/projects/{project.pk}/deliverables")

    assert response.status_code == 200
    entry = response.json()[0]
    assert entry["stage"]["videos"] == [VIDEO]
    assert mismatches(entry, schema("StageDeliverable")) == []
    dashboard = client_for(leader).get("/api/me/dashboard").json()
    assert dashboard["stages"][0]["stage"]["videos"] == [VIDEO]
