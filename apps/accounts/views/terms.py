from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsStudent, IsTeacher
from apps.accounts.serializers import TermsAcceptanceSerializer
from apps.accounts.use_cases.accept_terms import accept_terms


class TermsAcceptanceView(APIView):
    """Aceite de quem já tem perfil; no primeiro acesso ele vai no cadastro (#418)."""

    permission_classes = [IsStudent | IsTeacher]

    def post(self, request):
        serializer = TermsAcceptanceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        accept_terms(
            actor=request.user,
            version=serializer.validated_data["accepted_terms_version"],
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
