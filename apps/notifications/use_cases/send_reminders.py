"""Lembretes por data, de hora em hora; nunca repetem o aviso (RF14, RF37, RF38)."""

from collections import defaultdict
from datetime import datetime, timedelta

from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.models import User
from apps.accounts.selectors import get_course_coordinator
from apps.editions.enums import EditionStatus, StageKind
from apps.editions.models import Edition
from apps.editions.rules import courses_short_of_teachers
from apps.evaluations.enums import EvaluationStatus
from apps.evaluations.models import Evaluation, ProjectEvaluator
from apps.evaluations.rules import get_formation_stage, is_formation_closed
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification
from apps.projects.models import DeadlineExtension, Project, SubmissionVersion
from apps.teams.enums import TeamStatus
from apps.teams.models import TeamMember

ADVANCE = timedelta(days=3)
LAST_DAY = timedelta(days=1)


def send_reminders(*, now: datetime | None = None) -> int:
    """Cria os avisos que as datas pedem e devolve quantos foram criados.

    A dedupe_key leva a data do prazo: repetir a execução não repete o aviso, e um
    prazo prorrogado gera aviso novo. O aviso ao avaliador externo fica de fora:
    o formulário final não tem prazo.

    shortcut: percorre projeto a projeto em poucas consultas por edição; paginar
    se a edição passar de alguns milhares de projetos.
    """
    now = now or timezone.now()
    admins = list(User.objects.filter(role=UserRole.ADMIN, is_active=True))
    sent = 0
    for edition in Edition.objects.filter(status=EditionStatus.PUBLISHED):
        run = _Run(now, edition, admins)
        sent += run.team_reminders() + run.teacher_reminders() + run.admin_reminders()
    return sent


