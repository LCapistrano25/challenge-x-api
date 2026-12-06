from urllib.parse import urlsplit

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.editions.enums import EditionStatus
from apps.editions.exceptions import EditionNotInSetup
from apps.editions.models import (
    Category,
    Challenge,
    Criterion,
    Edition,
    EditionReviewer,
    Stage,
)
from apps.editions.regulation_files import open_regulation
from apps.editions.rules import publication_pending
from apps.editions.selectors import (
    get_edition_tiebreak,
    list_edition_categories,
    list_edition_challenges,
    list_edition_criteria,
    list_edition_reviewers,
    list_edition_sdgs,
    list_edition_stages,
    list_editions,
    list_stage_criteria,
    stages_with_submission_fields,
)
from apps.editions.serializers import (
    CategorySerializer,
    CategoryWriteSerializer,
    ChallengeFiltersSerializer,
    ChallengeSerializer,
    ChallengeWriteSerializer,
    CriterionSerializer,
    CriterionWriteSerializer,
    EditionCloseSerializer,
    EditionCreateSerializer,
    EditionPublishSerializer,
    EditionReviewerCreateSerializer,
    EditionReviewerSerializer,
    EditionReviewerUpdateSerializer,
    EditionSdgSerializer,
    EditionSdgsUpdateSerializer,
    EditionSerializer,
    EditionUpdateSerializer,
    StageCriteriaUpdateSerializer,
    StageCriterionSerializer,
    StageDeadlineExtensionSerializer,
    StageDeadlineExtensionWriteSerializer,
    StageSerializer,
    StageVideosUpdateSerializer,
    StageWriteSerializer,
    TiebreakSerializer,
    TiebreakWriteSerializer,
)
from apps.editions.use_cases.close_edition import close_edition
from apps.editions.use_cases.configure_stage_criteria import (
    configure_stage_criteria,
)
from apps.editions.use_cases.create_category import create_category
from apps.editions.use_cases.create_challenge import create_challenge
from apps.editions.use_cases.create_criterion import create_criterion
from apps.editions.use_cases.create_edition import create_edition
from apps.editions.use_cases.create_stage import create_stage
from apps.editions.use_cases.delete_category import delete_category
from apps.editions.use_cases.delete_criterion import delete_criterion
from apps.editions.use_cases.delete_edition import delete_edition
from apps.editions.use_cases.extend_stage_deadline import extend_stage_deadline
from apps.editions.use_cases.link_reviewer_to_edition import link_reviewer_to_edition
from apps.editions.use_cases.publish_regulation import publish_regulation
from apps.editions.use_cases.set_edition_sdgs import set_edition_sdgs
from apps.editions.use_cases.set_stage_videos import set_stage_videos
from apps.editions.use_cases.set_tiebreak_order import set_tiebreak_order
from apps.editions.use_cases.update_category import update_category
from apps.editions.use_cases.update_challenge import update_challenge
from apps.editions.use_cases.update_criterion import update_criterion
from apps.editions.use_cases.update_edition import update_edition
from apps.editions.use_cases.update_reviewer_scope import update_reviewer_scope
from apps.editions.use_cases.update_stage import update_stage


