from http import HTTPStatus

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.models import Student, User
from apps.core.exceptions import BusinessRuleViolation
from apps.notifications.models import NotificationType
from apps.notifications.services import create_notification
from apps.projects.exceptions import NotTeamLeader
from apps.teams.enums import InvitationStatus, MemberRole, TeamStatus
from apps.teams.models import Invitation, Team, TeamMember
from apps.teams.rules import is_formation_open_for_team


class InvitationRejected(BusinessRuleViolation):
    """O convite não pôde ser enviado por uma regra de negócio."""


class InvitedStudentNotFound(InvitationRejected):
    """Convidado inexistente, inativo ou sem e-mail confirmado: 404 (#231)."""

    code = "not_found"
    http_status = HTTPStatus.NOT_FOUND


@transaction.atomic
def invite_member(
    *,
    actor: User,
    team_id: int,
    student_id: int | None = None,
    email: str | None = None,
    message: str = "",
) -> Invitation:
    """Envia um convite do líder para um estudante."""
    if actor.role != UserRole.STUDENT:
        raise InvitationRejected("Somente alunos podem enviar convites.")

    student_actor = Student.objects.filter(user=actor).first()
    if student_actor is None:
        raise InvitationRejected("O perfil de aluno não foi encontrado.")

    team = Team.objects.select_for_update().filter(pk=team_id).first()
    if team is None:
        raise InvitationRejected("Equipe não encontrada.")

    is_leader = TeamMember.objects.filter(
        team=team,
        student=student_actor,
        role=MemberRole.LEADER,
        active=True,
    ).exists()

    if not is_leader:
        raise NotTeamLeader("Somente o líder ativo da equipe pode enviar convites.")

    now = timezone.now()

    formation_open = is_formation_open_for_team(team, now)

    if not formation_open:
        raise InvitationRejected(
            "Não existe prazo de formação aberto para esta equipe."
        )

    if team.status != TeamStatus.ACTIVE:
        raise InvitationRejected("Equipes desclassificadas não podem enviar convites.")

    current_members = TeamMember.objects.filter(
        team=team,
        active=True,
    ).count()

    if current_members >= team.edition.max_members:
        raise InvitationRejected("A equipe já atingiu o limite máximo de integrantes.")

    if student_id is not None and email is not None:
        raise InvitationRejected("Informe apenas o ID ou o e-mail do estudante.")

    if student_id is not None:
        invited_student = (
            Student.objects.select_related("user").filter(pk=student_id).first()
        )
    elif email is not None:
        invited_student = (
            Student.objects.select_related("user")
            .filter(user__email__iexact=email.strip())
            .first()
        )
    else:
        raise InvitationRejected("Informe o ID ou o e-mail do estudante.")

    if invited_student is None:
        raise InvitedStudentNotFound("Estudante não encontrado.")

    if (
        invited_student.user.role != UserRole.STUDENT
        or not invited_student.user.is_active
        or not invited_student.user.email_confirmed
    ):
        raise InvitedStudentNotFound(
            "O estudante não possui cadastro ativo e confirmado."
        )

    already_in_team = TeamMember.objects.filter(
        edition=team.edition,
        student=invited_student,
        active=True,
    ).exists()

    if already_in_team:
        raise InvitationRejected(
            "O estudante já participa de uma equipe ativa nesta edição."
        )

    pending_invitation = Invitation.objects.filter(
        team=team,
        student=invited_student,
        status=InvitationStatus.PENDING,
    ).exists()

    if pending_invitation:
        raise InvitationRejected(
            "Já existe um convite pendente para este estudante nesta equipe."
        )

    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                team=team,
                student=invited_student,
                message=message.strip(),
            )
    except IntegrityError as error:
        raise InvitationRejected(
            "Não foi possível enviar o convite. "
            "Verifique se já existe um convite pendente."
        ) from error
    create_notification(
        user=invited_student.user,
        notification_type=NotificationType.TEAM,
        title="Novo convite para equipe",
        message=f"Você recebeu um convite para participar da equipe {team.name}.",
        link=f"/convites/{invitation.id}",
    )
    return invitation
