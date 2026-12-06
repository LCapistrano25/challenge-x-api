"""Atualizar cadastro de professor pelo administrador (RFXX). RF10, RN04."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.exceptions import UserNotFound
from apps.accounts.models import Teacher, TeacherCourse, User
from apps.accounts.rules import ensure_actor_is_admin
from apps.core.models import Course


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
            TeacherCourse.objects.update_or_create(
                teacher=teacher, course_id=link["course_id"], defaults=defaults
            )

    if name is not None:
        teacher.user.name = name
        teacher.user.save(update_fields=["name", "updated_at"])
    teacher.save(update_fields=["updated_at"])
    return teacher
