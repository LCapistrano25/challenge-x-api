"""Atualizar cadastro de professor pelo administrador (RFXX). RF10, RN04."""

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.exceptions import UserNotFound
from apps.accounts.models import Teacher, TeacherCourse, User
from apps.accounts.rules import ensure_actor_is_admin
from apps.core.models import Course
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification


@transaction.atomic
def update_teacher(
    *,
    actor: User,
    user_id: int,
    name: str | None = None,
    courses: list[dict] | None = None,
) -> Teacher:
    """Atualiza o nome e cria ou atualiza vínculos; os não listados não mudam.

    Marcar o coordenador tira a marca de quem a tinha no curso; omitida, a marca
    se mantém; vínculo inativado a perde.
    """
    ensure_actor_is_admin(actor)
    teacher = Teacher.objects.select_related("user").filter(pk=user_id).first()
    if teacher is None:
        raise UserNotFound()

    if courses:
        ids = {link["course_id"] for link in courses}
        # Trava os cursos: duas marcações de coordenador viram uma depois da outra.
        locked = Course.objects.select_for_update().filter(pk__in=ids).order_by("pk")
        found = set(locked.values_list("pk", flat=True))
        if missing := sorted(ids - found):
            raise ValidationError({"courses": f"Cursos inexistentes: {missing}."})
        for link in courses:
            # O vínculo inativo some do escopo de avaliação, mas fica no histórico.
            defaults = {"active": link["active"]}
            if not link["active"]:
                defaults["is_coordinator"] = False
            elif "is_coordinator" in link:
                defaults["is_coordinator"] = link["is_coordinator"]
            if defaults.get("is_coordinator"):
                TeacherCourse.objects.filter(
                    course_id=link["course_id"], is_coordinator=True
                ).exclude(teacher=teacher).update(
                    is_coordinator=False, updated_at=timezone.now()
                )
            was_coordinator = TeacherCourse.objects.filter(
                teacher=teacher, course_id=link["course_id"], is_coordinator=True
            ).exists()
            TeacherCourse.objects.update_or_create(
                teacher=teacher, course_id=link["course_id"], defaults=defaults
            )
            if defaults.get("is_coordinator") and not was_coordinator:
                _notify_pending_requests(teacher, link["course_id"])

    if name is not None:
        teacher.user.name = name
        teacher.user.save(update_fields=["name", "updated_at"])
    teacher.save(update_fields=["updated_at"])
    return teacher


def _notify_pending_requests(teacher: Teacher, course_id: int) -> None:
    """O novo coordenador passa a decidir os pedidos que já estavam esperando."""
    if not teacher.user.is_active:
        return
    # teams está acima de accounts: o model vem pelo registro do Django.
    requests = apps.get_model("teams", "LeadershipRequest").objects.filter(
        status="PENDING",
        team__status="ACTIVE",
        team__project__challenge__course_id=course_id,
    )
    for leadership_request in requests.select_related("team", "requester__user"):
        team = leadership_request.team
        create_notification(
            user=teacher.user,
            notification_type=NotificationType.TEAM,
            title="Pedido de liderança aguardando você",
            message=(
                f"{leadership_request.requester.user.name} pediu a liderança da "
                f"equipe {team.name}."
            ),
            link=f"/equipes/{team.id}",
        )
