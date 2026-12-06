"""Sorteio dos avaliadores dos projetos. RF37, RF38. Ação do sistema e do admin."""

import random
from collections import Counter, defaultdict

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import User
from apps.editions.enums import EditionStatus
from apps.editions.models import Edition
from apps.editions.rules import ensure_edition_not_closed, teachers_needed
from apps.evaluations.models import Evaluation, ProjectEvaluator
from apps.evaluations.rules import ensure_project_can_be_drawn
from apps.evaluations.selectors import list_assignment_rows, list_available_links
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification
from apps.projects.models import Project
from apps.teams.enums import TeamStatus


@transaction.atomic
def draw_evaluators(*, edition: Edition, rng: random.Random | None = None) -> int:
    """Sorteia os projetos ainda sem avaliador e devolve os vínculos criados.

    Entram os projetos de equipe ativa, com desafio e formação encerrada que nunca
    tiveram avaliador do curso do desafio: vaga aberta por troca ou professor
    desativado é do admin. Vínculos de outro curso (desafio trocado) são
    encerrados. Edição não publicada não muda.
    """
    edition = _lock_edition(edition.pk)
    if edition.status != EditionStatus.PUBLISHED:
        return 0
    _close(
        ProjectEvaluator.objects.filter(
            project__edition=edition, project__challenge__isnull=False
        ).exclude(course_id=F("project__challenge__course_id"))
    )
    # shortcut: desafio que volta ao curso anterior (A, B, A numa janela extra)
    # não volta ao automático; o admin usa "Sortear novamente". Guardar o motivo
    # da remoção se isso acontecer.
    drawn = set(
        ProjectEvaluator.objects.filter(project__edition=edition).values_list(
            "project_id", "course_id"
        )
    )
    projects = [
        row["project"]
        for row in list_assignment_rows(edition)
        if (row["project"].pk, row["course"].pk) not in drawn
    ]
    return _assign(edition, projects, rng or random.Random())


@transaction.atomic
def fill_project_evaluators(
    *, project: Project, rng: random.Random | None = None
) -> int:
    """Completa um projeto até o necessário e devolve os vínculos criados.

    Encerra antes os vínculos indisponíveis (conta ou vínculo com o curso
    inativo). Faltando professor, atribui os que houver.

    Levanta EditionClosed em edição encerrada e ValidationError se o projeto
    ainda não pode ser sorteado.
    """
    edition = _lock_edition(project.edition_id)
    ensure_edition_not_closed(edition)
    project = Project.objects.select_related("team", "challenge").get(pk=project.pk)
    ensure_project_can_be_drawn(project, edition)
    course_id = project.challenge.course_id
    available = list_available_links([course_id]).values("teacher_id")
    links = project.evaluators.all()
    _close(links.exclude(course_id=course_id))
    _close(links.exclude(teacher_id__in=available))
    return _assign(edition, [project], rng or random.Random())


def _lock_edition(edition_id: int) -> Edition:
    # Serializa o cron e o admin: sem a trava, os dois preencheriam a mesma vaga.
    return Edition.objects.select_for_update().get(pk=edition_id)


def _close(links) -> None:
    now = timezone.now()
    links.filter(removed_at__isnull=True).update(removed_at=now, updated_at=now)


def _assign(edition: Edition, projects: list, rng: random.Random) -> int:
    """Preenche as vagas: quem já avaliou entra antes, o resto é por menor carga."""
    needed = teachers_needed(edition)
    if not needed or not projects:
        return 0
    available = defaultdict(list)
    for course_id, teacher_id in (
        list_available_links({p.challenge.course_id for p in projects})
        .order_by("teacher_id")
        .values_list("course_id", "teacher_id")
    ):
        available[course_id].append(teacher_id)
    active = defaultdict(set)
    history = set()
    for (
        project_id,
        teacher_id,
        course_id,
        removed_at,
    ) in ProjectEvaluator.objects.filter(project__in=projects).values_list(
        "project_id", "teacher_id", "course_id", "removed_at"
    ):
        history.add((project_id, teacher_id, course_id))
        if removed_at is None:
            active[project_id].add(teacher_id)
    evaluated = set(
        Evaluation.objects.filter(project__in=projects).values_list(
            "project_id", "teacher_id"
        )
    )
    load = Counter(
        ProjectEvaluator.objects.filter(
            project__edition=edition,
            project__team__status=TeamStatus.ACTIVE,
            removed_at__isnull=True,
        ).values_list("teacher_id", flat=True)
    )
    new = []

    def add(project, teacher_id):
        active[project.pk].add(teacher_id)
        load[teacher_id] += 1
        new.append(
            ProjectEvaluator(
                project=project,
                teacher_id=teacher_id,
                course_id=project.challenge.course_id,
            )
        )

    # Edição em andamento: quem já avaliou continua com o projeto, mesmo acima do
    # necessário. Todos entram antes do sorteio, para a carga deles contar.
    for project in projects:
        course_id = project.challenge.course_id
        for teacher_id in available[course_id]:
            if (project.pk, teacher_id) in evaluated and (
                project.pk,
                teacher_id,
                course_id,
            ) not in history:
                add(project, teacher_id)
    for project in projects:
        candidates = [
            t
            for t in available[project.challenge.course_id]
            if t not in active[project.pk]
        ]
        candidates.sort(key=lambda t: (load[t], rng.random()))
        for teacher_id in candidates[: max(needed - len(active[project.pk]), 0)]:
            add(project, teacher_id)
    ProjectEvaluator.objects.bulk_create(new)
    notify_assigned_teachers(new)
    return len(new)


def notify_assigned_teachers(links: list[ProjectEvaluator]) -> None:
    """Avisa cada professor do projeto que passou a ser dele (RF37)."""
    # A PK de Teacher é o próprio usuário.
    users = User.objects.in_bulk([link.teacher_id for link in links])
    for link in links:
        create_notification(
            user=users[link.teacher_id],
            notification_type=NotificationType.EVALUATION,
            title="Projeto atribuído a você",
            message=f"Você vai avaliar o projeto da equipe {link.project.team.name}.",
            link="/teacher/projects",
        )
