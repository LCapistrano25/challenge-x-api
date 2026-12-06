"""Aluno edita o próprio texto de apresentação (item 8 de perfil e equipes)."""

from django.db import transaction

from apps.accounts.models import Student, User


@transaction.atomic
def update_my_profile(*, actor: User, about: str) -> Student:
    """Grava o texto aparado; só espaços ou quebras de linha viram vazio."""
    student = Student.objects.select_for_update().get(pk=actor.pk)
    student.about = about.strip()
    student.save(update_fields=["about", "updated_at"])
    return student