class EditionStagesView(APIView):
    """Lista e cadastra etapas da edição (UC07, RF07)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        return Response(
            StageSerializer(list_edition_stages(edition.pk), many=True).data
        )

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = StageWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        stage = create_stage(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        # Relê pelo selector: a ordem dos campos é a mesma da consulta.
        stage = stages_with_submission_fields().get(pk=stage.pk)
        return Response(StageSerializer(stage).data, status=status.HTTP_201_CREATED)


class StageDetailView(APIView):
    """Consulta ou atualiza uma etapa da edição (UC07, RF07)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, stage_id):
        stage = get_object_or_404(stages_with_submission_fields(), pk=stage_id)
        return Response(StageSerializer(stage).data)

    def patch(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        serializer = StageWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        stage = update_stage(
            actor=request.user, stage=stage, **serializer.validated_data
        )
        stage = stages_with_submission_fields().get(pk=stage.pk)
        return Response(StageSerializer(stage).data)


class StageVideosView(APIView):
    """Substitui os vídeos de orientação da etapa (RF07)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def put(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        serializer = StageVideosUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        stage = set_stage_videos(
            actor=request.user, stage=stage, **serializer.validated_data
        )
        stage = stages_with_submission_fields().get(pk=stage.pk)
        return Response(StageSerializer(stage).data)


class StageDeadlineExtensionView(APIView):
    """Adia o prazo de uma etapa publicada e lista os adiamentos (RF07, RF16)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        extensions = stage.stage_extensions.order_by("granted_at", "pk")
        return Response(StageDeadlineExtensionSerializer(extensions, many=True).data)

    def post(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        serializer = StageDeadlineExtensionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        extension = extend_stage_deadline(
            actor=request.user, stage=stage, **serializer.validated_data
        )
        return Response(
            StageDeadlineExtensionSerializer(extension).data,
            status=status.HTTP_201_CREATED,
        )


class StageCriteriaView(APIView):
    """Lista e define os critérios e pontuações da etapa (UC08, RF08)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        criteria = list_stage_criteria(stage.pk)
        return Response(StageCriterionSerializer(criteria, many=True).data)

    def put(self, request, stage_id):
        stage = get_object_or_404(Stage, pk=stage_id)
        serializer = StageCriteriaUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        criteria = configure_stage_criteria(
            actor=request.user, stage=stage, **serializer.validated_data
        )
        return Response(StageCriterionSerializer(criteria, many=True).data)


class EditionCriteriaView(APIView):
    """Lista e cadastra critérios de avaliação da edição (RF06)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        criteria = list_edition_criteria(edition.pk)
        return Response(CriterionSerializer(criteria, many=True).data)

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = CriterionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        criterion = create_criterion(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(
            CriterionSerializer(criterion).data, status=status.HTTP_201_CREATED
        )


class CriterionDetailView(APIView):
    """Atualiza ou exclui um critério de avaliação da edição (RF06)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def patch(self, request, criterion_id):
        criterion = get_object_or_404(Criterion, pk=criterion_id)
        serializer = CriterionWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        criterion = update_criterion(
            actor=request.user, criterion=criterion, **serializer.validated_data
        )
        return Response(CriterionSerializer(criterion).data)

    def delete(self, request, criterion_id):
        criterion = get_object_or_404(Criterion, pk=criterion_id)
        delete_criterion(actor=request.user, criterion=criterion)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EditionTiebreakView(APIView):
    """Consulta e troca a ordem de desempate da edição (RF06, Art. 24)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        return Response(TiebreakSerializer(get_edition_tiebreak(edition)).data)

    def put(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = TiebreakWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recalculated = set_tiebreak_order(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        data = TiebreakSerializer(get_edition_tiebreak(edition)).data
        return Response({**data, "ranking_recalculated": recalculated})


class EditionCategoriesView(APIView):
    """Lista e cadastra categorias da edição para administradores (RF49)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        categories = list_edition_categories(edition.pk)
        return Response(CategorySerializer(categories, many=True).data)

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = CategoryWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = create_category(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(
            CategorySerializer(category).data, status=status.HTTP_201_CREATED
        )


class CategoryDetailView(APIView):
    """Atualiza ou exclui uma categoria da edição (RF49)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def patch(self, request, category_id):
        category = get_object_or_404(Category, pk=category_id)
        serializer = CategoryWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        category = update_category(
            actor=request.user, category=category, **serializer.validated_data
        )
        return Response(CategorySerializer(category).data)

    def delete(self, request, category_id):
        category = get_object_or_404(Category, pk=category_id)
        delete_category(actor=request.user, category=category)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EditionChallengesView(APIView):
    """Lista e cadastra os desafios de uma edição (RF05)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        filters = ChallengeFiltersSerializer(data=request.query_params.dict())
        filters.is_valid(raise_exception=True)
        challenges = list_edition_challenges(
            edition_id=edition.pk, **filters.validated_data
        )
        return Response(ChallengeSerializer(challenges, many=True).data)

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = ChallengeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge = create_challenge(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(
            ChallengeSerializer(challenge).data, status=status.HTTP_201_CREATED
        )


class ChallengeDetailView(APIView):
    """Atualiza um desafio da edição (RF05)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def patch(self, request, challenge_id):
        challenge = get_object_or_404(Challenge, pk=challenge_id)
        serializer = ChallengeWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        challenge = update_challenge(
            actor=request.user, challenge=challenge, **serializer.validated_data
        )
        return Response(ChallengeSerializer(challenge).data)


class EditionReviewView(APIView):
    """Avaliadores externos da edição: listar e vincular (RF11)."""

    permission_classes = [IsAdmin]

    def get(self, request, edition_id):
        get_object_or_404(Edition, pk=edition_id)
        reviewers = list_edition_reviewers(edition_id)
        return Response(EditionReviewerSerializer(reviewers, many=True).data)

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = EditionReviewerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = link_reviewer_to_edition(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(
            EditionReviewerSerializer(link).data, status=status.HTTP_201_CREATED
        )


class EditionReviewDetailView(APIView):
    """Abrangência de um avaliador na edição (RF11)."""

    permission_classes = [IsAdmin]

    def patch(self, request, edition_id, evaluator_id):
        link = get_object_or_404(
            EditionReviewer, edition_id=edition_id, reviewer_id=evaluator_id
        )
        serializer = EditionReviewerUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = update_reviewer_scope(
            actor=request.user, link=link, **serializer.validated_data
        )
        return Response(EditionReviewerSerializer(link).data)


class EditionSdgsView(APIView):
    """Lista e define as ODS habilitadas na edição (RF04)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        return Response(
            EditionSdgSerializer(list_edition_sdgs(edition.pk), many=True).data
        )

    def put(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = EditionSdgsUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sdgs = set_edition_sdgs(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(EditionSdgSerializer(sdgs, many=True).data)


class EditionListView(generics.ListAPIView):
    """GET lista as edições (array simples); POST cadastra uma edição (RF47)."""

    permission_classes = [IsAdmin]
    # O contrato só declara application/json nas entradas.
    parser_classes = [JSONParser]
    serializer_class = EditionSerializer
    pagination_class = None

    def get_queryset(self):
        return list_editions()

    def post(self, request):
        serializer = EditionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        edition = create_edition(
            actor=request.user,
            year=data["year"],
            semester=data["semester"],
            name=data.get("name") or "",
        )
        return Response(EditionSerializer(edition).data, status=status.HTTP_201_CREATED)


class EditionDetailView(generics.RetrieveAPIView):
    """GET consulta, PATCH atualiza nome e limites e DELETE exclui edição em SETUP."""

    permission_classes = [IsAdmin]
    # O contrato só declara application/json nas entradas.
    parser_classes = [JSONParser]
    serializer_class = EditionSerializer
    queryset = Edition.objects.all()
    lookup_url_kwarg = "edition_id"

    def delete(self, request, *args, **kwargs):
        delete_edition(actor=request.user, edition=self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    def patch(self, request, *args, **kwargs):
        edition = self.get_object()
        serializer = EditionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        edition = update_edition(
            actor=request.user, edition=edition, **serializer.validated_data
        )
        return Response(EditionSerializer(edition).data)


class EditionPublishView(APIView):
    permission_classes = [IsAdmin]
    parser_classes = [MultiPartParser]

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        serializer = EditionPublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        edition = publish_regulation(
            actor=request.user,
            edition=edition,
            public_origin=request.build_absolute_uri("/").rstrip("/"),
            **serializer.validated_data,
        )
        return Response(EditionSerializer(edition).data)


class EditionPublicationReadinessView(APIView):
    """GET diz o que falta para publicar, sem tentar publicar (#352)."""

    permission_classes = [IsAdmin]

    def get(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        if edition.status != EditionStatus.SETUP:
            raise EditionNotInSetup()
        pending = publication_pending(edition)
        return Response({"ready": not pending, "pending": pending})


class EditionCloseView(APIView):
    """POST encerra a edição de forma irreversível (RF47, P-45)."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser]

    def post(self, request, edition_id):
        edition = get_object_or_404(Edition, pk=edition_id)
        EditionCloseSerializer(data=request.data).is_valid(raise_exception=True)
        edition = close_edition(actor=request.user, edition=edition)
        return Response(EditionSerializer(edition).data)


class EditionRegulationView(APIView):
    permission_classes = [AllowAny]
    renderer_classes = [JSONRenderer]

    def perform_content_negotiation(self, request, force=False):
        # FileResponse entrega o PDF; o renderer formata só os erros em JSON.
        renderer = self.get_renderers()[0]
        return renderer, renderer.media_type

    def get(self, request, edition_id, token):
        edition = get_object_or_404(
            Edition,
            pk=edition_id,
            status__in=[EditionStatus.PUBLISHED, EditionStatus.CLOSED],
        )
        if urlsplit(edition.regulation_url).path != request.path:
            raise Http404
        try:
            file = open_regulation(f"{edition.pk}/{token.hex}.pdf")
        except FileNotFoundError as error:
            raise Http404 from error
        response = FileResponse(
            file,
            as_attachment=True,
            filename="edital.pdf",
            content_type="application/pdf",
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response
