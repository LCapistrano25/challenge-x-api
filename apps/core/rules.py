"""Regras do catálogo global que consultam outras tabelas (#384).

O que uma edição encerrada referencia não muda por baixo dela: o histórico
mostra o que valia quando a edição aconteceu.
"""

from django.apps import apps
from django.core.exceptions import ValidationError

from apps.core.exceptions import CourseInUse, SdgInUse
from apps.editions.enums import EditionStatus

SDG_CONTENT_FIELDS = ("title", "description", "icon")


def ensure_sdg_content_editable(sdg) -> None:
    """ODS usada em edição encerrada não muda título, descrição nem ícone."""
    closed = EditionStatus.CLOSED
    if (
        sdg.edition_links.filter(edition__status=closed).exists()
        or sdg.challenges.filter(edition__status=closed).exists()
    ):
        raise SdgInUse()


def ensure_course_name_editable(course) -> None:
    """Curso com desafio em edição encerrada não muda de nome."""
    if course.challenges.filter(edition__status=EditionStatus.CLOSED).exists():
        raise CourseInUse()


# Para o clean() dos models: o Django admin não passa pelos casos de uso e só
# exibe ValidationError. Compara com o que está gravado para saber se mudou.


def ensure_sdg_change_allowed(sdg) -> None:
    stored = (
        apps.get_model("core", "Sdg")
        .objects.filter(pk=sdg.pk)
        .values(*SDG_CONTENT_FIELDS)
        .first()
    )
    if stored is None or all(stored[f] == getattr(sdg, f) for f in SDG_CONTENT_FIELDS):
        return
    try:
        ensure_sdg_content_editable(sdg)
    except SdgInUse as error:
        raise ValidationError(str(error)) from error


def ensure_course_rename_allowed(course) -> None:
    stored = (
        apps.get_model("core", "Course")
        .objects.filter(pk=course.pk)
        .values_list("name", flat=True)
        .first()
    )
    if stored is None or stored == course.name:
        return
    try:
        ensure_course_name_editable(course)
    except CourseInUse as error:
        raise ValidationError({"name": str(error)}) from error
