from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    StudentFactory,
    TeacherCourseFactory,
    TeacherFactory,
    UserFactory,
)
from apps.core.factories import CourseFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    CriterionFactory,
    StageCriterionFactory,
    StageFactory,
)
from apps.evaluations.enums import EvaluationStatus
from apps.evaluations.factories import ProjectEvaluatorFactory
from apps.evaluations.models import Evaluation, ProjectEvaluator, StageScore
from apps.projects.factories import (
    DeadlineExtensionFactory,
    ProjectFactory,
    SubmissionFactory,
    SubmissionVersionFactory,
)
from apps.projects.models import Project
from apps.teams.models import Team

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def error_code(response):
    return response.data["error"]["code"]


@pytest.fixture
def ctx():
    # Entrega encerrada há 6 dias e avaliação aberta até amanhã.
    projeto = ProjectFactory(team__edition__status=EditionStatus.PUBLISHED)
    etapa = StageFactory(
        edition=projeto.edition, starts_at=timezone.now() - timedelta(days=20)
    )
    SubmissionVersionFactory(
        submission=SubmissionFactory(project=projeto, stage=etapa),
        submitted_at=etapa.ends_at - timedelta(days=1),
    )
    professor = TeacherFactory()
    TeacherCourseFactory(teacher=professor, course=projeto.challenge.course)
    ProjectEvaluatorFactory(project=projeto, teacher=professor)
    return SimpleNamespace(
        user=professor.user,
        url=f"/api/projects/{projeto.pk}/stages/{etapa.pk}/evaluation",
        course=projeto.challenge.course,
        c1=StageCriterionFactory(stage=etapa, max_score=Decimal("1.50")),
        c2=StageCriterionFactory(stage=etapa, max_score=Decimal("1.50")),
    )


def corpo(ctx, status="DRAFT", p1="1.25", p2="1.50"):
    return {
        "status": status,
        "comment": "Detalhar custos.",
        "items": [
            {"stage_criterion_id": ctx.c1.pk, "points": p1, "comment": "Bom."},
            {"stage_criterion_id": ctx.c2.pk, "points": p2},
        ],
    }


# GET /api/projects/{project_id}/stages/{stage_id}/evaluation (RF38)


def test_get_devolve_os_criterios_e_nenhuma_avaliacao_ainda(ctx):
    response = client_for(ctx.user).get(ctx.url)

    assert response.status_code == 200
    assert response.data["evaluation"] is None
    assert [c["stage_criterion_id"] for c in response.data["criteria"]] == [
        ctx.c1.pk,
        ctx.c2.pk,
    ]


def test_get_devolve_a_avaliacao_do_professor_com_o_total(ctx):
    client = client_for(ctx.user)
    client.put(ctx.url, corpo(ctx), format="json")

    response = client.get(ctx.url)

    assert response.data["evaluation"]["status"] == "DRAFT"
    assert response.data["evaluation"]["total"] == "2.75"


def test_get_exige_login(ctx):
    assert APIClient().get(ctx.url).status_code == 401


def test_get_so_para_professor(ctx):
    aluno = StudentFactory().user

    assert client_for(aluno).get(ctx.url).status_code == 403


def test_get_em_etapa_sem_nota_e_404(ctx):
    # Etapa de formação não tem avaliação do professor (antes: max_score "None").
    projeto_id = ctx.url.split("/")[3]
    formacao = StageFactory(
        edition=ctx.c1.stage.edition, formation=True, order=ctx.c1.stage.order + 1
    )

    response = client_for(ctx.user).get(
        f"/api/projects/{projeto_id}/stages/{formacao.pk}/evaluation"
    )

    assert response.status_code == 404


def test_get_de_professor_de_outro_curso_e_403(ctx):
    outro = TeacherCourseFactory().teacher.user

    response = client_for(outro).get(ctx.url)

    assert response.status_code == 403
    assert error_code(response) == "teacher_not_in_course"


