import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.core.models import Sdg
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import ChallengeFactory, EditionFactory, EditionSdgFactory


@pytest.fixture
def api_client():
    """Fornece o cliente de testes da API."""
    return APIClient()


@pytest.mark.django_db
def test_api_list_public_sdgs(api_client):
    """Testa se o GET público de ODS retorna 200 OK sem autenticação."""
    response = api_client.get("/api/sdgs")
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.data, list)


@pytest.mark.django_db
def test_api_list_public_sdgs_segue_o_schema_public_sdg(api_client):
    """A rota pública não expõe os campos de administração (#358)."""
    response = api_client.get("/api/sdgs")

    items = response.json()
    assert items
    for item in items:
        assert set(item) == {"id", "number", "title", "description", "icon"}
        assert mismatches(item, schema("PublicSdg")) == []


@pytest.mark.django_db
def test_api_list_admin_sdgs(api_client, admin_user):
    """Testa se o GET admin de ODS retorna 200 OK."""
    api_client.force_authenticate(user=admin_user)
    response = api_client.get("/api/admin/sdgs")
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_api_create_sdg(api_client, admin_user):
    """Testa se o POST admin cadastra ODS com 201 Created."""
    Sdg.objects.all().delete()  # Limpa as ODS iniciais para evitar conflito de número
    api_client.force_authenticate(user=admin_user)

    payload = {"number": 4, "title": "Educação de Qualidade"}
    response = api_client.post("/api/admin/sdgs", data=payload)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["title"] == "Educação de Qualidade"


@pytest.mark.django_db
def test_api_update_sdg(api_client, admin_user):
    """Testa se o PATCH admin atualiza ODS com 200 OK."""
    api_client.force_authenticate(user=admin_user)
    sdg = Sdg.objects.first()

    payload = {"title": "Título Atualizado API"}
    response = api_client.patch(f"/api/admin/sdgs/{sdg.id}", data=payload)

    assert response.status_code == status.HTTP_200_OK
    assert response.data["title"] == "Título Atualizado API"


