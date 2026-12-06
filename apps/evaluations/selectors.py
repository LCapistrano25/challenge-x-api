from collections import Counter, defaultdict
from decimal import Decimal

from django.db.models import F, Prefetch, Q
from django.utils import timezone

from apps.accounts.models import ExternalReviewer, Teacher, TeacherCourse
from apps.editions.enums import EditionStatus, StageKind
from apps.editions.models import EditionReviewer, Stage
from apps.editions.rules import teachers_needed
from apps.evaluations.enums import EvaluationStatus, FinalEvaluationStatus, ScoreStatus
from apps.evaluations.exceptions import FinalFormNotPublished
from apps.evaluations.models import (
    Evaluation,
    EvaluationItem,
    FinalEvaluation,
    FinalForm,
    ProjectEvaluator,
    ScoreRectification,
    StageScore,
)
from apps.evaluations.rules import get_formation_stage, is_formation_closed
from apps.projects.enums import DeliveryStatus
from apps.projects.models import DeadlineExtension, Project, SubmissionVersion
from apps.projects.selectors import get_delivery_status
from apps.teams.enums import TeamStatus


def list_teacher_rows(
    *,
    teacher: Teacher,
    course_id: int | None = None,
    stage_id: int | None = None,
    pending_only: bool = False,
) -> list[dict]:
    """Painel do professor: uma linha por projeto e etapa avaliável (RF37).

    Vale para os projetos atribuídos ao professor (sorteio), de edição publicada
    e com desafio de curso em que o vínculo dele está ativo. O status da entrega
    é derivado (P-27): versão no prazo da equipe = enviada; sem versão, prazo
    aberto = não enviada e prazo encerrado = não entregue. Equipe inativa aparece
    na lista, mas nunca como pendência: o professor não pode avaliá-la.

    shortcut: monta as linhas em memória, em poucas consultas; trocar por
    paginação no banco se a edição passar de alguns milhares de projetos. A regra
    é a de projects.selectors.get_delivery_status, aqui em lote para evitar uma
    consulta por linha.
    """
    course_ids = set(
        teacher.course_links.filter(active=True).values_list("course_id", flat=True)
    )
    if course_id is not None:
        course_ids &= {course_id}
    projects = list(
        Project.objects.filter(
            challenge__course_id__in=course_ids,
            edition__status=EditionStatus.PUBLISHED,
            # Num só filter: as três condições valem para o mesmo vínculo.
            evaluators__teacher=teacher,
            evaluators__removed_at__isnull=True,
            evaluators__course_id=F("challenge__course_id"),
        )
        .select_related("team", "challenge__course")
        .order_by("pk")
    )
    stages = Stage.objects.filter(
        edition_id__in={p.edition_id for p in projects},
        kind=StageKind.SUBMISSION,
        scored=True,
    ).order_by("order")
    if stage_id is not None:
        stages = stages.filter(pk=stage_id)
    stages = list(stages)

    sent_at = defaultdict(list)
    for project_id, sid, at in SubmissionVersion.objects.filter(
        submission__project__in=projects, submission__stage__in=stages
    ).values_list("submission__project_id", "submission__stage_id", "submitted_at"):
        sent_at[project_id, sid].append(at)
    extensions = {
        (project_id, sid): ends_at
        for project_id, sid, ends_at in DeadlineExtension.objects.filter(
            project__in=projects, stage__in=stages
        ).values_list("project_id", "stage_id", "ends_at")
    }
    finalized = Counter()
    mine = {}
    for project_id, sid, teacher_id, status in Evaluation.objects.filter(
        project__in=projects, stage__in=stages
    ).values_list("project_id", "stage_id", "teacher_id", "status"):
        if status == EvaluationStatus.FINALIZED:
            finalized[project_id, sid] += 1
        if teacher_id == teacher.pk:
            mine[project_id, sid] = status

    now = timezone.now()
    rows = []
    for project in projects:
        for stage in stages:
            if stage.edition_id != project.edition_id:
                continue
            key = (project.pk, stage.pk)
            deadline = max(stage.ends_at, extensions.get(key, stage.ends_at))
            if any(at <= deadline for at in sent_at[key]):
                deliverable = DeliveryStatus.SUBMITTED
            elif now <= deadline:
                deliverable = DeliveryStatus.NOT_SUBMITTED
            else:
                deliverable = DeliveryStatus.NOT_DELIVERED
            my_status = mine.get(key, "NOT_STARTED")
            if pending_only and (
                project.team.status != TeamStatus.ACTIVE
                or deliverable != DeliveryStatus.SUBMITTED
                or my_status == EvaluationStatus.FINALIZED
            ):
                continue
            rows.append(
                {
                    "project": project,
                    "team": project.team,
                    "challenge_course": project.challenge.course,
                    "stage": stage,
                    "deliverable_status": deliverable,
                    "evaluation_count": finalized[key],
                    "min_evaluations": stage.min_evaluations,
                    "my_evaluation_status": my_status,
                }
            )
    return rows