def test_get_de_projeto_inexistente_e_404(ctx):
    response = client_for(ctx.user).get("/api/projects/999999/stages/1/evaluation")

    assert response.status_code == 404


# PUT /api/projects/{project_id}/stages/{stage_id}/evaluation (RF38)


def test_put_salva_o_rascunho(ctx):
    response = client_for(ctx.user).put(ctx.url, corpo(ctx), format="json")

    assert response.status_code == 200
    assert response.data["status"] == "DRAFT"
    assert response.data["finalized_at"] is None
    assert len(response.data["items"]) == 2


def test_put_finaliza_a_avaliacao(ctx):
    response = client_for(ctx.user).put(
        ctx.url, corpo(ctx, status="FINALIZED"), format="json"
    )

    assert response.status_code == 200
    assert response.data["status"] == "FINALIZED"
    assert response.data["finalized_at"] is not None


def test_put_exige_login(ctx):
    response = APIClient().put(ctx.url, corpo(ctx), format="json")

    assert response.status_code == 401


def test_put_so_para_professor(ctx):
    admin = UserFactory(role=UserRole.ADMIN)

    assert client_for(admin).put(ctx.url, corpo(ctx), format="json").status_code == 403


def test_put_de_professor_de_outro_curso_e_403(ctx):
    outro = TeacherCourseFactory().teacher.user

    response = client_for(outro).put(ctx.url, corpo(ctx), format="json")

    assert response.status_code == 403
    assert not Evaluation.objects.exists()


@pytest.mark.parametrize("status", ["DRAFT", "FINALIZED"])
def test_put_com_pontos_acima_do_maximo_e_400(ctx, status):
    client = client_for(ctx.user)
    client.put(ctx.url, corpo(ctx), format="json")
    body = corpo(ctx, status=status, p1="1.00", p2="1.51")
    body["comment"] = "Não pode ser gravado."

    response = client.put(ctx.url, body, format="json")

    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "points_out_of_range",
        "message": "Máximo do critério: 1.50.",
        "details": {"points": ["Máximo do critério: 1.50."]},
    }
    # O rascunho anterior fica como estava, e nada é finalizado.
    evaluation = Evaluation.objects.get()
    assert evaluation.status == EvaluationStatus.DRAFT
    assert evaluation.comment == "Detalhar custos."
    assert list(
        evaluation.items.order_by("stage_criterion_id").values_list("points", flat=True)
    ) == [Decimal("1.25"), Decimal("1.50")]
    assert not StageScore.objects.exists()


def test_put_com_pontos_negativos_continua_validation_error(ctx):
    response = client_for(ctx.user).put(ctx.url, corpo(ctx, p1="-0.10"), format="json")

    assert response.status_code == 400
    assert error_code(response) == "validation_error"
    assert not Evaluation.objects.exists()


def test_put_sem_status_e_400(ctx):
    body = corpo(ctx)
    del body["status"]

    assert client_for(ctx.user).put(ctx.url, body, format="json").status_code == 400


def test_put_de_avaliacao_finalizada_e_400(ctx):
    client = client_for(ctx.user)
    client.put(ctx.url, corpo(ctx, status="FINALIZED"), format="json")

    response = client.put(ctx.url, corpo(ctx, p1="0.00"), format="json")

    assert response.status_code == 400
    assert Evaluation.objects.get().status == EvaluationStatus.FINALIZED


def test_put_de_projeto_inexistente_e_404(ctx):
    response = client_for(ctx.user).put(
        "/api/projects/999999/stages/1/evaluation", corpo(ctx), format="json"
    )

    assert response.status_code == 404


# GET /api/teacher/projects (RF37)

PAINEL = "/api/teacher/projects"


def test_painel_lista_o_projeto_do_curso_do_professor(ctx):
    response = client_for(ctx.user).get(PAINEL)

    assert response.status_code == 200
    assert response.data["count"] == 1
    linha = response.data["results"][0]
    assert linha["deliverable_status"] == "SUBMITTED"
    assert linha["my_evaluation_status"] == "NOT_STARTED"
    assert linha["evaluation_count"] == 0
    assert linha["min_evaluations"] == 1


