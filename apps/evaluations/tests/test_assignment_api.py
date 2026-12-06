from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    ExternalReviewerFactory,
    StudentFactory,
    TeacherCourseFactory,
    UserFactory,
)
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    ChallengeFactory,
    EditionFactory,
    StageCriterionFactory,
    StageFactory,
)
from apps.evaluations.enums import ScoreStatus
from apps.evaluations.factories import (
    EvaluationFactory,
    EvaluationItemFactory,
    ProjectEvaluatorFactory,
)
from apps.evaluations.models import ProjectEvaluator, StageScore
from apps.evaluations.use_cases.recalculate_stage_score import recalculate_stage_score
from apps.projects.factories import ProjectFactory
from apps.teams.enums import TeamStatus

pytestmark = pytest.mark.django_db


def admin_client():
    client = APIClient()
    client.force_login(UserFactory(role=UserRole.ADMIN))
    return client


@pytest.fixture
def edition():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    now = timezone.now()
    StageFactory(
        edition=edition,
        formation=True,
        order=1,
        starts_at=now - timedelta(days=30),
        ends_at=now - timedelta(days=10),
    )
    StageFactory(edition=edition, order=2, min_evaluations=2)
    return edition


@pytest.fixture
def project(edition):
    challenge = ChallengeFactory(edition=edition)
    return ProjectFactory(team__edition=edition, challenge=challenge)


def link(project, **kwargs):
    """Professor do curso do desafio; devolve o vínculo professor-curso."""
    return TeacherCourseFactory(course=project.challenge.course, **kwargs)


def assigned(project, **kwargs):
    teacher = link(project, **kwargs).teacher
    return ProjectEvaluatorFactory(project=project, teacher=teacher)


def active(project):
    return set(
        ProjectEvaluator.objects.filter(
            project=project, removed_at__isnull=True
        ).values_list("teacher_id", flat=True)
    )


def list_url(edition):
    return f"/api/admin/editions/{edition.pk}/evaluator-assignments"


def replace_url(project, user_id):
    return f"/api/admin/projects/{project.pk}/evaluators/{user_id}/replace"


def draw_url(project):
    return f"/api/admin/projects/{project.pk}/evaluators/draw"


def replace(project, old, new_id):
    return admin_client().post(
        replace_url(project, old), {"teacher_id": new_id}, format="json"
    )


def code(response):
    return response.data["error"]["code"]


def test_lista_projetos_avaliadores_e_carga(edition, project):
    ok = assigned(project)
    off = assigned(project, active=False)
    free = link(project).teacher

    response = admin_client().get(list_url(edition))

    assert response.status_code == 200
    assert mismatches(response.data, schema("EvaluatorAssignments")) == []
    assert response.data["needed"] == 2
    (row,) = response.data["projects"]
    assert row["project_id"] == project.pk
    assert row["missing"] == 1
    assert {e["user_id"]: e["available"] for e in row["evaluators"]} == {
        ok.teacher_id: True,
        off.teacher_id: False,
    }
    assert {t["user_id"]: t["project_count"] for t in response.data["teachers"]} == {
        ok.teacher_id: 1,
        off.teacher_id: 1,
        free.pk: 0,
    }


def test_lista_so_o_que_ja_pode_ser_sorteado(edition, project):
    ProjectFactory(team__edition=edition, challenge=None)
    ProjectFactory(
        team__edition=edition,
        challenge=project.challenge,
        team__formation_extended_until=timezone.now() + timedelta(hours=1),
    )
    ProjectFactory(
        team__edition=edition,
        challenge=project.challenge,
        team__status=TeamStatus.DISBANDED,
        team__situation=None,
    )

    response = admin_client().get(list_url(edition))

    assert [p["project_id"] for p in response.data["projects"]] == [project.pk]


def test_lista_sem_consultas_por_projeto(edition, project):
    client = admin_client()

    def queries():
        with CaptureQueriesContext(connection) as captured:
            assert client.get(list_url(edition)).status_code == 200
        return len(captured)

    assigned(project)
    with_one = queries()
    for _ in range(5):
        assigned(ProjectFactory(team__edition=edition, challenge=project.challenge))

    assert queries() == with_one


def test_troca_preserva_o_historico_e_a_nota(edition, project):
    stage = edition.stages.get(order=2)
    old, other = assigned(project), assigned(project)
    criterion = StageCriterionFactory(stage=stage, max_score=Decimal("1.00"))
    for row in (old, other):
        evaluation = EvaluationFactory(
            project=project, stage=stage, teacher=row.teacher, finalized=True
        )
        EvaluationItemFactory(evaluation=evaluation, stage_criterion=criterion)
    new = link(project).teacher

    response = replace(project, old.teacher_id, new.pk)

    assert response.status_code == 200
    assert mismatches(response.data, schema("ProjectEvaluators")) == []
    assert active(project) == {other.teacher_id, new.pk}
    old.refresh_from_db()
    assert old.removed_at is not None
    score = recalculate_stage_score(project=project, stage=stage)
    assert score.evaluation_count == 2
    assert score.status == ScoreStatus.DEFINITIVE
    assert StageScore.objects.get(pk=score.pk).value == Decimal("1.50")


