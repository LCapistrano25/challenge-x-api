"""Regras do catálogo global que consultam outras tabelas (#384).

O que uma edição encerrada referencia não muda por baixo dela: o histórico
mostra o que valia quando a edição aconteceu.
"""

from apps.core.exceptions import CourseInUse, SdgInUse
from apps.editions.enums import EditionStatus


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
