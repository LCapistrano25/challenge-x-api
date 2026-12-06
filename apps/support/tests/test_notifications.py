"""Avisos do app support."""

import pytest

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.notifications.models import Notification, NotificationType
from apps.support.use_cases.open_ticket import open_ticket

pytestmark = pytest.mark.django_db


def test_chamado_novo_avisa_os_admins_ativos():
    admins = UserFactory.create_batch(2, role=UserRole.ADMIN)
    UserFactory(role=UserRole.ADMIN, is_active=False)
    requester = UserFactory(role=UserRole.STUDENT)

    ticket = open_ticket(actor=requester, title="Matrícula", description="Errada.")

    sent = Notification.objects.all()
    assert {n.user for n in sent} == set(admins)
    assert len(sent) == 2
    assert sent[0].type == NotificationType.SYSTEM
    assert sent[0].title == "Novo chamado de suporte"
    assert "Matrícula" in sent[0].message
    assert sent[0].link == f"/support/tickets/{ticket.pk}"
