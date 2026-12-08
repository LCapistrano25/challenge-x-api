from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import IntegrityError, connection, connections
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    EmailDomainFactory,
    ExternalReviewerFactory,
    StudentFactory,
    TeacherFactory,
    UserFactory,
)
from apps.accounts.models import Student, Teacher, TermsAcceptance
from apps.accounts.rules import TERMS_VERSION
from apps.core.factories import CourseFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.tests.test_publish_regulation import (
    restore_catalogs_after_flush,  # noqa: F401 (fixture)
)

# Aceite dos Termos de uso e da Política de privacidade (#418)

pytestmark = pytest.mark.django_db

ACCEPT_URL = "/api/auth/terms-acceptance"


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def accept(client, version=TERMS_VERSION):
    return client.post(ACCEPT_URL, {"accepted_terms_version": version}, format="json")


@pytest.fixture(params=["students", "teachers"])
def registration(request):
    """Cadastro de aluno e de professor: rota, usuário, corpo e model do perfil."""
    course = CourseFactory()
    if request.param == "students":
        role, profile = UserRole.STUDENT, Student
        body = {"registration_number": "1", "course_id": course.pk, "term": 1}
    else:
        role, profile = UserRole.TEACHER, Teacher
        body = {"course_ids": [course.pk]}
    EmailDomainFactory(name="cat.edu.br", role=role)
    user = UserFactory(email="ana@cat.edu.br", role=role)
    return f"/api/auth/{request.param}", user, body, profile


def test_cadastro_grava_o_aceite(registration):
    url, user, body, _ = registration

    response = client_for(user).post(
        url, {**body, "accepted_terms_version": TERMS_VERSION}, format="json"
    )

    assert response.status_code == 201
    assert list(user.terms_acceptances.values_list("version", flat=True)) == [
        TERMS_VERSION
    ]


@pytest.mark.parametrize("extra", [{}, {"accepted_terms_version": "0"}])
def test_cadastro_sem_a_versao_atual_e_recusado(registration, extra):
    url, user, body, profile = registration

    response = client_for(user).post(url, {**body, **extra}, format="json")

    assert response.status_code == 400
    assert "accepted_terms_version" in response.data["error"]["details"]
    assert not profile.objects.exists()
    assert not TermsAcceptance.objects.exists()


@pytest.mark.parametrize("factory", [StudentFactory, TeacherFactory])
def test_quem_ja_tem_perfil_aceita_uma_vez(factory):
    client = client_for(factory().user)
    before = client.get("/api/auth/me").json()

    first, second = accept(client), accept(client)
    after = client.get("/api/auth/me").json()

    assert (before["terms_version"], before["terms_pending"]) == (TERMS_VERSION, True)
    assert (first.status_code, second.status_code) == (204, 204)
    assert after["terms_pending"] is False
    assert TermsAcceptance.objects.count() == 1
    for body in (before, after):
        assert mismatches(body, schema("SessionResponse")) == []
        assert mismatches(body, schema("MicrosoftSessionResponse")) == []


def test_aceite_de_versao_antiga_continua_pendente():
    user = StudentFactory().user
    TermsAcceptance.objects.create(user=user, version="0")

    assert client_for(user).get("/api/auth/me").json()["terms_pending"] is True


def test_versao_diferente_da_atual_e_recusada():
    response = accept(client_for(StudentFactory().user), "0")

    assert response.status_code == 400
    assert response.data["error"]["details"]["accepted_terms_version"] == [
        "Os termos mudaram. Recarregue a página e aceite a versão atual."
    ]
    assert not TermsAcceptance.objects.exists()


@pytest.mark.parametrize(
    "make_user",
    [
        lambda: UserFactory(role=UserRole.STUDENT),
        lambda: UserFactory(role=UserRole.TEACHER),
        lambda: ExternalReviewerFactory().user,
        lambda: UserFactory(role=UserRole.ADMIN),
    ],
    ids=["aluno_sem_perfil", "professor_sem_perfil", "avaliador", "admin"],
)
def test_sem_pendencia_e_sem_acesso_a_rota(make_user):
    client = client_for(make_user())

    assert client.get("/api/auth/me").json()["terms_pending"] is False
    response = accept(client)
    assert response.status_code == 403
    assert response.data["error"]["code"] == "permission_denied"
    assert not TermsAcceptance.objects.exists()


def test_aceite_exige_login():
    response = accept(APIClient())

    assert response.status_code == 401
    assert response.data["error"]["code"] == "not_authenticated"


def test_aceite_sem_csrf_e_recusado():
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(StudentFactory().user)

    assert accept(client).status_code == 403
    assert not TermsAcceptance.objects.exists()


def test_um_aceite_por_pessoa_e_versao():
    user = StudentFactory().user
    TermsAcceptance.objects.create(user=user, version="1")

    with pytest.raises(IntegrityError):
        TermsAcceptance.objects.create(user=user, version="1")


@pytest.mark.parametrize(
    "body",
    [{}, {"accepted_terms_version": None}, {"accepted_terms_version": "1" * 21}],
    ids=["sem_campo", "nulo", "acima_de_20"],
)
def test_corpo_invalido_aponta_o_campo(body):
    response = client_for(StudentFactory().user).post(ACCEPT_URL, body, format="json")

    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"
    assert "accepted_terms_version" in response.data["error"]["details"]
    assert not TermsAcceptance.objects.exists()


def test_versao_nova_pede_outro_aceite_e_guarda_o_antigo(monkeypatch):
    user = StudentFactory().user
    client = client_for(user)
    accept(client)
    old = TermsAcceptance.objects.get()
    new_version = f"{TERMS_VERSION}-nova"
    monkeypatch.setattr("apps.accounts.rules.TERMS_VERSION", new_version)

    assert client.get("/api/auth/me").json()["terms_pending"] is True
    assert accept(client, TERMS_VERSION).status_code == 400
    assert accept(client, new_version).status_code == 204
    assert client.get("/api/auth/me").json()["terms_pending"] is False
    assert list(
        user.terms_acceptances.order_by("pk").values_list("version", "accepted_at")
    )[0] == (TERMS_VERSION, old.accepted_at)
    assert user.terms_acceptances.count() == 2


def test_aceite_com_csrf_valido_passa():
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(StudentFactory().user)
    token = client.get("/api/auth/csrf").json()["csrfToken"]

    response = client.post(
        ACCEPT_URL,
        {"accepted_terms_version": TERMS_VERSION},
        format="json",
        headers={"X-CSRFToken": token},
    )

    assert response.status_code == 204


@pytest.mark.django_db(transaction=True)
@pytest.mark.usefixtures("restore_catalogs_after_flush")
def test_clique_duplo_simultaneo_grava_um_aceite_so():
    user = StudentFactory().user
    both_read = Barrier(2, timeout=10)

    def click():
        reads = []

        # Segura as duas requisições depois de não acharem o registro: as duas inserem.
        def wait_after_first_read(execute, sql, params, many, context):
            result = execute(sql, params, many, context)
            if not reads and 'FROM "accounts_termsacceptance"' in sql:
                reads.append(sql)
                both_read.wait()
            return result

        try:
            with connection.execute_wrapper(wait_after_first_read):
                return accept(client_for(user)).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        clicks = [pool.submit(click) for _ in range(2)]
        statuses = [future.result(timeout=20) for future in clicks]

    assert statuses == [204, 204]
    assert TermsAcceptance.objects.count() == 1