def list_finalized_evaluations(project: Project):
    """Avaliações finalizadas do projeto, para o admin retificar a nota (RF14)."""
    items = EvaluationItem.objects.select_related("stage_criterion__criterion")
    return (
        Evaluation.objects.filter(project=project, status=EvaluationStatus.FINALIZED)
        .select_related("stage", "teacher__user")
        .prefetch_related(Prefetch("items", items.order_by("stage_criterion_id")))
        .order_by("stage__order", "finalized_at", "pk")
    )


def list_rectifications(evaluation_id: int):
    """Histórico de retificações da avaliação, da mais antiga para a mais nova."""
    return (
        ScoreRectification.objects.filter(item__evaluation_id=evaluation_id)
        .select_related("item__evaluation__project", "item__evaluation__stage")
        .order_by("rectified_at", "pk")
    )


def get_project_scores(project: Project) -> list[dict]:
    """Nota, média por critério e feedbacks de cada etapa pontuada do projeto (RF32).

    Enquanto a nota está pendente (menos avaliações que o mínimo), valor, médias
    e feedbacks ficam ocultos: eles revelariam a nota de um único professor.
    """
    stages = Stage.objects.filter(
        edition_id=project.edition_id, kind=StageKind.SUBMISSION, scored=True
    ).order_by("order")
    scores = {s.stage_id: s for s in StageScore.objects.filter(project=project)}
    finalized = defaultdict(list)
    evaluations = Evaluation.objects.filter(
        project=project, status=EvaluationStatus.FINALIZED
    ).prefetch_related("items__stage_criterion__criterion")
    for evaluation in evaluations:
        finalized[evaluation.stage_id].append(evaluation)

    result = []
    for stage in stages:
        score = scores.get(stage.pk)
        status = score.status if score else ScoreStatus.PENDING
        visible = status != ScoreStatus.PENDING
        evaluations = finalized[stage.pk]
        criteria = []
        for link in stage.criterion_links.select_related("criterion").order_by("pk"):
            points = [
                item.points
                for evaluation in evaluations
                for item in evaluation.items.all()
                if item.stage_criterion_id == link.pk
            ]
            average = None
            if visible and points:
                average = (sum(points) / len(points)).quantize(Decimal("0.01"))
            criteria.append(
                {
                    "criterion": link.criterion,
                    "max_score": link.max_score,
                    "average": average,
                }
            )
        feedback = [
            {
                "comment": evaluation.comment,
                "items": [
                    {
                        "criterion_name": item.stage_criterion.criterion.name,
                        "points": item.points,
                        "comment": item.comment,
                    }
                    for item in evaluation.items.all()
                ],
            }
            for evaluation in evaluations
            if visible
        ]
        result.append(
            {
                "stage": stage,
                "status": status,
                "value": score.value if score and visible else None,
                "evaluation_count": score.evaluation_count if score else 0,
                "deliverable_status": get_delivery_status(project, stage),
                "criteria": criteria,
                "feedback": feedback,
            }
        )
    return result


def with_final_feedback(evaluations):
    """Avaliações finalizadas com parecer; vazio ou só espaços não conta (RF43)."""
    return evaluations.filter(status=FinalEvaluationStatus.EVALUATED).exclude(
        comment__regex=r"^\s*$"
    )


def list_final_feedback(project: Project, *, with_names: bool) -> list[dict]:
    """Pareceres finalizados do projeto; o rascunho nunca sai (RF43, RF32).

    Sem nomes é a leitura da equipe, que só vê depois do resultado homologado.
    """
    result = getattr(project, "result", None)
    if not with_names and (result is None or result.approved_at is None):
        return []
    evaluations = (
        with_final_feedback(FinalEvaluation.objects.filter(project=project))
        .select_related("reviewer__user")
        .order_by("finalized_at", "pk")
    )
    return [
        {
            "comment": e.comment,
            "finalized_at": e.finalized_at,
            "reviewer_name": e.reviewer.user.name if with_names else None,
        }
        for e in evaluations
    ]


