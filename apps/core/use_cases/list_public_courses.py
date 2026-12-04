from typing import Any

from apps.core.models import Course


def list_public_courses() -> list[dict[str, Any]]:
    """
    Lista os cursos para o público geral.
    Regra: Retorna APENAS os cursos marcados como ativos.
    """
    # term_count: o autocadastro limita os períodos ao curso (RN10, #368).
    return list(Course.objects.filter(active=True).values("id", "name", "term_count"))
