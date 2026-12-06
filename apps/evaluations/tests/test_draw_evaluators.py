import random
from collections import Counter
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts.factories import TeacherCourseFactory
from apps.core.factories import CourseFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import ChallengeFactory, EditionFactory, StageFactory
from apps.evaluations.factories import EvaluationFactory, ProjectEvaluatorFactory
from apps.evaluations.models import ProjectEvaluator
from apps.evaluations.selectors import list_assignment_rows
from apps.evaluations.use_cases.draw_evaluators import (
    draw_evaluators,
    fill_project_evaluators,
)
from apps.projects.factories import ProjectFactory
from apps.teams.enums import TeamStatus
from apps.teams.rules import get_formation_deadline

pytestmark = pytest.mark.django_db


@pytest.fixture
def edition():
    # Formação encerrada há 10 dias; a etapa pontuada pede 2 avaliações.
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
def challenge(edition):
    return ChallengeFactory(edition=edition)


def projects(challenge, n=1, **kwargs):
    return [
        ProjectFactory(team__edition=challenge.edition, challenge=challenge, **kwargs)
        for _ in range(n)
    ]


def teachers(course, n):
    return [TeacherCourseFactory(course=course).teacher for _ in range(n)]


def draw(edition):
    return draw_evaluators(edition=edition, rng=random.Random(1))


def active(project):
    return set(
        ProjectEvaluator.objects.filter(
            project=project, removed_at__isnull=True
        ).values_list("teacher_id", flat=True)
    )


def formation(edition):
    return edition.stages.get(kind="FORMATION")


def test_divide_a_carga_entre_os_professores(edition, challenge):
    projects(challenge, 10)
    teachers(challenge.course, 4)

    assert draw(edition) == 20

    load = Counter(ProjectEvaluator.objects.values_list("teacher_id", flat=True))
    assert max(load.values()) - min(load.values()) <= 1
    assert len(load) == 4


def test_rodar_de_novo_nao_muda_nada(edition, challenge):
    projects(challenge, 3)
    teachers(challenge.course, 3)
    draw(edition)

    assert draw(edition) == 0
    assert ProjectEvaluator.objects.count() == 6


def test_trava_a_edicao_para_serializar_cron_e_botao(edition, challenge):
    (project,) = projects(challenge)

    for run in (
        lambda: draw(edition),
        lambda: fill_project_evaluators(project=project),
    ):
        with CaptureQueriesContext(connection) as queries:
            run()
        first = next(q["sql"] for q in queries if q["sql"].startswith("SELECT"))
        assert 'FROM "editions_edition"' in first
        assert "FOR UPDATE" in first


@pytest.mark.parametrize(
    "starts, ends",
    [(1, 10), (-1, 10)],
    ids=["antes do inicio", "durante"],
)
def test_nao_sorteia_antes_do_fim_da_formacao(edition, challenge, starts, ends):
    now = timezone.now()
    stage = formation(edition)
    stage.__class__.objects.filter(pk=stage.pk).update(
        starts_at=now + timedelta(days=starts), ends_at=now + timedelta(days=ends)
    )
    projects(challenge)
    teachers(challenge.course, 2)

    assert draw(edition) == 0


def test_respeita_a_janela_extra_da_equipe(edition, challenge):
    (project,) = projects(
        challenge, team__formation_extended_until=timezone.now() + timedelta(hours=1)
    )
    teachers(challenge.course, 2)

    assert draw(edition) == 0

    team = project.team
    team.formation_extended_until = timezone.now() - timedelta(hours=1)
    team.save(update_fields=["formation_extended_until"])
    assert get_formation_deadline(team) < timezone.now()
    assert draw(edition) == 2


def test_sem_etapa_de_formacao_nao_sorteia():
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    StageFactory(edition=edition, min_evaluations=2)
    challenge = ChallengeFactory(edition=edition)
    projects(challenge)
    teachers(challenge.course, 2)

    assert draw(edition) == 0


def test_ignora_equipe_inativa_e_projeto_sem_desafio(edition, challenge):
    projects(challenge, team__status=TeamStatus.DISBANDED, team__situation=None)
    ProjectFactory(team__edition=edition, challenge=None)
    teachers(challenge.course, 2)

    assert draw(edition) == 0


def test_ignora_edicao_nao_publicada(edition, challenge):
    projects(challenge)
    teachers(challenge.course, 2)
    edition.__class__.objects.filter(pk=edition.pk).update(status=EditionStatus.SETUP)

    assert draw(edition) == 0


def close(edition):
    edition.__class__.objects.filter(pk=edition.pk).update(
        status=EditionStatus.CLOSED, closed_at=timezone.now()
    )


def test_ignora_edicao_encerrada_mesmo_listada(edition, challenge):
    (project,) = projects(challenge)
    teachers(challenge.course, 2)
    close(edition)
    edition.refresh_from_db()
    # A listagem mostra a edição encerrada; o sorteio não pode usá-la para atribuir.
    assert [row["project"] for row in list_assignment_rows(edition)] == [project]

    assert draw(edition) == 0

    assert not ProjectEvaluator.objects.exists()