def list_finalists(
    *,
    reviewer: ExternalReviewer,
    course_id: int | None = None,
    category_id: int | None = None,
) -> list[dict]:
    """Finalistas da edição vigente dentro da abrangência do avaliador (RF42).

    Vínculo sem curso cobre todos os cursos; com curso, só os desafios dele.
    Levanta FinalFormNotPublished se a edição ainda não publicou o formulário.
    """
    links = list(
        EditionReviewer.objects.filter(
            reviewer=reviewer, edition__status=EditionStatus.PUBLISHED
        )
    )
    published = set(
        FinalForm.objects.filter(
            published=True, edition_id__in=[link.edition_id for link in links]
        ).values_list("edition_id", flat=True)
    )
    if links and not published:
        raise FinalFormNotPublished
    scope = Q(pk__in=[])
    for link in links:
        if link.edition_id in published:
            scope |= Q(edition_id=link.edition_id) & (
                Q(challenge__course_id=link.course_id) if link.course_id else Q()
            )
    projects = (
        Project.objects.filter(scope, result__finalist=True)
        .select_related(
            "team", "edition", "challenge__course", "challenge__sdg", "category"
        )
        .order_by("pk")
    )
    if course_id is not None:
        projects = projects.filter(challenge__course_id=course_id)
    if category_id is not None:
        projects = projects.filter(category_id=category_id)
    statuses = dict(
        FinalEvaluation.objects.filter(reviewer=reviewer).values_list(
            "project_id", "status"
        )
    )
    return [
        {
            "project": project,
            "team": project.team,
            "my_evaluation_status": statuses.get(
                project.pk, FinalEvaluationStatus.PENDING
            ),
        }
        for project in projects
    ]


def list_available_links(course_ids):
    """Vínculos que podem ser sorteados: ativos, de professor com conta ativa."""
    return TeacherCourse.objects.filter(
        course_id__in=course_ids, active=True, teacher__user__is_active=True
    )


def _assignable_projects(**filters):
    links = ProjectEvaluator.objects.filter(removed_at__isnull=True)
    return (
        Project.objects.filter(
            team__status=TeamStatus.ACTIVE, challenge__isnull=False, **filters
        )
        .select_related("team", "challenge__course")
        .prefetch_related(
            Prefetch(
                "evaluators",
                links.select_related("teacher__user").order_by("assigned_at", "pk"),
                to_attr="active_evaluators",
            )
        )
        .order_by("pk")
    )


def _assignment_rows(projects, needed: int) -> list[dict]:
    """Uma linha por projeto; avaliador indisponível não ocupa vaga."""
    available = set(
        list_available_links({p.challenge.course_id for p in projects}).values_list(
            "course_id", "teacher_id"
        )
    )
    rows = []
    for project in projects:
        course_id = project.challenge.course_id
        evaluators = [
            {
                "user_id": link.teacher_id,
                "name": link.teacher.user.name,
                "available": link.course_id == course_id
                and (course_id, link.teacher_id) in available,
            }
            for link in project.active_evaluators
        ]
        rows.append(
            {
                "project": project,
                "title": project.title,
                "team": project.team,
                "course": project.challenge.course,
                "evaluators": evaluators,
                "missing": max(needed - sum(e["available"] for e in evaluators), 0),
            }
        )
    return rows


def list_assignment_rows(edition) -> list[dict]:
    """Projetos que já podem ter avaliadores, com os atribuídos e as vagas.

    shortcut: sem paginação, em poucas consultas; paginar se a edição passar de
    algumas centenas de projetos.
    """
    if edition.status == EditionStatus.SETUP:
        return []
    formation = get_formation_stage(edition)
    projects = [
        p
        for p in _assignable_projects(edition=edition)
        if p.active_evaluators or is_formation_closed(p.team, formation)
    ]
    return _assignment_rows(projects, teachers_needed(edition))


def get_project_assignment(project: Project) -> dict:
    """A linha de um projeto, para a resposta da troca e do sorteio."""
    projects = list(_assignable_projects(pk=project.pk))
    return _assignment_rows(projects, teachers_needed(project.edition))[0]


def get_edition_assignments(edition) -> dict:
    """Projetos com seus avaliadores e a carga de cada professor (RF37).

    Entram na carga os professores disponíveis nos cursos dos desafios ativos e
    quem já tem projeto, mesmo indisponível.
    """
    rows = list_assignment_rows(edition)
    load = Counter(e["user_id"] for row in rows for e in row["evaluators"])
    available = list_available_links(
        edition.challenges.filter(active=True).values("course_id")
    ).values("teacher_id")
    teachers = (
        Teacher.objects.filter(Q(pk__in=available) | Q(pk__in=list(load)))
        .select_related("user")
        .order_by("user__name", "pk")
    )
    return {
        "needed": teachers_needed(edition),
        "projects": rows,
        "teachers": [
            {"user_id": t.pk, "name": t.user.name, "project_count": load[t.pk]}
            for t in teachers
        ],
    }
