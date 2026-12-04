from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.enums import UserRole
from apps.accounts.models import Student, User
from apps.core.exceptions import BusinessRuleViolation
from apps.teams.enums import TeamStatus
from apps.teams.exceptions import (
    MemberNoteNotFound,
    MemberNotePermissionDenied,
)
from apps.teams.models import MemberNote, Team, TeamMember


@transaction.atomic
def add_member_note(
    *,
    actor: User,
    team_id: int,
    member_id: int,
    text: str,
) -> MemberNote:
    """Registra a observação de um integrante ativo sobre um colega da equipe."""

    if actor.role != UserRole.STUDENT:
        raise MemberNotePermissionDenied(
            "Somente acadêmicos podem registrar observações."
        )

    author = Student.objects.filter(user=actor).first()

    if author is None:
        raise MemberNoteNotFound("O perfil de acadêmico não foi encontrado.")

    team = Team.objects.select_for_update().filter(pk=team_id).first()

    if team is None:
        raise MemberNoteNotFound("Equipe não encontrada.")

    member = (
        TeamMember.objects.select_related("student")
        .filter(
            pk=member_id,
            team=team,
            active=True,
        )
        .first()
    )

    if member is None:
        raise MemberNoteNotFound(
            "O vínculo informado não é de um integrante ativo desta equipe."
        )

    if team.status != TeamStatus.ACTIVE:
        raise BusinessRuleViolation(
            "Não é possível registrar observações em uma equipe inativa."
        )

    # Qualquer integrante ativo observa os colegas; o texto só chega a professor
    # e admin (RF33, #399).
    is_active_member = TeamMember.objects.filter(
        team=team, student=author, active=True
    ).exists()

    if not is_active_member:
        raise MemberNotePermissionDenied(
            "Somente integrantes ativos da equipe podem registrar observações."
        )

    if member.student_id == author.pk:
        raise ValidationError("Não é possível registrar observação sobre si mesmo.")

    if not text or not text.strip():
        raise ValidationError("O texto da observação é obrigatório.")

    return MemberNote.objects.create(
        member=member,
        author=author,
        text=text.strip(),
    )