def test_edicao_encerrada_nao_encerra_vinculo_de_outro_curso(edition, challenge):
    (project,) = projects(challenge)
    old = {t.pk for t in teachers(challenge.course, 2)}
    draw(edition)
    new_challenge = ChallengeFactory(edition=edition)
    teachers(new_challenge.course, 2)
    project.challenge = new_challenge
    project.save(update_fields=["challenge"])
    close(edition)

    assert draw(edition) == 0

    assert active(project) == old
    assert not ProjectEvaluator.objects.filter(removed_at__isnull=False).exists()


def test_comando_nao_toca_edicao_encerrada(edition, challenge):
    (project,) = projects(challenge)
    teachers(challenge.course, 1)
    close(edition)
    out = StringIO()

    call_command("draw_evaluators", stdout=out)

    assert "Avaliadores sorteados: 0." in out.getvalue()
    assert f"Projeto {project.pk} " not in out.getvalue()
    assert not ProjectEvaluator.objects.exists()


def test_so_escolhe_professor_ativo_do_curso_do_desafio(edition, challenge):
    (project,) = projects(challenge)
    (ok,) = teachers(challenge.course, 1)
    TeacherCourseFactory(course=CourseFactory())
    TeacherCourseFactory(course=challenge.course, active=False)
    TeacherCourseFactory(course=challenge.course, teacher__user__is_active=False)

    # Necessário 2 e um só disponível: atribui o que há, sem erro.
    assert draw(edition) == 1
    assert active(project) == {ok.pk}


def test_quem_ja_avaliou_continua_com_o_projeto(edition, challenge):
    project, other = projects(challenge, 2)
    stage = edition.stages.get(order=2)
    all_teachers = teachers(challenge.course, 4)
    for teacher in all_teachers[:3]:
        EvaluationFactory(project=project, stage=stage, teacher=teacher)
    EvaluationFactory(project=other, stage=stage, teacher=all_teachers[3])

    draw(edition)

    # Três já avaliaram: todos ficam, mesmo acima do necessário.
    assert active(project) == {t.pk for t in all_teachers[:3]}
    assert len(active(other)) == 2
    assert all_teachers[3].pk in active(other)


def test_nao_repoe_vaga_de_troca_ou_de_professor_desativado(edition, challenge):
    (project,) = projects(challenge)
    replaced = ProjectEvaluatorFactory(project=project, removed_at=timezone.now())
    teachers(challenge.course, 3)
    EvaluationFactory(
        project=project, stage=edition.stages.get(order=2), teacher=replaced.teacher
    )

    assert draw(edition) == 0
    assert active(project) == set()


def test_desafio_de_outro_curso_encerra_os_vinculos_e_sorteia_de_novo(
    edition, challenge
):
    (project,) = projects(challenge)
    teachers(challenge.course, 2)
    draw(edition)
    new_challenge = ChallengeFactory(edition=edition)
    new_teachers = teachers(new_challenge.course, 2)
    project.challenge = new_challenge
    project.save(update_fields=["challenge"])

    assert draw(edition) == 2

    assert active(project) == {t.pk for t in new_teachers}
    assert ProjectEvaluator.objects.filter(removed_at__isnull=False).count() == 2


def test_completar_projeto_encerra_indisponivel_e_preenche_a_vaga(edition, challenge):
    (project,) = projects(challenge)
    first, second = teachers(challenge.course, 2)
    draw(edition)
    (third,) = teachers(challenge.course, 1)
    first.user.is_active = False
    first.user.save(update_fields=["is_active"])

    assert fill_project_evaluators(project=project) == 1

    assert active(project) == {second.pk, third.pk}


def test_completar_nao_devolve_quem_foi_trocado_so_por_ter_avaliado(edition, challenge):
    (project,) = projects(challenge)
    replaced = ProjectEvaluatorFactory(project=project, removed_at=timezone.now())
    TeacherCourseFactory(teacher=replaced.teacher, course=challenge.course)
    EvaluationFactory(
        project=project, stage=edition.stages.get(order=2), teacher=replaced.teacher
    )
    # Com mais carga que os outros, só voltaria pela regra de quem já avaliou.
    (busy,) = projects(challenge)
    ProjectEvaluatorFactory(project=busy, teacher=replaced.teacher)
    fresh = teachers(challenge.course, 2)

    assert fill_project_evaluators(project=project) == 2
    assert active(project) == {t.pk for t in fresh}


def test_um_vinculo_ativo_por_projeto_e_professor():
    link = ProjectEvaluatorFactory()
    ProjectEvaluatorFactory(
        project=link.project, teacher=link.teacher, removed_at=timezone.now()
    )

    with pytest.raises(IntegrityError, match="unique_active_project_evaluator"):
        ProjectEvaluatorFactory(project=link.project, teacher=link.teacher)


def test_comando_imprime_o_total_e_os_projetos_com_falta(edition, challenge):
    (project,) = projects(challenge)
    teachers(challenge.course, 1)
    out = StringIO()

    call_command("draw_evaluators", stdout=out)

    assert "Avaliadores sorteados: 1." in out.getvalue()
    assert f"Projeto {project.pk} " in out.getvalue()
    assert "faltam 1" in out.getvalue()