def test_painel_acompanha_a_avaliacao_do_professor(ctx):
    client = client_for(ctx.user)
    client.put(ctx.url, corpo(ctx), format="json")
    assert client.get(PAINEL).data["results"][0]["my_evaluation_status"] == "DRAFT"

    client.put(ctx.url, corpo(ctx, status="FINALIZED"), format="json")
    linha = client.get(PAINEL).data["results"][0]
    assert linha["my_evaluation_status"] == "FINALIZED"
    assert linha["evaluation_count"] == 1


def test_painel_nao_mostra_projeto_de_outro_curso(ctx):
    outro = TeacherCourseFactory().teacher.user
    # Nem com atribuição: vale o vínculo com o curso do desafio.
    ProjectEvaluatorFactory(project=Project.objects.get(), teacher=outro.teacher)

    assert client_for(outro).get(PAINEL).data["count"] == 0


def test_painel_filtra_por_curso(ctx):
    client = client_for(ctx.user)
    curso = TeacherCourseFactory(teacher=ctx.user.teacher).course

    assert client.get(PAINEL, {"course_id": curso.pk}).data["count"] == 0


def test_painel_pending_only_some_depois_de_finalizar(ctx):
    client = client_for(ctx.user)
    assert client.get(PAINEL, {"pending_only": "true"}).data["count"] == 1

    client.put(ctx.url, corpo(ctx, status="FINALIZED"), format="json")

    assert client.get(PAINEL, {"pending_only": "true"}).data["count"] == 0


def test_painel_marca_entrega_nao_enviada_e_nao_entregue():
    projeto = ProjectFactory(team__edition__status=EditionStatus.PUBLISHED)
    professor = TeacherFactory()
    TeacherCourseFactory(teacher=professor, course=projeto.challenge.course)
    ProjectEvaluatorFactory(project=projeto, teacher=professor)
    aberta = StageFactory(edition=projeto.edition)
    vencida = StageFactory(
        edition=projeto.edition, starts_at=timezone.now() - timedelta(days=20)
    )

    linhas = client_for(professor.user).get(PAINEL).data["results"]

    status = {linha["stage"]["id"]: linha["deliverable_status"] for linha in linhas}
    assert status == {aberta.pk: "NOT_SUBMITTED", vencida.pk: "NOT_DELIVERED"}


def test_painel_exige_login():
    assert APIClient().get(PAINEL).status_code == 401


def test_painel_so_para_professor():
    assert client_for(StudentFactory().user).get(PAINEL).status_code == 403


def test_put_aceita_comentario_nulo(ctx):
    body = corpo(ctx)
    body["comment"] = None
    for item in body["items"]:
        item["comment"] = None

    response = client_for(ctx.user).put(ctx.url, body, format="json")

    assert response.status_code == 200


def test_painel_usa_o_prazo_da_etapa_quando_maior_que_a_prorrogacao(ctx):
    etapa = ctx.c1.stage
    etapa.ends_at = timezone.now() + timedelta(days=5)
    etapa.evaluation_ends_at = timezone.now() + timedelta(days=9)
    etapa.save()
    projeto = ProjectFactory(team__edition=etapa.edition, challenge__course=ctx.course)
    ProjectEvaluatorFactory(project=projeto, teacher=ctx.user.teacher)
    DeadlineExtensionFactory(
        project=projeto, stage=etapa, ends_at=timezone.now() - timedelta(hours=1)
    )

    linhas = client_for(ctx.user).get(PAINEL).data["results"]

    linha = next(x for x in linhas if x["project"]["id"] == projeto.pk)
    assert linha["deliverable_status"] == "NOT_SUBMITTED"


