"""Avisos do app editions (RF07, RF11)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.factories import ExternalReviewerFactory, UserFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import EditionFactory, StageFactory
from apps.editions.use_cases.extend_stage_deadline import extend_stage_deadline
from apps.editions.use_cases.link_reviewer_to_edition import link_reviewer_to_edition
from apps.notifications.models import Notification, NotificationType
from apps.teams.enums import TeamStatus
from apps.teams.factories import TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


def leader_of(team):
    return team.members.get(active=True).student.user


def test_prazo_prorrogado_avisa_as_equipes_ativas_da_edicao(admin):
    stage = StageFactory(edition__status=EditionStatus.PUBLISHED)
    stage.refresh_from_db()
    team = TeamFactory(edition=stage.edition)
    gone = TeamMemberFactory(
        team=team, edition=stage.edition, active=False, left_at=timezone.now()
    )
    disbanded = TeamFactory(edition=stage.edition, status=TeamStatus.DISBANDED)
    other = TeamFactory()

    extend_stage_deadline(
        actor=admin,
        stage=stage,
        ends_at=stage.ends_at + timedelta(days=1),
        evaluation_ends_at=stage.evaluation_ends_at + timedelta(days=1),
        reason="Feriado.",
    )

    [sent] = Notification.objects.all()
    assert sent.user == leader_of(team)
    assert sent.user != gone.student.user
    assert sent.user not in (leader_of(disbanded), leader_of(other))
    assert sent.type == NotificationType.DELIVERABLE
    assert sent.title == "Prazo prorrogado"
    assert stage.name in sent.message
    assert sent.link == f"/equipes/{team.pk}"


def test_convite_para_a_edicao_avisa_o_avaliador(admin):
    edition = EditionFactory()
    reviewer = ExternalReviewerFactory()

    link_reviewer_to_edition(
        actor=admin, edition=edition, evaluator_id=reviewer.pk, course_id=None
    )

    [sent] = Notification.objects.all()
    assert sent.user == reviewer.user
    assert sent.type == NotificationType.EVALUATION
    assert sent.title == "Convite para a etapa final"
    assert str(edition) in sent.message
    assert sent.link == "/evaluator/finalists"
