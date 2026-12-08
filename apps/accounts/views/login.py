from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.accounts.microsoft import fetch_identity
from apps.accounts.rules import (
    TERMS_VERSION,
    ensure_password_login_allowed,
    has_pending_terms,
    has_role_profile,
)
from apps.accounts.serializers import LoginSerializer, MicrosoftLoginSerializer
from apps.accounts.use_cases.authenticate_microsoft_user import (
    authenticate_microsoft_user,
)


class EmailRateThrottle(SimpleRateThrottle):
    """Limita tentativas por e-mail, não por IP: o campus sai por um IP só.

    A taxa fica em REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["login"].
    """

    scope = "login"

    def get_cache_key(self, request, view):
        # Roda antes do serializer: sem o corte em 254 (tamanho máximo de um
        # e-mail), um corpo de megabytes vira uma chave de megabytes no cache.
        email = str(request.data.get("email", "")).strip().lower()[:254]
        return (
            self.cache_format % {"scope": self.scope, "ident": email} if email else None
        )


def user_data(user):
    """Corpo do login e do /me: a sessão vai no cookie, não na resposta."""
    return {
        "user_id": user.pk,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        # profile_completed=false: o frontend leva ao autocadastro (RF19, RF36.1).
        "profile_completed": has_role_profile(user),
        "terms_version": TERMS_VERSION,
        # true: o frontend pede o aceite antes da área do perfil (#418).
        "terms_pending": has_pending_terms(user),
    }


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """Sessão com e-mail e senha para administrador e avaliador externo (RF01, RF41)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    # Contra força bruta na senha de uma conta.
    throttle_classes = [EmailRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            request,
            username=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        ensure_password_login_allowed(user)
        login(request, user)

        return Response(user_data(user))


@method_decorator(csrf_protect, name="dispatch")
class MicrosoftLoginView(APIView):
    """Sessão de aluno e professor com a conta Microsoft (RF18, RF36, P-42)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = MicrosoftLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Fora da transação do caso de uso: é uma chamada de rede.
        identity = fetch_identity(serializer.validated_data["code"])
        user = authenticate_microsoft_user(**identity)
        login(request, user)

        return Response(user_data(user))


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(user_data(request.user))


class CsrfView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"csrfToken": get_token(request)})
