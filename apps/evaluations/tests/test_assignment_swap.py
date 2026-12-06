# ruff: noqa: F401, F811 (as fixtures importadas voltam como parâmetros)
"""Troca, vaga aberta e permissões das rotas do sorteio (RF37, RF38)."""

import random

import pytest
from rest_framework.test import APIClient

from apps.accounts.factories import (
    ExternalReviewerFactory,
    StudentFactory,
    TeacherCourseFactory,
)
from apps.evaluations.enums import EvaluationStatus
from apps.evaluations.models import Evaluation, ProjectEvaluator
from apps.evaluations.tests.test_api import (
    client_for,
    corpo,
    ctx,
    error_code,
    projetos_da_lista,
)
from apps.evaluations.tests.test_assignment_api import (
    admin_client,
    assigned,
    code,
    draw_url,
    edition,
    link,
    list_url,
    project,
    replace,
    routes,
)
from apps.evaluations.use_cases.draw_evaluators import draw_evaluators
from apps.teams.enums import TeamStatus

pytestmark = pytest.mark.django_db


def test_professor_trocado_nao_salva_mais_o_rascunho_e_o_substituto_assume(ctx):
    old = ctx.user
    client = client_for(old)
    assert client.put(ctx.url, corpo(ctx), format="json").status_code == 200
    draft = Evaluation.objects.get()
    project_id = int(ctx.url.split("/")[3])
    new = TeacherCourseFactory(course=ctx.course).teacher

    response = admin_client().post(
        f"/api/admin/projects/{project_id}/evaluators/{old.pk}/replace",
        {"teacher_id": new.pk},
        format="json",
    )

    assert response.status_code == 200
    for call in (
        lambda: client.put(ctx.url, corpo(ctx, p1="0.50"), format="json"),
        lambda: client.put(ctx.url, corpo(ctx, status="FINALIZED"), format="json"),
        lambda: client.get(ctx.url),
    ):
        refused = call()
        assert refused.status_code == 403
        assert error_code(refused) == "teacher_not_assigned"
    draft.refresh_from_db()
    assert draft.status == EvaluationStatus.DRAFT  # nada foi perdido nem finalizado
    assert projetos_da_lista(old) == []
    assert projetos_da_lista(new.user) == [project_id]
    assert (
        client_for(new.user).put(ctx.url, corpo(ctx), format="json").status_code == 200
    )


def test_trocar_pelo_mesmo_professor_e_400(project):
    old = assigned(project)

    response = replace(project, old.teacher_id, old.teacher_id)

    assert response.status_code == 400
    assert "teacher_id" in response.data["error"]["details"]
    old.refresh_from_db()
    assert old.removed_at is None


def test_trocar_de_volta_ao_professor_anterior_funciona(project):
    old = assigned(project)
    new = link(project).teacher

    assert replace(project, old.teacher_id, new.pk).status_code == 200
    assert replace(project, new.pk, old.teacher_id).status_code == 200

    rows = ProjectEvaluator.objects.filter(project=project)
    assert rows.count() == 3
    assert rows.filter(removed_at__isnull=True).get().teacher_id == old.teacher_id


def test_troca_em_projeto_de_equipe_desfeita_ou_sem_desafio_e_400(project):
    old = assigned(project)
    new = link(project).teacher
    team = project.team
    team.status = TeamStatus.DISBANDED
    team.save(update_fields=["status"])

    response = replace(project, old.teacher_id, new.pk)

    assert response.status_code == 400
    old.refresh_from_db()
    assert old.removed_at is None


def test_sortear_projeto_sem_desafio_e_400(project):
    project.challenge = None
    project.save(update_fields=["challenge"])

    response = admin_client().post(draw_url(project))

    assert response.status_code == 400
    assert not ProjectEvaluator.objects.exists()


def test_edicao_sem_projetos_devolve_listas_vazias(edition):
    response = admin_client().get(list_url(edition))

    assert response.status_code == 200
    assert response.data["projects"] == []
    assert response.data["teachers"] == []
    assert response.data["needed"] == 2


def test_professor_que_chega_depois_so_entra_pelo_admin(edition, project):
    first = link(project).teacher
    assert draw_evaluators(edition=edition, rng=random.Random(1)) == 1

    late = link(project).teacher
    # O automático nunca repõe vaga: o projeto já tem linha do curso.
    assert draw_evaluators(edition=edition) == 0
    assert admin_client().get(list_url(edition)).data["projects"][0]["missing"] == 1

    response = admin_client().post(draw_url(project))

    assert response.data["missing"] == 0
    active = project.evaluators.filter(removed_at__isnull=True)
    assert {e.teacher_id for e in active} == {first.pk, late.pk}


@pytest.mark.parametrize("who", ["aluno", "avaliador externo"])
def test_outros_perfis_nao_acessam_as_rotas_do_admin(edition, project, who):
    user = {
        "aluno": lambda: StudentFactory().user,
        "avaliador externo": lambda: ExternalReviewerFactory().user,
    }[who]()

    for method, url, data in routes(edition, project):
        response = getattr(client_for(user), method)(url, data, format="json")
        assert response.status_code == 403, url
        assert code(response) == "permission_denied"
        assert getattr(APIClient(), method)(url, data).status_code == 401
    assert not ProjectEvaluator.objects.exists()
