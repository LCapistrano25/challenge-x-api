"""Lembretes por data: nunca repetem o aviso à mesma pessoa (RF14, RF37, RF38)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.factories import TeacherCourseFactory, UserFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    ChallengeFactory,
    EditionFactory,
    StageFactory,
    StageSubmissionFieldFactory,
)
from apps.evaluations.factories import EvaluationFactory, ProjectEvaluatorFactory
from apps.notifications.models import Notification
from apps.notifications.use_cases.send_reminders import send_reminders
from apps.projects.factories import (
    DeadlineExtensionFactory,
    ProjectFactory,
    SubmissionFactory,
    SubmissionVersionFactory,
)
from apps.teams.factories import TeamMemberFactory

pytestmark = pytest.mark.django_db

NOW = timezone.now().replace(microsecond=0)
DAY = timedelta(days=1)


@pytest.fixture
def edition():
    return EditionFactory(status=EditionStatus.PUBLISHED)


@pytest.fixture
def project(edition):
    return ProjectFactory(team__edition=edition)


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


def stage_at(edition, *, starts=-10 * DAY, ends=10 * DAY, evaluation=5 * DAY, **kw):
    stage = StageFactory(
        edition=edition,
        starts_at=NOW + starts,
        ends_at=NOW + ends,
        evaluation_ends_at=NOW + ends + evaluation,
        **kw,
    )
    StageSubmissionFieldFactory(stage=stage)
    return stage


def deliver(project, stage, at):
    return SubmissionVersionFactory(
        submission=SubmissionFactory(project=project, stage=stage), submitted_at=at
    )


def titles(user=None):
    sent = Notification.objects.all()
    if user is not None:
        sent = sent.filter(user=user)
    return sorted(sent.values_list("title", flat=True))


def leader(project):
    return project.team.members.get(active=True).student.user


def assign(project):
    teacher_link = TeacherCourseFactory(course=project.challenge.course)
    ProjectEvaluatorFactory(project=project, teacher=teacher_link.teacher)
    return teacher_link.teacher


def test_etapa_aberta_avisa_equipes_ativas_uma_vez(edition, project):
    stage_at(edition, starts=-1 * DAY)
    inactive = TeamMemberFactory(
        team=project.team, edition=edition, active=False, left_at=NOW
    )

    assert send_reminders(now=NOW) == 1
    assert titles(leader(project)) == ["Etapa aberta"]
    assert not Notification.objects.filter(user=inactive.student.user).exists()
    assert send_reminders(now=NOW) == 0


def test_etapa_que_ainda_nao_abriu_ou_ja_fechou_nao_avisa(edition, project):
    stage_at(edition, starts=1 * DAY, ends=20 * DAY)
    stage_at(edition, starts=-20 * DAY, ends=-1 * DAY)

    assert send_reminders(now=NOW) == 0


def test_faltam_tres_dias_e_ultimo_dia_sem_entrega(edition, project):
    stage_at(edition, ends=2 * DAY + 12 * timedelta(hours=1))
    assert titles() == []

    send_reminders(now=NOW)
    assert "Faltam 3 dias para a entrega" in titles(leader(project))
    assert "Último dia para a entrega" not in titles(leader(project))

    send_reminders(now=NOW + 2 * DAY)
    assert "Último dia para a entrega" in titles(leader(project))


def test_equipe_com_entrega_valida_nao_e_lembrada(edition, project):
    stage = stage_at(edition, ends=2 * DAY)
    deliver(project, stage, NOW - DAY)

    send_reminders(now=NOW)

    assert not {"Faltam 3 dias para a entrega"} & set(titles())


def test_prorrogacao_vale_e_o_novo_prazo_gera_aviso_novo(edition, project):
    stage = stage_at(edition, ends=2 * DAY)
    DeadlineExtensionFactory(
        project=project, stage=stage, ends_at=NOW + 10 * DAY, reason="Atestado."
    )
    send_reminders(now=NOW)
    assert "Faltam 3 dias para a entrega" not in titles()

    extension = project.deadline_extensions.get()
    extension.ends_at = NOW + 2 * DAY + 6 * timedelta(hours=1)
    extension.save()
    send_reminders(now=NOW)
    assert titles(leader(project)).count("Faltam 3 dias para a entrega") == 1

    extension.ends_at = NOW + 2 * DAY + 8 * timedelta(hours=1)
    extension.save()
    send_reminders(now=NOW)
    assert titles(leader(project)).count("Faltam 3 dias para a entrega") == 2


def test_entrega_pronta_para_avaliar_avisa_o_professor_do_projeto(edition, project):
    stage = stage_at(edition, ends=-1 * DAY)
    deliver(project, stage, NOW - 2 * DAY)
    teacher = assign(project)
    other = ProjectFactory(team__edition=edition)  # sem entrega
    assign(other)

    send_reminders(now=NOW)

    assert titles(teacher.user) == ["Entrega pronta para avaliar"]
    assert len([t for t in titles() if t == "Entrega pronta para avaliar"]) == 1


def test_prazo_prorrogado_da_equipe_adia_o_aviso_ao_professor(edition, project):
    stage = stage_at(edition, ends=-1 * DAY)
    DeadlineExtensionFactory(
        project=project, stage=stage, ends_at=NOW + 2 * DAY, reason="Atestado."
    )
    deliver(project, stage, NOW - 2 * DAY)
    teacher = assign(project)

    send_reminders(now=NOW)

    assert "Entrega pronta para avaliar" not in titles(teacher.user)


def test_faltam_tres_dias_de_avaliacao_com_pendencia(edition, project):
    stage = stage_at(edition, ends=-5 * DAY, evaluation=7 * DAY)
    deliver(project, stage, NOW - 6 * DAY)
    pending, done = assign(project), assign(project)
    EvaluationFactory(project=project, stage=stage, teacher=done, finalized=True)

    send_reminders(now=NOW)

    assert "Faltam 3 dias para o fim da avaliação" in titles(pending.user)
    assert titles(done.user) == []  # nem o aviso de pronta: já avaliou


def test_admins_recebem_o_que_esta_errado(edition, project, admin):
    StageFactory(
        edition=edition,
        formation=True,
        starts_at=NOW - 40 * DAY,
        ends_at=NOW - 30 * DAY,
    )
    stage = stage_at(edition, ends=-5 * DAY)
    stage.evaluation_ends_at = NOW - 1 * DAY
    stage.save()
    deliver(project, stage, NOW - 6 * DAY)
    teacher = assign(project)
    ChallengeFactory(edition=edition)  # curso sem professores nem coordenador
    ProjectFactory(team__edition=edition)  # sem avaliador

    send_reminders(now=NOW)

    sent = set(titles(admin))
    assert {
        "Avaliações atrasadas",
        "Projeto sem avaliador",
        "Curso sem professores suficientes",
        "Curso sem coordenador",
    } <= sent
    assert teacher.user.pk != admin.pk


def test_executar_duas_vezes_devolve_zero(edition, project, admin):
    stage_at(edition, ends=2 * DAY)
    ChallengeFactory(edition=edition)

    assert send_reminders(now=NOW) > 0
    assert send_reminders(now=NOW) == 0


def test_edicao_que_nao_esta_publicada_e_ignorada(project):
    project.edition.status = EditionStatus.SETUP
    project.edition.save()
    stage_at(project.edition, ends=2 * DAY)

    assert send_reminders(now=NOW) == 0
