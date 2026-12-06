import logging

from django.db import transaction

from apps.notifications.models import Notification, NotificationType

logger = logging.getLogger(__name__)


def create_notification(
    *,
    user,
    notification_type: NotificationType,
    title: str,
    message: str,
    link: str | None = None,
    dedupe_key: str = "",
) -> Notification | None:
    """Cria uma notificação para um usuário.

    Com dedupe_key, a mesma pessoa não recebe o aviso duas vezes: a repetição
    devolve None. Falhas são registradas em log e não interrompem o caso de uso
    chamador.
    """
    try:
        with transaction.atomic():
            # Numa corrida, quem recusa é a constraint, e cai no log abaixo.
            sent = Notification.objects.filter(user=user, dedupe_key=dedupe_key)
            if dedupe_key and sent.exists():
                return None
            return Notification.objects.create(
                user=user,
                type=notification_type,
                title=title,
                message=message,
                link=link,
                dedupe_key=dedupe_key,
            )
    except Exception:
        logger.exception(
            "Falha ao criar notificação (type=%s, user_id=%s, title=%r)",
            notification_type,
            getattr(user, "id", None),
            title,
        )
        return None