@pytest.mark.parametrize("case", ["outro curso", "inativo", "ja atribuido"])
def test_troca_recusa_substituto_invalido(project, case):
    old, other = assigned(project), assigned(project)
    new = {
        "outro curso": lambda: TeacherCourseFactory().teacher_id,
        "inativo": lambda: link(project, active=False).teacher_id,
        "ja atribuido": lambda: other.teacher_id,
    }[case]()

    response = replace(project, old.teacher_id, new)

    assert response.status_code == 400
    assert "teacher_id" in response.data["error"]["details"]
    assert active(project) == {old.teacher_id, other.teacher_id}


def test_troca_de_quem_nao_esta_atribuido_e_404(project):
    new = link(project).teacher

    response = replace(project, link(project).teacher_id, new.pk)

    assert response.status_code == 404
    assert code(response) == "not_found"


def test_sortear_preenche_so_as_vagas(project):
    ok = assigned(project)
    off = assigned(project, teacher__user__is_active=False)
    new = link(project).teacher

    response = admin_client().post(draw_url(project))

    assert response.status_code == 200
    assert mismatches(response.data, schema("ProjectEvaluators")) == []
    assert response.data["missing"] == 0
    assert active(project) == {ok.teacher_id, new.pk}
    off.refresh_from_db()
    assert off.removed_at is not None


def test_sortear_sem_professor_disponivel_avisa_a_falta(project):
    response = admin_client().post(draw_url(project))

    assert response.status_code == 200
    assert response.data["missing"] == 2
    assert response.data["evaluators"] == []


def test_sortear_com_formacao_aberta_e_recusado(project):
    link(project)
    team = project.team
    team.formation_extended_until = timezone.now() + timedelta(hours=1)
    team.save(update_fields=["formation_extended_until"])

    response = admin_client().post(draw_url(project))

    assert response.status_code == 400
    assert active(project) == set()


def routes(edition, project):
    return [
        ("get", list_url(edition), None),
        ("post", replace_url(project, 1), {"teacher_id": 1}),
        ("post", draw_url(project), None),
    ]


def test_so_o_admin_acessa(edition, project):
    teacher = link(project).teacher.user
    client = APIClient()
    client.force_login(teacher)

    for method, url, data in routes(edition, project):
        assert getattr(APIClient(), method)(url, data).status_code == 401
        assert getattr(client, method)(url, data).status_code == 403


def close(edition):
    edition.__class__.objects.filter(pk=edition.pk).update(
        status=EditionStatus.CLOSED, closed_at=timezone.now()
    )


def test_edicao_encerrada_ainda_lista(edition, project):
    ok = assigned(project)
    close(edition)

    response = admin_client().get(list_url(edition))

    assert response.status_code == 200
    assert mismatches(response.data, schema("EvaluatorAssignments")) == []
    (row,) = response.data["projects"]
    assert [e["user_id"] for e in row["evaluators"]] == [ok.teacher_id]


def test_edicao_em_configuracao_lista_vazio(edition, project):
    assigned(project)
    edition.__class__.objects.filter(pk=edition.pk).update(status=EditionStatus.SETUP)

    response = admin_client().get(list_url(edition))

    assert response.status_code == 200
    assert response.data["projects"] == []


def test_edicao_encerrada_lista_avaliadores_vagas_e_carga(edition, project):
    ok = assigned(project)
    off = assigned(project, active=False)
    free = link(project).teacher
    empty = ProjectFactory(team__edition=edition, challenge=project.challenge)
    close(edition)

    response = admin_client().get(list_url(edition))

    assert response.status_code == 200
    assert response.data["needed"] == 2
    rows = {p["project_id"]: p for p in response.data["projects"]}
    assert set(rows) == {project.pk, empty.pk}
    assert rows[project.pk]["missing"] == 1
    assert {e["user_id"]: e["available"] for e in rows[project.pk]["evaluators"]} == {
        ok.teacher_id: True,
        off.teacher_id: False,
    }
    assert rows[empty.pk]["missing"] == 2
    assert rows[empty.pk]["evaluators"] == []
    assert {t["user_id"]: t["project_count"] for t in response.data["teachers"]} == {
        ok.teacher_id: 1,
        off.teacher_id: 1,
        free.pk: 0,
    }
    # Ler não sorteia: o projeto sem avaliador continua sem.
    assert active(empty) == set()


@pytest.mark.parametrize("who", ["professor", "aluno", "avaliador externo"])
def test_edicao_encerrada_lista_so_para_o_admin(edition, project, who):
    assigned(project)
    close(edition)
    user = {
        "professor": lambda: link(project).teacher.user,
        "aluno": lambda: StudentFactory().user,
        "avaliador externo": lambda: ExternalReviewerFactory().user,
    }[who]()
    client = APIClient()
    client.force_login(user)

    assert APIClient().get(list_url(edition)).status_code == 401
    assert client.get(list_url(edition)).status_code == 403


def test_edicao_encerrada_recusa_escrita_com_409(edition, project):
    old = assigned(project)
    new = link(project).teacher
    close(edition)
    client = admin_client()

    writes = [
        (replace_url(project, old.teacher_id), {"teacher_id": new.pk}),
        (draw_url(project), None),
    ]
    for url, data in writes:
        response = client.post(url, data, format="json")
        assert response.status_code == 409, url
        assert code(response) == "edition_closed"
    assert active(project) == {old.teacher_id}


def test_inexistentes_sao_404():
    client = admin_client()

    assert (
        client.get("/api/admin/editions/999999/evaluator-assignments").status_code
        == 404
    )
    assert client.post("/api/admin/projects/999999/evaluators/draw").status_code == 404