class _Run:
    def __init__(self, now, edition, admins):
        self.now, self.edition, self.admins = now, edition, admins
        self.count = 0
        self.stages = list(edition.stages.order_by("order"))
        self.projects = list(
            Project.objects.filter(edition=edition, team__status=TeamStatus.ACTIVE)
            .select_related("team", "challenge__course")
            .order_by("pk")
        )
        self.members = defaultdict(list)
        for member in TeamMember.objects.filter(
            edition=edition, active=True, team__status=TeamStatus.ACTIVE
        ).select_related("student__user"):
            self.members[member.team_id].append(member.student.user)
        self.extensions = {
            (e.project_id, e.stage_id): e.ends_at
            for e in DeadlineExtension.objects.filter(project__edition=edition)
        }
        self.sent_at = defaultdict(list)
        for version in SubmissionVersion.objects.filter(
            submission__project__edition=edition
        ).select_related("submission"):
            key = (version.submission.project_id, version.submission.stage_id)
            self.sent_at[key].append(version.submitted_at)

    def notify(self, user, kind, title, message, link, key) -> None:
        sent = create_notification(
            user=user,
            notification_type=kind,
            title=title,
            message=message,
            link=link,
            dedupe_key=key,
        )
        self.count += sent is not None

    def deadline(self, project, stage):
        extension = self.extensions.get((project.pk, stage.pk), stage.ends_at)
        return max(stage.ends_at, extension)

    def delivered(self, project, stage) -> bool:
        deadline = self.deadline(project, stage)
        return any(at <= deadline for at in self.sent_at[project.pk, stage.pk])

    def delivery_stages(self):
        return [
            s
            for s in self.stages
            if s.kind == StageKind.SUBMISSION and s.submission_fields.exists()
        ]

    # Equipes ---------------------------------------------------------------

    def team_reminders(self) -> int:
        self.count = 0
        for stage in self.stages:
            if not stage.starts_at <= self.now <= stage.ends_at:
                continue
            for team_id, users in self.members.items():
                for user in users:
                    self.notify(
                        user,
                        NotificationType.DELIVERABLE,
                        "Etapa aberta",
                        f"A etapa {stage.name} está aberta até {_fmt(stage.ends_at)}.",
                        f"/equipes/{team_id}",
                        f"open:{stage.pk}",
                    )
        for stage in self.delivery_stages():
            for project in self.projects:
                deadline = self.deadline(project, stage)
                left = deadline - self.now
                if left <= timedelta(0) or self.delivered(project, stage):
                    continue
                if left <= LAST_DAY:
                    title, tag = "Último dia para a entrega", "d1"
                elif left <= ADVANCE:
                    title, tag = "Faltam 3 dias para a entrega", "d3"
                else:
                    continue
                for user in self.members[project.team_id]:
                    self.notify(
                        user,
                        NotificationType.DELIVERABLE,
                        title,
                        f"A entrega da etapa {stage.name} vence em {_fmt(deadline)}.",
                        f"/projects/{project.pk}/deliverables",
                        f"{tag}:{stage.pk}:{project.pk}:{deadline:%Y%m%d%H%M}",
                    )
        return self.count

    # Professores -----------------------------------------------------------

    def pending_evaluations(self):
        """(projeto, etapa, professor) com entrega válida e avaliação por fazer."""
        links = defaultdict(list)
        for link in ProjectEvaluator.objects.filter(
            project__edition=self.edition, removed_at__isnull=True
        ).select_related("teacher__user"):
            links[link.project_id].append(link.teacher)
        done = set(
            Evaluation.objects.filter(
                project__edition=self.edition, status=EvaluationStatus.FINALIZED
            ).values_list("project_id", "stage_id", "teacher_id")
        )
        for stage in self.delivery_stages():
            if not stage.scored or stage.evaluation_ends_at is None:
                continue
            for project in self.projects:
                if not self.delivered(project, stage):
                    continue
                for teacher in links[project.pk]:
                    if (project.pk, stage.pk, teacher.pk) not in done:
                        yield project, stage, teacher

    def teacher_reminders(self) -> int:
        self.count = 0
        for project, stage, teacher in self.pending_evaluations():
            if self.now <= self.deadline(project, stage):
                continue
            end = stage.evaluation_ends_at
            if self.now <= end:
                self.notify(
                    teacher.user,
                    NotificationType.EVALUATION,
                    "Entrega pronta para avaliar",
                    f"A entrega de {project.team.name} na etapa {stage.name} já "
                    f"pode ser avaliada, até {_fmt(end)}.",
                    "/teacher/projects",
                    f"ready:{stage.pk}:{project.pk}",
                )
            if timedelta(0) < end - self.now <= ADVANCE:
                self.notify(
                    teacher.user,
                    NotificationType.EVALUATION,
                    "Faltam 3 dias para o fim da avaliação",
                    f"A avaliação de {project.team.name} na etapa {stage.name} "
                    f"termina em {_fmt(end)}.",
                    "/teacher/projects",
                    f"ev3:{stage.pk}:{project.pk}:{end:%Y%m%d%H%M}",
                )
        return self.count

    # Admins ----------------------------------------------------------------

    def admin_reminders(self) -> int:
        self.count = 0
        edition = self.edition
        assignments = f"/admin/editions/{edition.pk}/evaluator-assignments"
        late = defaultdict(int)
        for _project, stage, _teacher in self.pending_evaluations():
            if stage.evaluation_ends_at < self.now:
                late[stage] += 1
        for stage, total in late.items():
            self._tell_admins(
                "Avaliações atrasadas",
                f"{total} avaliação(ões) da etapa {stage.name} passaram do prazo.",
                assignments,
                f"late:{stage.pk}:{stage.evaluation_ends_at:%Y%m%d%H%M}",
            )
        formation = get_formation_stage(edition)
        with_evaluator = set(
            ProjectEvaluator.objects.filter(
                project__edition=edition, removed_at__isnull=True
            ).values_list("project_id", flat=True)
        )
        for project in self.projects:
            if project.pk not in with_evaluator and is_formation_closed(
                project.team, formation
            ):
                self._tell_admins(
                    "Projeto sem avaliador",
                    f"O projeto da equipe {project.team.name} não tem avaliador.",
                    assignments,
                    f"noeval:{project.pk}",
                )
        for course_id, name in courses_short_of_teachers(edition):
            self._tell_admins(
                "Curso sem professores suficientes",
                f"{name} não tem professores ativos para a avaliação.",
                assignments,
                f"short:{edition.pk}:{course_id}",
            )
        courses = edition.challenges.filter(active=True, course__active=True)
        for course_id, name in courses.values_list(
            "course_id", "course__name"
        ).distinct():
            if get_course_coordinator(course_id) is None:
                self._tell_admins(
                    "Curso sem coordenador",
                    f"{name} está sem coordenador ativo.",
                    f"/admin/editions/{edition.pk}",
                    f"nocoord:{edition.pk}:{course_id}",
                )
        return self.count

    def _tell_admins(self, title, message, link, key) -> None:
        for admin in self.admins:
            self.notify(admin, NotificationType.SYSTEM, title, message, link, key)


def _fmt(moment: datetime) -> str:
    return f"{timezone.localtime(moment):%d/%m/%Y às %H:%M}"