@pytest.mark.parametrize("situacao", ["DISQUALIFIED", "DISBANDED"])
def test_painel_mostra_a_situacao_e_tira_equipe_inativa_das_pendencias(ctx, situacao):
    client = client_for(ctx.user)
    [linha] = client.get(PAINEL, {"pending_only": "true"}).json()["results"]
    assert linha["team_status"] == "ACTIVE"

    dados = {"status": situacao}
    if situacao == "DISQUALIFIED":
        dados |= {
            "disqualification_reason": "Plágio.",
            "disqualified_at": timezone.now(),
            "disqualified_by": UserFactory(role=UserRole.ADMIN),
        }
    Team.objects.filter(pk=linha["team"]["id"]).update(**dados)

    assert client.get(PAINEL, {"pending_only": "true"}).json()["results"] == []
    [inativa] = client.get(PAINEL).json()["results"]
    assert inativa["team_status"] == situacao


def test_get_devolve_os_criterios_na_ordem_de_cadastro(ctx):
    # Sem order_by o Postgres devolve pela ordem física (que muda ao editar uma
    # linha) ou pelo índice (etapa, critério); as duas diferem da de cadastro.
    etapa = ctx.c1.stage
    primeiro, segundo = (
        CriterionFactory(edition=etapa.edition),
        CriterionFactory(edition=etapa.edition),
    )
    c3 = StageCriterionFactory(stage=etapa, criterion=segundo)
    c4 = StageCriterionFactory(stage=etapa, criterion=primeiro)
    ctx.c1.max_score = Decimal("2.00")
    ctx.c1.save()

    response = client_for(ctx.user).get(ctx.url)

    assert [c["stage_criterion_id"] for c in response.data["criteria"]] == [
        ctx.c1.pk,
        ctx.c2.pk,
        c3.pk,
        c4.pk,
    ]


# Só o professor sorteado avalia (RF37, RF38)


def projetos_da_lista(user):
    response = client_for(user).get("/api/teacher/projects")
    assert response.status_code == 200
    return [row["project"]["id"] for row in response.data["results"]]


@pytest.mark.parametrize("method", ["get", "put"])
def test_professor_do_curso_nao_sorteado_e_403(ctx, method):
    outro = TeacherCourseFactory(course=ctx.course).teacher.user

    response = getattr(client_for(outro), method)(ctx.url, corpo(ctx), format="json")

    assert response.status_code == 403
    assert error_code(response) == "teacher_not_assigned"
    assert not Evaluation.objects.exists()


def test_lista_so_os_projetos_atribuidos(ctx):
    outro = TeacherCourseFactory(course=ctx.course).teacher.user
    projeto_id = int(ctx.url.split("/")[3])

    assert projetos_da_lista(outro) == []
    assert projetos_da_lista(ctx.user) == [projeto_id]


def test_vinculo_removido_perde_o_acesso(ctx):
    client = client_for(ctx.user)
    assert client.put(ctx.url, corpo(ctx), format="json").status_code == 200
    ProjectEvaluator.objects.update(removed_at=timezone.now())

    response = client.put(ctx.url, corpo(ctx, p1="0.50"), format="json")

    assert error_code(response) == "teacher_not_assigned"
    assert client.get(ctx.url).status_code == 403
    assert projetos_da_lista(ctx.user) == []


def test_sorteado_sem_vinculo_ativo_no_curso_continua_recusado(ctx):
    ctx.user.teacher.course_links.update(active=False)

    response = client_for(ctx.user).get(ctx.url)

    assert error_code(response) == "teacher_not_in_course"
    assert projetos_da_lista(ctx.user) == []


def test_atribuicao_de_outro_curso_nao_vale(ctx):
    # Desafio trocado: o professor dos dois cursos não herda o vínculo antigo.
    ProjectEvaluator.objects.update(course=CourseFactory())

    response = client_for(ctx.user).get(ctx.url)

    assert error_code(response) == "teacher_not_assigned"
    assert projetos_da_lista(ctx.user) == []
