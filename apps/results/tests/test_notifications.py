# ruff: noqa: F811
"""Aviso de parecer final disponível, na homologação (RF15)."""

import pytest

from apps.evaluations.models import FinalEvaluation
from apps.notifications.models import Notification, NotificationType
from apps.results.tests.test_use_cases import (  # noqa: F401
    approve_finalists,
    calculated,
    homologable,
    leader_of,
)

pytestmark = pytest.mark.django_db


def parecer_avisos():
    return Notification.objects.filter(title="Parecer final disponível")


def test_finalista_com_parecer_recebe_o_aviso_ao_homologar(admin, edition, calculated):
    first, second, _ = calculated
    homologable(admin, edition, calculated, [first])
    FinalEvaluation.objects.update(comment="Ótimo projeto.")

    approve_finalists(actor=admin, edition=edition)

    [sent] = parecer_avisos()
    assert sent.user == leader_of(first).student.user
    assert sent.type == NotificationType.EVALUATION
    assert sent.link == f"/projects/{first.pk}/scores"


def test_finalista_sem_parecer_nao_recebe_o_aviso(admin, edition, calculated):
    first, *_ = calculated
    homologable(admin, edition, calculated, [first])

    approve_finalists(actor=admin, edition=edition)

    assert not parecer_avisos().exists()


def test_finalista_com_parecer_so_de_espacos_nao_recebe_o_aviso(
    admin, edition, calculated
):
    first, *_ = calculated
    homologable(admin, edition, calculated, [first])
    FinalEvaluation.objects.update(comment="   \n ")

    approve_finalists(actor=admin, edition=edition)

    assert not parecer_avisos().exists()
