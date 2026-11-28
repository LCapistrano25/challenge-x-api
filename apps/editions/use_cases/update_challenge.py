"""UC05 — Atualizar um desafio da edição (RF05, RN09, RN11)."""

from django.db import transaction

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.models import Challenge, Edition
from apps.editions.rules import (
    ensure_challenge_sdg_is_valid,
    ensure_course_has_teachers,
    ensure_course_is_active,
    ensure_edition_not_closed,
)


@transaction.atomic
def update_challenge(
    *,
    actor: User,
    challenge: Challenge,
    course_id: int | None = None,
    sdg_id: int | None = None,
    description: str | None = None,
    active: bool | None = None,
) -> Challenge:
    ensure_actor_is_admin(actor)
    edition = Edition.objects.select_for_update().get(pk=challenge.edition_id)
    ensure_edition_not_closed(edition)
    challenge = Challenge.objects.select_for_update().get(pk=challenge.pk)

    if course_id is not None and course_id != challenge.course_id:
        ensure_course_is_active(course_id)
    if sdg_id is not None and sdg_id != challenge.sdg_id:
        ensure_challenge_sdg_is_valid(edition.pk, sdg_id)
    # Só confere o que abre o desafio a um curso: editar a descrição não trava.
    final_course = course_id if course_id is not None else challenge.course_id
    final_active = active if active is not None else challenge.active
    opening = final_course != challenge.course_id or (
        final_active and not challenge.active
    )
    if final_active and opening:
        ensure_course_has_teachers(edition, final_course)

    updates = {
        "course_id": course_id,
        "sdg_id": sdg_id,
        "description": description,
        "active": active,
    }
    updates = {field: value for field, value in updates.items() if value is not None}
    for field, value in updates.items():
        setattr(challenge, field, value)
    if updates:
        challenge.save(update_fields=[*updates, "updated_at"])
    return challenge
