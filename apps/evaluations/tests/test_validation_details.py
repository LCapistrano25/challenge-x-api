"""Formato de `details` nos erros de validação das avaliações (#359)."""

from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import ExternalReviewerFactory, UserFactory
from apps.editions.enums import EditionStatus
from apps.editions.factories import EditionReviewerFactory
from apps.evaluations.factories import (
    EvaluationFactory,
    FinalFormFactory,
    FinalQuestionFactory,
)
from apps.evaluations.models import FinalEvaluation, ScoreRectification
from apps.projects.factories import ProjectFactory
from apps.results.factories import ProjectResultFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def assert_details(response, details):
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == details


def test_banca_final_com_pergunta_inexistente():
    project = ProjectFactory()
    project.edition.status = EditionStatus.PUBLISHED
    project.edition.save()
    ProjectResultFactory(project=project, finalist=True)
    reviewer = ExternalReviewerFactory()
    EditionReviewerFactory(edition=project.edition, reviewer=reviewer)
    form = FinalFormFactory(edition=project.edition, published=True)
    FinalQuestionFactory(form=form, order=1, max_score=Decimal("10.00"))

    response = client_for(reviewer.user).put(
        f"/api/evaluator/finalists/{project.pk}/final-evaluation",
        {"status": "PENDING", "answers": [{"question_id": 999999, "value": "8.00"}]},
        format="json",
    )

    assert_details(response, {"answers": ["Pergunta inexistente."]})
    assert not FinalEvaluation.objects.exists()


def test_retificacao_de_criterio_nao_pontuado():
    evaluation = EvaluationFactory(finalized=True)

    response = client_for(UserFactory(role=UserRole.ADMIN)).post(
        f"/api/admin/evaluations/{evaluation.pk}/rectifications",
        {"stage_criterion_id": 999999, "new_points": "1.00", "reason": "Ajuste."},
        format="json",
    )

    assert_details(
        response,
        {"stage_criterion_id": ["O critério não foi pontuado nesta avaliação."]},
    )
    assert not ScoreRectification.objects.exists()
