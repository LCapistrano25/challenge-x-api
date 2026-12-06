from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.editions.enums import EditionStatus, FieldKind
from apps.editions.factories import EditionFactory
from apps.editions.models import Edition
from apps.evaluations.enums import ScoreStatus
from apps.evaluations.models import Evaluation, ProjectEvaluator, StageScore
from apps.projects.models import SubmissionItem
from apps.projects.rules import ensure_canvas_content, ensure_swot_content
from apps.results.models import ProjectResult
from apps.teams.enums import MemberRole, RequestStatus, TeamSituation, TeamStatus
from apps.teams.models import LeadershipRequest, Team, TeamMember

pytestmark = pytest.mark.django_db


def rodar(**opcoes):
    saida = StringIO()
    call_command(
        "seed_homologacao",
        password="Senha!2026",
        students_per_course=10,
        stdout=saida,
        **opcoes,
    )
    return saida.getvalue()


def test_monta_o_banco_de_homologacao(settings):
    # Um teste só: a carga leva uns 20 s, então todas as conferências rodam juntas.
    settings.DEBUG = True
    saida = rodar()

    status = list(Edition.objects.order_by("year", "semester").values_list("status"))
    assert status == [
        (EditionStatus.CLOSED,),
        (EditionStatus.CLOSED,),
        (EditionStatus.PUBLISHED,),
        (EditionStatus.SETUP,),
    ]

    for edition in Edition.objects.filter(status=EditionStatus.CLOSED):
        results = ProjectResult.objects.filter(project__edition=edition)
        assert results.filter(approved_at__isnull=False).exists()
        assert results.filter(award=1).exists()

    # Quem avaliou está atribuído ao projeto: só o sorteado avalia.
    assigned = set(
        ProjectEvaluator.objects.filter(removed_at__isnull=True).values_list(
            "project_id", "teacher_id"
        )
    )
    evaluated = set(Evaluation.objects.values_list("project_id", "teacher_id"))
    assert evaluated and evaluated <= assigned

    edition = Edition.objects.get(status=EditionStatus.PUBLISHED)
    teams = Team.objects.filter(edition=edition)
    assert teams.filter(status=TeamStatus.DISQUALIFIED).exists()
    assert teams.filter(status=TeamStatus.DISBANDED).exists()
    assert teams.filter(situation=TeamSituation.INCOMPLETE).exists()
    scores = set(
        StageScore.objects.filter(project__edition=edition).values_list(
            "status", flat=True
        )
    )
    assert scores == {
        ScoreStatus.PENDING,
        ScoreStatus.DEFINITIVE,
        ScoreStatus.ZERO_NO_SUBMISSION,
    }

    # RF28: pedido pendente só em equipe sem líder ativo, a mesma conferência
    # de request_leadership.
    pendentes = LeadershipRequest.objects.filter(
        team__edition=edition, status=RequestStatus.PENDING
    )
    assert pendentes.exists()
    for pedido in pendentes:
        assert not TeamMember.objects.filter(
            team=pedido.team,
            role=MemberRole.LEADER,
            active=True,
            student__user__is_active=True,
        ).exists()

    # Canvas e SWOT válidos para a regra de entrega e variados entre projetos.
    for kind, ensure in (
        (FieldKind.CANVAS, ensure_canvas_content),
        (FieldKind.SWOT, ensure_swot_content),
    ):
        contents = list(
            SubmissionItem.objects.filter(kind=kind).values_list("content", flat=True)
        )
        assert contents
        for content in contents:
            ensure(content)
        assert len({str(c) for c in contents}) > len(contents) // 2

    assert "admin@desafiox.local" in saida
    assert "Aluno sem equipe com convite pendente" in saida


def test_recusa_banco_que_ja_tem_edicao(settings):
    settings.DEBUG = True
    EditionFactory()
    with pytest.raises(CommandError, match="já tem edição"):
        rodar()


def test_recusa_fora_de_desenvolvimento_e_homologacao(settings):
    settings.DEBUG = False
    settings.ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES = False
    with pytest.raises(CommandError, match="só roda"):
        rodar()
