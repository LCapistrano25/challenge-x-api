"""Lembretes por data: nunca repetem o aviso à mesma pessoa (RF14, RF37, RF38)."""

from datetime import datetime, timedelta
from io import StringIO

import pytest
from django.core.management import call_command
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
from apps.evaluations.models import ProjectEvaluator
from apps.notifications.models import Notification
from apps.notifications.use_cases.send_reminders import send_reminders
from apps.projects.factories import (
    DeadlineExtensionFactory,
    ProjectFactory,
    SubmissionFactory,
    SubmissionVersionFactory,
)
from apps.teams.enums import TeamStatus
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


# Virada do dia, limites e prorrogação ----------------------------------------

HOUR = timedelta(hours=1)


def at_local(day, hour, minute=0):
    """Instante no horário de Brasília (o fuso do projeto)."""
    naive = datetime(2026, 12, day, hour, minute)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def fixed_stage(edition, ends, **kw):
    stage = StageFactory(
        edition=edition,
        starts_at=ends - 30 * DAY,
        ends_at=ends,
        evaluation_ends_at=ends + 5 * DAY,
        **kw,
    )
    StageSubmissionFieldFactory(stage=stage)
    return stage


def count(user, title):
    return Notification.objects.filter(user=user, title=title).count()


def test_execucao_de_hora_em_hora_pela_virada_do_dia_nao_repete(edition, project):
    ends = at_local(10, 0, 30)  # o prazo cai logo depois da meia-noite
    fixed_stage(edition, ends)
    member = leader(project)

    now = ends - 3 * DAY - 6 * HOUR
    while now < ends:
        send_reminders(now=now)
        assert send_reminders(now=now) == 0  # a mesma hora duas vezes
        now += HOUR

    assert count(member, "Faltam 3 dias para a entrega") == 1
    assert count(member, "Último dia para a entrega") == 1
    assert count(member, "Etapa aberta") == 1


@pytest.mark.parametrize(
    "left, title",
    [
        (3 * DAY + timedelta(seconds=1), None),
        (3 * DAY, "Faltam 3 dias para a entrega"),
        (1 * DAY + timedelta(seconds=1), "Faltam 3 dias para a entrega"),
        (1 * DAY, "Último dia para a entrega"),
        (timedelta(seconds=1), "Último dia para a entrega"),
        (timedelta(0), None),
        (-1 * HOUR, None),
    ],
)
def test_limites_dos_avisos_de_entrega(edition, project, left, title):
    ends = at_local(10, 12)
    fixed_stage(edition, ends)

    send_reminders(now=ends - left)

    sent = set(titles(leader(project))) - {"Etapa aberta"}
    assert sent == ({title} if title else set())


def test_prorrogacao_depois_do_prazo_original_volta_a_avisar(edition, project):
    ends = at_local(10, 12)
    stage = fixed_stage(edition, ends)
    send_reminders(now=ends + 1 * HOUR)  # prazo perdido: nada de aviso de entrega
    assert "Último dia para a entrega" not in titles()

    DeadlineExtensionFactory(
        project=project, stage=stage, ends_at=ends + 2 * DAY, reason="Atestado."
    )
    send_reminders(now=ends + 1 * HOUR)

    assert count(leader(project), "Último dia para a entrega") == 0
    assert count(leader(project), "Faltam 3 dias para a entrega") == 1
    send_reminders(now=ends + 1 * DAY + 1 * HOUR)
    assert count(leader(project), "Último dia para a entrega") == 1
    assert send_reminders(now=ends + 1 * DAY + 1 * HOUR) == 0


def test_prorrogacao_antes_do_prazo_da_etapa_nao_encurta(edition, project):
    ends = at_local(10, 12)
    stage = fixed_stage(edition, ends)
    DeadlineExtensionFactory(
        project=project, stage=stage, ends_at=ends - 5 * DAY, reason="Teste."
    )

    send_reminders(now=ends - 2 * DAY)

    assert count(leader(project), "Faltam 3 dias para a entrega") == 1


def test_prorrogar_depois_do_aviso_gera_aviso_para_o_novo_prazo(edition, project):
    ends = at_local(10, 12)
    stage = fixed_stage(edition, ends)
    send_reminders(now=ends - 2 * DAY)
    assert count(leader(project), "Faltam 3 dias para a entrega") == 1

    DeadlineExtensionFactory(
        project=project, stage=stage, ends_at=ends + 2 * DAY, reason="Atestado."
    )
    send_reminders(now=ends - 2 * DAY)  # o novo prazo está a 4 dias: nada novo
    assert count(leader(project), "Faltam 3 dias para a entrega") == 1

    send_reminders(now=ends)  # faltam 2 dias para o novo prazo
    assert count(leader(project), "Faltam 3 dias para a entrega") == 2


def test_fim_da_avaliacao_alterado_gera_aviso_novo_ao_professor(edition, project):
    stage = fixed_stage(edition, at_local(1, 12))
    deliver(project, stage, at_local(1, 11))
    teacher = assign(project)
    send_reminders(now=at_local(4, 12))
    assert count(teacher.user, "Faltam 3 dias para o fim da avaliação") == 1

    stage.evaluation_ends_at = at_local(7, 12)
    stage.save()
    send_reminders(now=at_local(4, 12))
    send_reminders(now=at_local(4, 13))

    assert count(teacher.user, "Faltam 3 dias para o fim da avaliação") == 2


def test_professor_trocado_nao_recebe_e_o_substituto_recebe(edition, project):
    stage = fixed_stage(edition, at_local(1, 12))
    deliver(project, stage, at_local(1, 11))
    old = assign(project)
    ProjectEvaluator.objects.filter(teacher=old).update(removed_at=NOW)
    new = assign(project)

    send_reminders(now=at_local(2, 12))

    assert titles(old.user) == []
    assert titles(new.user) == ["Entrega pronta para avaliar"]


def test_admin_inativo_nao_recebe(edition, project, admin):
    inactive = UserFactory(role=UserRole.ADMIN, is_active=False)
    ChallengeFactory(edition=edition)  # curso sem coordenador

    send_reminders(now=NOW)

    assert count(admin, "Curso sem coordenador") == 2
    assert not Notification.objects.filter(user=inactive).exists()


def test_projeto_sem_avaliador_so_depois_do_fim_da_formacao(edition, admin):
    # is_formation_closed lê o relógio real, não o `now` do comando.
    real = timezone.now()
    formation = StageFactory(
        edition=edition,
        formation=True,
        starts_at=real - 5 * DAY,
        ends_at=real + 5 * DAY,
    )
    ProjectFactory(team__edition=edition)
    send_reminders(now=NOW)
    assert count(admin, "Projeto sem avaliador") == 0

    formation.ends_at = real - 1 * DAY
    formation.save()
    send_reminders(now=NOW)
    assert count(admin, "Projeto sem avaliador") == 1
    assert send_reminders(now=NOW) == 0


def test_equipe_desfeita_nao_recebe_nada(edition):
    stage_at(edition, ends=2 * DAY)
    gone = ProjectFactory(team__edition=edition)
    gone.team.status = TeamStatus.DISBANDED
    gone.team.save()

    assert send_reminders(now=NOW) == 0


def test_comando_mostra_quantos_criou_e_repetir_nao_cria(edition, project):
    stage_at(edition, starts=-1 * DAY)
    out = StringIO()

    call_command("send_reminders", stdout=out)
    again = StringIO()
    call_command("send_reminders", stdout=again)

    assert "Lembretes criados: 1." in out.getvalue()
    assert "Lembretes criados: 0." in again.getvalue()
