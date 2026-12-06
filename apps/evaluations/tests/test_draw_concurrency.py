"""Duas execuções ao mesmo tempo (cron e botão) não duplicam atribuição (RF37)."""

import random
import threading
import time
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from apps.accounts.factories import TeacherCourseFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import ChallengeFactory, EditionFactory, StageFactory
from apps.evaluations.models import ProjectEvaluator
from apps.evaluations.use_cases import draw_evaluators as module
from apps.projects.factories import ProjectFactory

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def setup():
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
    challenge = ChallengeFactory(edition=edition)
    projects = [
        ProjectFactory(team__edition=edition, challenge=challenge) for _ in range(3)
    ]
    for _ in range(4):
        TeacherCourseFactory(course=challenge.course)
    return edition, projects


@pytest.fixture
def slow_read(monkeypatch):
    """Alarga a janela entre ler os projetos e gravar os vínculos."""
    original = module.list_assignment_rows

    def slow(edition):
        rows = original(edition)
        time.sleep(0.5)
        return rows

    monkeypatch.setattr(module, "list_assignment_rows", slow)


def in_parallel(*calls):
    results, errors = [None] * len(calls), []
    barrier = threading.Barrier(len(calls))

    def run(index, call):
        try:
            barrier.wait()
            results[index] = call()
        except Exception as error:  # noqa: BLE001 (o teste mostra o erro)
            errors.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i, c)) for i, c in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    return results


def test_dois_sorteios_ao_mesmo_tempo_nao_duplicam(setup, slow_read):
    edition, projects = setup

    def draw():
        return module.draw_evaluators(edition=edition, rng=random.Random(1))

    results = in_parallel(draw, draw)

    assert sorted(results) == [0, 6]
    assert ProjectEvaluator.objects.count() == 6
    for project in projects:
        assert project.evaluators.filter(removed_at__isnull=True).count() == 2


def test_cron_e_botao_ao_mesmo_tempo_nao_passam_do_necessario(setup, slow_read):
    edition, (project, *_) = setup

    def draw():
        return module.draw_evaluators(edition=edition, rng=random.Random(1))

    def button():
        return module.fill_project_evaluators(project=project)

    in_parallel(draw, button)

    assert project.evaluators.filter(removed_at__isnull=True).count() == 2
    assert ProjectEvaluator.objects.filter(removed_at__isnull=True).count() == 6
