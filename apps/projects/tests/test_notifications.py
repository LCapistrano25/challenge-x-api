"""Avisos do app projects (RF14)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.editions.factories import StageFactory
from apps.notifications.models import Notification, NotificationType
from apps.projects.factories import ProjectFactory
from apps.projects.use_cases.extend_deadline import extend_deadline
from apps.teams.factories import TeamMemberFactory

pytestmark = pytest.mark.django_db


def test_reenvio_autorizado_avisa_a_equipe_ativa():
    project = ProjectFactory()
    member = TeamMemberFactory(team=project.team, edition=project.edition)
    gone = TeamMemberFactory(
        team=project.team, edition=project.edition, active=False, left_at=timezone.now()
    )
    stage = StageFactory(edition=project.edition)

    extend_deadline(
        actor=UserFactory(role=UserRole.ADMIN),
        project=project,
        stage=stage,
        ends_at=stage.ends_at + timedelta(days=2),
        reason="Atestado médico.",
    )

    sent = Notification.objects.filter(type=NotificationType.DELIVERABLE)
    users = {n.user_id for n in sent}
    assert member.student.user.pk in users
    assert gone.student.user.pk not in users
    assert len(users) == 2
    assert sent[0].title == "Reenvio autorizado"
    assert stage.name in sent[0].message
    assert sent[0].link == f"/projects/{project.pk}/deliverables"
