import pytest
from django.db import IntegrityError, connection

from apps.accounts.models import User
from apps.core.models import Course, Sdg
from apps.editions.enums import EditionStatus
from apps.editions.factories import ChallengeFactory, EditionFactory, EditionSdgFactory

pytestmark = pytest.mark.django_db


def test_database_connection():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        assert cursor.fetchone() == (1,)


def course(**fields):
    data = {"name": "Curso de Teste", "term_count": 8}
    return Course.objects.create(**{**data, **fields})


def test_course_name_unico():
    course()
    with pytest.raises(IntegrityError):
        course()


@pytest.mark.parametrize("term_count", [8, 10])
def test_course_aceita_8_ou_10_periodos(term_count):
    assert course(term_count=term_count).pk


@pytest.mark.parametrize("term_count", [0, 9, 12])
def test_course_recusa_outra_quantidade_de_periodos(term_count):
    with pytest.raises(IntegrityError):
        course(term_count=term_count)


def test_sdg_numero_unico():
    with pytest.raises(IntegrityError):
        Sdg.objects.create(number=9, title="Duplicada")


@pytest.mark.parametrize("number", [0, 18])
def test_sdg_recusa_numero_fora_de_1_a_17(number):
    with pytest.raises(IntegrityError):
        Sdg.objects.create(number=number, title="Inválida")


def test_seed_carrega_as_ods_da_edicao_2026():
    assert list(Sdg.objects.values_list("number", flat=True)) == [1, 2, 3, 9, 16]


def test_seed_carrega_os_cursos_da_unicatolica():
    assert Course.objects.count() == 15
    assert Course.objects.get(name="Direito").term_count == 10
    assert Course.objects.get(name="Engenharia de Software").term_count == 8


# #384: o admin também não muda ODS e curso usados em edição encerrada.


def _admin_client(client):
    client.force_login(User.objects.create_superuser("admin@teste.com", "x"))
    return client


def test_admin_recusa_mudar_titulo_de_ods_de_edicao_encerrada(client):
    sdg = Sdg.objects.get(number=9)
    EditionSdgFactory(edition=EditionFactory(status=EditionStatus.CLOSED), sdg=sdg)
    data = {"number": 9, "title": "Outro", "description": sdg.description}

    response = _admin_client(client).post(
        f"/django-admin/core/sdg/{sdg.pk}/change/", data, HTTP_HOST="localhost"
    )

    assert response.status_code == 200  # formulário volta com erro, sem salvar
    assert "A ODS está em uso e só pode ser inativada." in response.text
    sdg.refresh_from_db()
    assert sdg.title != "Outro"


def test_admin_inativa_ods_de_edicao_encerrada(client):
    sdg = Sdg.objects.get(number=9)
    EditionSdgFactory(edition=EditionFactory(status=EditionStatus.CLOSED), sdg=sdg)
    data = {"number": 9, "title": sdg.title, "description": sdg.description}

    response = _admin_client(client).post(
        f"/django-admin/core/sdg/{sdg.pk}/change/", data, HTTP_HOST="localhost"
    )

    assert response.status_code == 302
    sdg.refresh_from_db()
    assert sdg.active is False  # checkbox ausente no POST = desmarcado


def test_admin_recusa_renomear_curso_de_edicao_encerrada(client):
    curso = course(name="Curso Antigo")
    ChallengeFactory(course=curso, edition=EditionFactory(status=EditionStatus.CLOSED))
    data = {"name": "Curso Novo", "term_count": 8, "active": "on"}

    response = _admin_client(client).post(
        f"/django-admin/core/course/{curso.pk}/change/", data, HTTP_HOST="localhost"
    )

    assert response.status_code == 200
    assert "O curso possui vínculos e só pode ser inativado." in response.text
    curso.refresh_from_db()
    assert curso.name == "Curso Antigo"


def test_admin_renomeia_curso_sem_edicao_encerrada(client):
    curso = course(name="Curso Antigo")
    ChallengeFactory(
        course=curso, edition=EditionFactory(status=EditionStatus.PUBLISHED)
    )
    data = {"name": "Curso Novo", "term_count": 8, "active": "on"}

    response = _admin_client(client).post(
        f"/django-admin/core/course/{curso.pk}/change/", data, HTTP_HOST="localhost"
    )

    assert response.status_code == 302
    curso.refresh_from_db()
    assert curso.name == "Curso Novo"
