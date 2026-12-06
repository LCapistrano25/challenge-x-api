"""Aceite dos Termos de uso e da Política de privacidade. RF19, RF36.1 (#418)."""

from django.db import transaction

from apps.accounts.models import TermsAcceptance, User
from apps.accounts.rules import ensure_current_terms


@transaction.atomic
def accept_terms(*, actor: User, version: str) -> TermsAcceptance:
    """Grava o aceite da versão atual; repetir devolve o registro que já existe.

    Levanta ValidationError se a versão enviada não for a atual.
    """
    ensure_current_terms(version)
    acceptance, _ = TermsAcceptance.objects.get_or_create(user=actor, version=version)
    return acceptance