@pytest.mark.django_db
def test_api_delete_sdg(api_client, admin_user):
    """Testa se o DELETE admin exclui ODS com 204 No Content."""
    api_client.force_authenticate(user=admin_user)
    sdg = Sdg.objects.first()

    response = api_client.delete(f"/api/admin/sdgs/{sdg.id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT


@pytest.mark.django_db
@pytest.mark.parametrize("field,size", [("title", 201), ("icon", 101)])
def test_api_update_sdg_field_too_long_returns_400(api_client, admin_user, field, size):
    """Testa se texto acima do limite da coluna retorna 400, e não 500."""
    sdg = Sdg.objects.first()
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/admin/sdgs/{sdg.pk}", data={field: "a" * size}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert field in response.data["error"]["details"]


@pytest.mark.django_db
def test_api_admin_sdg_response_has_timestamps(api_client, admin_user):
    """Testa se a ODS do admin traz created_at e updated_at, como o schema Sdg."""
    sdg = Sdg.objects.first()
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/admin/sdgs/{sdg.pk}", data={"active": False}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    assert {"created_at", "updated_at"} <= response.data.keys()


@pytest.mark.django_db
def test_api_create_sdg_duplicate_number_returns_409(api_client, admin_user):
    """Número repetido volta 409 sdg_number_taken, como no contrato (#281)."""
    api_client.force_authenticate(user=admin_user)
    number = Sdg.objects.first().number

    response = api_client.post(
        "/api/admin/sdgs", data={"number": number, "title": "Duplicada"}
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"]["code"] == "sdg_number_taken"


@pytest.mark.django_db
def test_api_delete_sdg_in_use_returns_409(api_client, admin_user):
    """ODS usada por desafio volta 409 sdg_in_use, não 500 (#280)."""
    api_client.force_authenticate(user=admin_user)
    sdg = Sdg.objects.first()
    ChallengeFactory(sdg=sdg)

    response = api_client.delete(f"/api/admin/sdgs/{sdg.id}")

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.data["error"]["code"] == "sdg_in_use"


@pytest.mark.django_db
def test_api_delete_sdg_not_found_returns_404(api_client, admin_user):
    api_client.force_authenticate(user=admin_user)

    response = api_client.delete("/api/admin/sdgs/999999")

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_api_list_admin_sdgs_filters_by_active(api_client, admin_user):
    """O filtro active separa ativas de inativas (#282)."""
    api_client.force_authenticate(user=admin_user)
    inactive = Sdg.objects.first()
    inactive.active = False
    inactive.save()

    response = api_client.get("/api/admin/sdgs?active=false")

    assert response.status_code == status.HTTP_200_OK
    assert [s["id"] for s in response.data] == [inactive.id]


@pytest.mark.django_db
def test_api_list_admin_sdgs_invalid_active_returns_400(api_client, admin_user):
    """Filtro active inválido volta 400 validation_error (#282)."""
    api_client.force_authenticate(user=admin_user)

    response = api_client.get("/api/admin/sdgs?active=talvez")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.data["error"]["code"] == "validation_error"
    assert "active" in response.data["error"]["details"]


@pytest.mark.django_db
def test_api_create_sdg_without_number_and_title_returns_400(api_client, admin_user):
    """Testa se o POST sem number e title responde 400, e não 500."""
    api_client.force_authenticate(user=admin_user)

    response = api_client.post("/api/admin/sdgs", data={}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert {"number", "title"} <= response.data["error"]["details"].keys()


@pytest.mark.django_db
@pytest.mark.parametrize("number", [0, 18])
def test_api_create_sdg_numero_fora_da_faixa_aponta_o_campo(
    api_client, admin_user, number
):
    """Número fora de 1 a 17 volta 400 em details.number, como no contrato (#360)."""
    api_client.force_authenticate(user=admin_user)

    response = api_client.post(
        "/api/admin/sdgs",
        {"number": number, "title": "Fora da faixa"},
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert list(error["details"]) == ["number"]
    assert not Sdg.objects.filter(number=number).exists()


@pytest.mark.django_db
def test_api_update_sdg_without_fields_returns_400(api_client, admin_user):
    """Testa se o PATCH sem nenhum campo responde 400 (contrato: minProperties 1)."""
    sdg = Sdg.objects.first()
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(f"/api/admin/sdgs/{sdg.pk}", data={}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_api_create_e_update_sdg_aceitam_descricao_e_icone_nulos(
    api_client, admin_user
):
    Sdg.objects.all().delete()
    api_client.force_authenticate(user=admin_user)

    criada = api_client.post(
        "/api/admin/sdgs",
        {"number": 4, "title": "Educação", "description": None, "icon": None},
        format="json",
    )
    assert criada.status_code == status.HTTP_201_CREATED
    assert (criada.data["description"], criada.data["icon"]) == ("", "")

    url = f"/api/admin/sdgs/{criada.data['id']}"
    api_client.patch(url, {"description": "Texto", "icon": "a.svg"}, format="json")
    limpa = api_client.patch(url, {"description": None, "icon": None}, format="json")

    assert limpa.status_code == status.HTTP_200_OK
    assert (limpa.data["description"], limpa.data["icon"]) == ("", "")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "body", "extra"),
    [
        ("post", {"number": 4, "title": "Educação", "cor": "azul"}, "cor"),
        ("post", {"number": 4, "title": "Educação", "id": 99}, "id"),
        ("patch", {"title": "Novo", "cor": "azul"}, "cor"),
        ("patch", {"title": "Novo", "number": 5}, "number"),
    ],
)
def test_api_sdg_com_campo_desconhecido_retorna_400(
    api_client, admin_user, method, body, extra
):
    """SdgCreate e SdgUpdate são estritos; no PATCH o número não é editável."""
    Sdg.objects.all().delete()
    sdg = Sdg.objects.create(number=9, title="Indústria")
    api_client.force_authenticate(user=admin_user)
    url = "/api/admin/sdgs" if method == "post" else f"/api/admin/sdgs/{sdg.pk}"

    response = getattr(api_client, method)(url, body, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == {extra: ["Campo não permitido."]}
    assert Sdg.objects.count() == 1


# #384: ODS usada em edição encerrada não muda de conteúdo.


def _sdg_closed(via):
    sdg = Sdg.objects.first()
    edition = EditionFactory(status=EditionStatus.CLOSED)
    if via == "edition":
        EditionSdgFactory(edition=edition, sdg=sdg)
    else:
        ChallengeFactory(edition=edition, sdg=sdg)
    return sdg


@pytest.mark.django_db
@pytest.mark.parametrize("via", ["edition", "challenge"])
@pytest.mark.parametrize(
    "body", [{"title": "Outro"}, {"description": "Outra"}, {"icon": "outro.svg"}]
)
def test_api_update_sdg_de_edicao_encerrada_retorna_409(
    api_client, admin_user, via, body
):
    sdg = _sdg_closed(via)
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(f"/api/admin/sdgs/{sdg.pk}", body, format="json")

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json()["error"]["code"] == "sdg_in_use"
    sdg.refresh_from_db()
    assert sdg.title != "Outro" and sdg.icon != "outro.svg"


@pytest.mark.django_db
def test_api_update_sdg_de_edicao_encerrada_aceita_active_e_mesmo_valor(
    api_client, admin_user
):
    sdg = _sdg_closed("edition")
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/admin/sdgs/{sdg.pk}",
        {"title": sdg.title, "active": False},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    sdg.refresh_from_db()
    assert sdg.active is False


@pytest.mark.django_db
def test_api_update_sdg_de_edicao_publicada_continua_editavel(api_client, admin_user):
    sdg = Sdg.objects.first()
    EditionSdgFactory(edition=EditionFactory(status=EditionStatus.PUBLISHED), sdg=sdg)
    api_client.force_authenticate(user=admin_user)

    response = api_client.patch(
        f"/api/admin/sdgs/{sdg.pk}", {"title": "Corrigido"}, format="json"
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.data["title"] == "Corrigido"
