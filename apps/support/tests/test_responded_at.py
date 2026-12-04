"""Data de resposta do chamado (#399, item 2)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.tests.contract import mismatches, schema
from apps.support.enums import SupportTicketStatus
from apps.support.factories import SupportTicketFactory
from apps.support.serializers import (
    SupportTicketAdminSerializer,
    SupportTicketSerializer,
)
from apps.support.use_cases.answer_ticket import answer_ticket

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


def test_responder_grava_a_data_da_resposta(admin):
    ticket = SupportTicketFactory()
    before = timezone.now()
    ticket = answer_ticket(actor=admin, ticket=ticket, support_response="Feito.")
    assert ticket.responded_at is not None
    assert ticket.responded_at >= before


def test_mesma_resposta_nao_muda_a_data(admin):
    ticket = answer_ticket(
        actor=admin, ticket=SupportTicketFactory(), support_response="Feito."
    )
    first = ticket.responded_at
    ticket = answer_ticket(actor=admin, ticket=ticket, support_response="  Feito.  ")
    assert ticket.responded_at == first


def test_mudar_so_status_nao_grava_data(admin):
    ticket = answer_ticket(
        actor=admin,
        ticket=SupportTicketFactory(),
        status=SupportTicketStatus.IN_PROGRESS,
    )
    assert ticket.responded_at is None


def test_resposta_editada_atualiza_a_data(admin):
    ticket = answer_ticket(
        actor=admin, ticket=SupportTicketFactory(), support_response="Feito."
    )
    # Recua a primeira data: o relógio do Windows pode repetir o mesmo instante.
    first = ticket.responded_at - timedelta(hours=1)
    type(ticket).objects.filter(pk=ticket.pk).update(responded_at=first)
    ticket = answer_ticket(actor=admin, ticket=ticket, support_response="Refeito.")
    assert ticket.responded_at > first


def test_resposta_apagada_limpa_a_data(admin):
    ticket = answer_ticket(
        actor=admin, ticket=SupportTicketFactory(), support_response="Feito."
    )
    ticket = answer_ticket(actor=admin, ticket=ticket, support_response="")
    assert ticket.responded_at is None


@pytest.mark.parametrize(
    "serializer, name",
    [
        (SupportTicketSerializer, "SupportTicket"),
        (SupportTicketAdminSerializer, "SupportTicketAdmin"),
    ],
)
def test_solicitante_e_admin_recebem_a_data(admin, serializer, name):
    ticket = answer_ticket(
        actor=admin, ticket=SupportTicketFactory(), support_response="Feito."
    )
    data = serializer(ticket).data
    assert data["responded_at"] is not None
    assert mismatches(dict(data), schema(name)) == []
