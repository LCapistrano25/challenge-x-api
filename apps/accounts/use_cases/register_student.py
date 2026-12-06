"""UC21 — Realizar autocadastro. RF19. Regras: RN02 do Admin (domínios), RN10."""

from django.db import IntegrityError, transaction

from apps.accounts.enums import UserRole
from apps.accounts.exceptions import (
    NotStudentActor,
    RegistrationNumberTaken,
    RegistrationRejected,
    StudentProfileExists,
)
from apps.accounts.models import Student, User
from apps.accounts.rules import ensure_institutional_domain, ensure_term_within_course
from apps.accounts.use_cases.accept_terms import accept_terms
from apps.core.models import Course


@transaction.atomic
def register_student(
    *,
    actor: User,
    registration_number: str,
    course_id: int,
    term: int,
    accepted_terms_version: str,
) -> Student:
    """Conclui o autocadastro do aluno autenticado (UC21, RF19).

    Levanta NotStudentActor, InvalidEmailDomain, DomainRoleMismatch,
    StudentProfileExists, RegistrationRejected (curso inválido),
    ValidationError (período fora do curso ou versão dos termos diferente da
    atual) ou RegistrationNumberTaken.
    """
    if actor.role != UserRole.STUDENT:
        raise NotStudentActor()
    ensure_institutional_domain(actor.email, UserRole.STUDENT)
    if Student.objects.filter(user=actor).exists():
        raise StudentProfileExists()

    course = Course.objects.filter(pk=course_id, active=True).first()
    if course is None:
        raise RegistrationRejected("Curso inválido.")
    ensure_term_within_course(course, term)

    if Student.objects.filter(registration_number=registration_number).exists():
        raise RegistrationNumberTaken()
    try:
        student = Student.objects.create(
            user=actor,
            registration_number=registration_number,
            course=course,
            term=term,
        )
    except IntegrityError:
        # Dois cadastros simultâneos passam pela checagem acima; o banco desempata.
        raise RegistrationNumberTaken() from None
    accept_terms(actor=actor, version=accepted_terms_version)
    return student
