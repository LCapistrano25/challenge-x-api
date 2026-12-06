"""UC07 — Define os vídeos de orientação da etapa (RF07)."""

from django.db import transaction

from apps.accounts.models import User
from apps.accounts.rules import ensure_actor_is_admin
from apps.editions.exceptions import StageNotFound
from apps.editions.models import Edition, Stage
from apps.editions.rules import ensure_edition_not_closed, ensure_stage_videos_are_valid


@transaction.atomic
def set_stage_videos(*, actor: User, stage: Stage, videos: list[dict]) -> Stage:
    """Substitui a lista de vídeos; vale também com a edição publicada.

    Levanta NotAdminActor, EditionClosed, StageNotFound e ValidationError.
    """
    ensure_actor_is_admin(actor)
    edition = Edition.objects.select_for_update().get(pk=stage.edition_id)
    ensure_edition_not_closed(edition)
    try:
        stage = Stage.objects.select_for_update().get(pk=stage.pk, edition=edition)
    except Stage.DoesNotExist as error:
        raise StageNotFound() from error

    ensure_stage_videos_are_valid(videos)
    stage.videos = [dict(video) for video in videos]
    stage.save(update_fields=["videos", "updated_at"])
    return stage
