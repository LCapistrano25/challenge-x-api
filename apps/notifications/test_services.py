import logging
from unittest.mock import patch

import pytest
from django.db import DatabaseError, IntegrityError, transaction

from apps.accounts.factories import UserFactory
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import create_notification

pytestmark = pytest.mark.django_db


def test_create_notification_sucesso():
    user = UserFactory()

    notif = create_notification(
        user=user,
        notification_type=NotificationType.TEAM,
        title="Convite",
        message="Você foi convidado.",
        link="/convites/1",
    )

    assert notif is not None
    assert Notification.objects.filter(id=notif.id, user=user).exists()


def test_create_notification_falha_vira_log_e_nao_quebra_transacao(caplog):
    user = UserFactory()

    with (
        caplog.at_level(logging.ERROR, logger="apps.notifications.services"),
        patch(
            "apps.notifications.services.Notification.objects.create",
            side_effect=DatabaseError("erro simulado"),
        ),
        transaction.atomic(),
    ):
        result = create_notification(
            user=user,
            notification_type=NotificationType.DELIVERABLE,
            title="Entrega",
            message="Nova entrega registrada.",
        )
        # Garante que a transação externa continua íntegra
        assert Notification.objects.count() == 0

    assert result is None
    assert "Falha ao criar notificação" in caplog.text


def avisar(user, **kwargs):
    return create_notification(
        user=user,
        notification_type=NotificationType.SYSTEM,
        title="Lembrete",
        message="Prazo chegando.",
        **kwargs,
    )


def test_mesma_chave_para_a_mesma_pessoa_nao_repete_nem_registra_erro(caplog):
    user = UserFactory()

    assert avisar(user, dedupe_key="prazo:1") is not None
    with caplog.at_level(logging.ERROR, logger="apps.notifications.services"):
        assert avisar(user, dedupe_key="prazo:1") is None

    assert Notification.objects.count() == 1
    assert caplog.text == ""


def test_chave_vale_por_pessoa_e_sem_chave_sempre_cria():
    first, second = UserFactory(), UserFactory()

    assert avisar(first, dedupe_key="prazo:1") is not None
    assert avisar(second, dedupe_key="prazo:1") is not None
    assert avisar(first, dedupe_key="prazo:2") is not None
    assert avisar(first) is not None
    assert avisar(first) is not None


def test_banco_recusa_chave_repetida_para_a_mesma_pessoa():
    user = UserFactory()
    avisar(user, dedupe_key="prazo:1")

    with pytest.raises(IntegrityError), transaction.atomic():
        Notification.objects.create(
            user=user,
            type=NotificationType.SYSTEM,
            title="Lembrete",
            message="Prazo chegando.",
            dedupe_key="prazo:1",
        )
