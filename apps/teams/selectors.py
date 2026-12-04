from django.db.models import QuerySet

from apps.accounts.enums import UserRole
from apps.accounts.models import Student
from apps.teams.enums import InvitationStatus
from apps.teams.models import Invitation, TeamMember


def list_invitable_students(
    *, edition, search: str, team=None, exclude_student=None
) -> QuerySet[Student]:
    """Alunos que podem ser convidados na edição, por parte do nome (RF22, #232).

    Mesmas regras do convite (invite_member): aluno ativo, com e-mail confirmado
    e sem equipe ativa na edição. Com a equipe, sai quem já tem convite pendente
    dela; antes de a equipe existir (#399), sai só o próprio aluno que busca.
    Sem restrição por curso.
    """
    students = (
        Student.objects.filter(
            user__role=UserRole.STUDENT,
            user__is_active=True,
            user__email_confirmed=True,
            user__name__icontains=search,
        )
        # Subconsultas: exclude com duas condições numa relação de muitos não
        # exige que as duas valham para o mesmo vínculo.
        .exclude(
            pk__in=TeamMember.objects.filter(edition=edition, active=True).values(
                "student_id"
            )
        )
        .select_related("user", "course")
        .order_by("user__name", "pk")
    )
    if team is not None:
        students = students.exclude(
            pk__in=Invitation.objects.filter(
                team=team, status=InvitationStatus.PENDING
            ).values("student_id")
        )
    if exclude_student is not None:
        students = students.exclude(pk=exclude_student.pk)
    return students
