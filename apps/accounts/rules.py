import re

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError

from apps.accounts.enums import UserRole
from apps.accounts.exceptions import (
    DomainRoleMismatch,
    InvalidCredentials,
    InvalidEmailDomain,
    NotAdminActor,
    ReviewerNotInCurrentEdition,
)

# Os models importam estas regras; por isso elas pegam os models pelo registro
# do Django (como a FK por string), sem import que fecharia o ciclo.

# Perfil (related_name no User) que cada papel exige; ADMIN não tem perfil.
PROFILE_BY_ROLE = {
    UserRole.STUDENT: "student",
    UserRole.TEACHER: "teacher",
    UserRole.EXTERNAL_REVIEWER: "external_reviewer",
}

# Aluno e professor entram pela Microsoft (RF18, RF36).
PASSWORD_ROLES = {UserRole.ADMIN, UserRole.EXTERNAL_REVIEWER}
MICROSOFT_ROLES = {UserRole.STUDENT, UserRole.TEACHER}

# Uma versão cobre os Termos de uso e a Política de privacidade: mude com o texto.
TERMS_VERSION = "1"


def ensure_institutional_domain(email: str, role: str) -> None:
    """Exige domínio ativo associado ao perfil informado (RF02, RN02 do Admin)."""
    email = email.strip().lower()

    if "@" not in email:
        raise InvalidEmailDomain("E-mail inválido.")

    domain_name = email.rsplit("@", 1)[1]
    domains = apps.get_model("accounts", "EmailDomain").objects

    try:
        domain = domains.get(name__iexact=domain_name, active=True)
    except domains.model.DoesNotExist:
        raise InvalidEmailDomain("E-mail fora dos domínios autorizados.") from None

    if domain.role != role:
        raise DomainRoleMismatch("Perfil não autorizado para este domínio.")


def ensure_microsoft_domain(email: str) -> str:
    """Devolve o papel do domínio institucional, só de aluno ou professor (RN02).

    Domínio desconhecido, inativo ou de outro papel sai como DomainRoleMismatch.
    """
    domain_name = email.rsplit("@", 1)[-1].lower()
    domains = apps.get_model("accounts", "EmailDomain").objects
    role = (
        domains.filter(name__iexact=domain_name, active=True)
        .values_list("role", flat=True)
        .first()
    )
    if role not in MICROSOFT_ROLES:
        raise DomainRoleMismatch()
    return role


def has_role_profile(user) -> bool:
    """O papel do usuário vem acompanhado do perfil que ele exige."""
    profile = PROFILE_BY_ROLE.get(user.role)
    return profile is None or hasattr(user, profile)


def ensure_current_terms(version: str) -> None:
    """Recusa o aceite de uma versão dos termos diferente da atual (#418)."""
    if version != TERMS_VERSION:
        raise ValidationError(
            {
                "accepted_terms_version": "Os termos mudaram. Recarregue a página "
                "e aceite a versão atual."
            }
        )


def has_pending_terms(user) -> bool:
    """Aluno ou professor com perfil e sem aceite da versão atual (#418)."""
    if user.role not in MICROSOFT_ROLES or not has_role_profile(user):
        return False
    return not user.terms_acceptances.filter(version=TERMS_VERSION).exists()


def ensure_term_within_course(course, term: int) -> None:
    """Exige o período entre 1 e a quantidade de períodos do curso (RN10)."""
    if not 1 <= term <= course.term_count:
        raise ValidationError(
            {"term": f"O período deve estar entre 1 e {course.term_count}."}
        )


def ensure_role_change_allowed(user) -> None:
    """Impede trocar o papel de quem já tem perfil: o perfil antigo ficaria órfão."""
    users = apps.get_model("accounts", "User").objects
    current_role = users.filter(pk=user.pk).values_list("role", flat=True).first()
    if current_role in (None, user.role):
        return
    if any(hasattr(user, profile) for profile in PROFILE_BY_ROLE.values()):
        raise ValidationError(
            {"role": "O usuário já tem perfil; o papel não pode ser trocado."}
        )


def ensure_course_change_allowed(student, course_id: int) -> None:
    """Aluno em equipe ativa de edição não encerrada não troca de curso (#322, S8).

    O desafio da equipe poderia ficar sem representante do curso sem ser
    invalidado. O Django admin não chama esta regra: é a saída para cadastro
    errado.
    """
    if course_id == student.course_id:
        return
    # teams fica acima de accounts: lê pelo registro, sem importar o app.
    members = apps.get_model("teams", "TeamMember").objects
    in_team = (
        members.filter(student=student, active=True, team__status="ACTIVE")
        .exclude(team__edition__status="CLOSED")
        .exists()
    )
    if in_team:
        raise ValidationError(
            {
                "course_id": "O aluno está numa equipe ativa da edição; remova-o "
                "da equipe ou corrija o curso pelo Django admin."
            }
        )


def ensure_reviewer_in_current_edition(user) -> None:
    """Exige o avaliador externo vinculado à edição vigente, não encerrada (RF41).

    Edição vigente é a publicada (P-41): EditionStatus.PUBLISHED.
    """
    # editions fica acima de accounts: lê pelo registro, sem importar o app.
    links = apps.get_model("editions", "EditionReviewer").objects
    if not links.filter(reviewer__user=user, edition__status="PUBLISHED").exists():
        raise ReviewerNotInCurrentEdition()


def ensure_password_login_allowed(user) -> None:
    """Só administrador e avaliador entram com senha (RF01, RF41).

    user é o resultado do authenticate(): None para credencial errada ou conta
    inativa. Todo motivo sai como o mesmo InvalidCredentials, sem revelar qual.
    """
    allowed = PASSWORD_ROLES
    if settings.ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES:  # só homologação (base.py)
        allowed = PASSWORD_ROLES | MICROSOFT_ROLES
    if user is None or user.role not in allowed:
        raise InvalidCredentials()
    if user.role == UserRole.EXTERNAL_REVIEWER:
        ensure_reviewer_in_current_edition(user)


def ensure_actor_is_admin(actor) -> None:
    """Exige que quem age seja administrador (RF11, RF47, RF48)."""
    if actor is None or actor.role != UserRole.ADMIN:
        raise NotAdminActor()


DOMAIN_NAME_PATTERN = re.compile(
    r"^(?=.{1,100}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$"
)


def normalize_email_domain(name: str) -> str:
    """Normaliza o domínio de e-mail para minúsculas sem espaços."""
    return name.strip().lower()


def ensure_valid_email_domain_name(name: str) -> str:
    """Valida e normaliza o formato do domínio institucional (RF02, RN02)."""
    normalized = normalize_email_domain(name)
    if not DOMAIN_NAME_PATTERN.match(normalized):
        raise ValidationError({"name": "Domínio de e-mail inválido."})
    return normalized


def ensure_email_domain_role_allowed(role: str) -> None:
    """Restringe domínios institucionais aos perfis que entram via Microsoft (RN02)."""
    if role not in MICROSOFT_ROLES:
        raise ValidationError(
            {
                "role": (
                    "Apenas os perfis de acadêmico e professor podem ser "
                    "associados a domínios institucionais."
                )
            }
        )
