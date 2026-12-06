# ruff: noqa: F811 (as fixtures importadas voltam como parâmetros)
"""Parecer final: obrigatório para finalizar e visível à equipe (RF43, RF32)."""

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    ExternalReviewerFactory,
    TeacherCourseFactory,
    TeacherFactory,
    UserFactory,
)
from apps.core.tests.contract import mismatches, schema
from apps.evaluations.enums import FinalEvaluationStatus
from apps.evaluations.factories import FinalEvaluationFactory
from apps.evaluations.models import FinalEvaluation
from apps.evaluations.tests.test_evaluate_finalist import (  # noqa: F401
    corpo,
    form,
    project,
    respostas,
    reviewer,
    url,
)
from apps.evaluations.use_cases.evaluate_finalist import evaluate_finalist
from apps.results.models import ProjectResult
from apps.teams.factories import TeamMemberFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def feedback_url(project):
    return f"/api/projects/{project.pk}/final-feedback"


def leader_of(project):
    return project.team.members.get(active=True).student.user


def approve(project):
    ProjectResult.objects.filter(project=project).update(approved_at=timezone.now())


@pytest.fixture
def parecer(project, form):
    return FinalEvaluationFactory(
        project=project, form=form, evaluated=True, comment="Ótimo."
    )


@pytest.mark.parametrize("comment", ["", "   \n "])
def test_nao_finaliza_sem_parecer(project, reviewer, form, comment):
    with pytest.raises(ValidationError) as erro:
        evaluate_finalist(
            actor=reviewer.user,
            project=project,
            answers=respostas(form),
            comment=comment,
            finalize=True,
        )

    assert "comment" in erro.value.message_dict
    assert not FinalEvaluation.objects.exists()


@pytest.mark.parametrize("comment", ["", "   ", None])
def test_api_finalizar_sem_parecer_e_400_em_comment(project, reviewer, form, comment):
    body = corpo(form, status="EVALUATED") | {"comment": comment}

    response = client_for(reviewer.user).put(url(project), body, format="json")

    assert response.status_code == 400
    assert "comment" in response.json()["error"]["details"]


def test_rascunho_sem_parecer_salva(project, reviewer, form):
    avaliacao = evaluate_finalist(
        actor=reviewer.user, project=project, answers=respostas(form)
    )

    assert avaliacao.status == FinalEvaluationStatus.PENDING
    assert avaliacao.comment == ""


def test_integrante_recebe_vazio_antes_da_homologacao(project, parecer):
    response = client_for(leader_of(project)).get(feedback_url(project))

    assert response.status_code == 200
    assert response.json() == []


def test_integrante_le_sem_nome_depois_da_homologacao(project, parecer):
    approve(project)

    response = client_for(leader_of(project)).get(feedback_url(project))

    assert response.status_code == 200
    [item] = response.json()
    assert item["comment"] == "Ótimo."
    assert item["reviewer_name"] is None
    assert item["finalized_at"]
    assert mismatches(item, schema("FinalFeedback")) == []


@pytest.mark.parametrize("approved", [False, True])
def test_admin_le_com_nome_a_qualquer_momento(project, parecer, approved):
    if approved:
        approve(project)

    response = client_for(UserFactory(role=UserRole.ADMIN)).get(feedback_url(project))

    [item] = response.json()
    assert item["reviewer_name"] == parecer.reviewer.user.name
    assert mismatches(item, schema("FinalFeedback")) == []


def test_rascunho_e_parecer_vazio_nunca_aparecem(project, form):
    FinalEvaluationFactory(project=project, form=form, comment="Rascunho.")
    FinalEvaluationFactory(project=project, form=form, evaluated=True, comment="")
    approve(project)

    for user in (leader_of(project), UserFactory(role=UserRole.ADMIN)):
        assert client_for(user).get(feedback_url(project)).json() == []


def test_projeto_sem_resultado_nao_mostra_a_equipe(project, parecer):
    ProjectResult.objects.filter(project=project).delete()

    assert client_for(leader_of(project)).get(feedback_url(project)).json() == []


def test_outros_perfis_e_visitante_sao_recusados(project, parecer):
    approve(project)
    teacher = TeacherFactory()
    TeacherCourseFactory(teacher=teacher, course=project.challenge.course)
    ex = TeamMemberFactory(
        team=project.team, edition=project.edition, active=False, left_at=timezone.now()
    )
    outro = TeamMemberFactory().student.user
    recusados = [teacher.user, ExternalReviewerFactory().user, ex.student.user, outro]

    for user in recusados:
        assert client_for(user).get(feedback_url(project)).status_code == 403
    assert APIClient().get(feedback_url(project)).status_code == 401


def test_projeto_inexistente_e_404():
    admin = UserFactory(role=UserRole.ADMIN)

    response = client_for(admin).get("/api/projects/999999/final-feedback")

    assert response.status_code == 404


def test_parecer_finalizado_depois_da_homologacao_aparece_para_a_equipe(
    project, reviewer, form
):
    approve(project)
    assert client_for(leader_of(project)).get(feedback_url(project)).json() == []

    evaluate_finalist(
        actor=reviewer.user,
        project=project,
        answers=respostas(form),
        comment="  Muito bom.  ",
        finalize=True,
    )

    [item] = client_for(leader_of(project)).get(feedback_url(project)).json()
    assert item["comment"].strip() == "Muito bom."
    assert item["reviewer_name"] is None


def test_varios_avaliadores_listam_so_os_finalizados_em_ordem(project, form):
    first = FinalEvaluationFactory(
        project=project, form=form, evaluated=True, comment="Primeiro."
    )
    FinalEvaluationFactory(project=project, form=form, comment="Rascunho.")
    second = FinalEvaluationFactory(
        project=project, form=form, evaluated=True, comment="Segundo."
    )
    approve(project)

    for user, named in (
        (leader_of(project), False),
        (UserFactory(role=UserRole.ADMIN), True),
    ):
        items = client_for(user).get(feedback_url(project)).json()
        assert [i["comment"] for i in items] == ["Primeiro.", "Segundo."]
        assert (items[0]["reviewer_name"] is not None) is named
    assert first.pk != second.pk


@pytest.mark.xfail(
    strict=True,
    reason="DEFEITO: list_final_feedback só exclui comment='', e '   ' chega à equipe",
)
def test_parecer_antigo_so_com_espacos_nao_vira_parecer_vazio_para_a_equipe(
    project, form
):
    # Avaliação finalizada antes da regra, com o campo "preenchido" só de espaços.
    FinalEvaluationFactory(project=project, form=form, evaluated=True, comment="   ")
    approve(project)

    assert client_for(leader_of(project)).get(feedback_url(project)).json() == []
