"""Curso sem professores suficientes depois da publicação (#317, P4)."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.enums import UserRole
from apps.accounts.factories import TeacherCourseFactory, UserFactory
from apps.core.factories import CourseFactory, SdgFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    ChallengeFactory,
    EditionFactory,
    EditionSdgFactory,
    StageFactory,
)
from apps.editions.use_cases.create_challenge import create_challenge
from apps.editions.use_cases.update_challenge import update_challenge

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_user():
    return UserFactory(role=UserRole.ADMIN)


def edicao(status=EditionStatus.PUBLISHED):
    edition = EditionFactory(status=status)
    StageFactory(edition=edition)  # pontuada, min_evaluations=1
    return edition


def criar(admin_user, edition, course):
    sdg = SdgFactory()
    EditionSdgFactory(edition=edition, sdg=sdg)
    return create_challenge(
        actor=admin_user,
        edition=edition,
        course_id=course.pk,
        sdg_id=sdg.pk,
        description="Desafio",
    )


def test_edicao_publicada_recusa_desafio_de_curso_sem_professor(admin_user):
    with pytest.raises(ValidationError) as erro:
        criar(admin_user, edicao(), CourseFactory())

    assert "course_id" in erro.value.message_dict


def test_professor_inativo_nao_conta(admin_user):
    course = CourseFactory()
    link = TeacherCourseFactory(course=course)
    link.teacher.user.is_active = False
    link.teacher.user.save(update_fields=["is_active"])

    with pytest.raises(ValidationError):
        criar(admin_user, edicao(), course)


def test_curso_com_professor_abre_desafio(admin_user):
    course = TeacherCourseFactory().course

    assert criar(admin_user, edicao(), course).active


def test_em_configuracao_quem_confere_e_a_publicacao(admin_user):
    assert criar(admin_user, edicao(EditionStatus.SETUP), CourseFactory()).pk


def test_trocar_para_curso_sem_professor_e_recusado(admin_user):
    challenge = ChallengeFactory(edition=edicao(), course=TeacherCourseFactory().course)

    with pytest.raises(ValidationError):
        update_challenge(
            actor=admin_user, challenge=challenge, course_id=CourseFactory().pk
        )


def test_reativar_desafio_de_curso_sem_professor_e_recusado(admin_user):
    challenge = ChallengeFactory(edition=edicao(), active=False)

    with pytest.raises(ValidationError):
        update_challenge(actor=admin_user, challenge=challenge, active=True)


def test_editar_descricao_nao_trava_desafio_ja_aberto(admin_user):
    # O professor saiu depois: editar o texto não pode ser bloqueado.
    challenge = ChallengeFactory(edition=edicao())

    update_challenge(actor=admin_user, challenge=challenge, description="Novo")

    challenge.refresh_from_db()
    assert challenge.description == "Novo"


def test_filtro_do_admin_lista_desafio_sem_professor(client, admin_user):
    edition = edicao()
    sem = ChallengeFactory(edition=edition, description="Sem professor")
    ChallengeFactory(
        edition=edition,
        course=TeacherCourseFactory().course,
        description="Com professor",
    )
    ChallengeFactory(edition=edicao(EditionStatus.SETUP), description="Em configuracao")
    client.force_login(admin_user)

    response = client.get(
        reverse("admin:editions_challenge_changelist"), {"teachers": "short"}
    )

    assert response.status_code == 200
    assert list(response.context["cl"].queryset) == [sem]
