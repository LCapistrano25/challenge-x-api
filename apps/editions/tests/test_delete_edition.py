from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.factories import SdgFactory
from apps.core.models import Course, Sdg
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    CategoryFactory,
    ChallengeFactory,
    CriterionFactory,
    EditionFactory,
    EditionReviewerFactory,
    EditionSdgFactory,
    StageCriterionFactory,
    StageFactory,
)
from apps.editions.models import (
    Category,
    Challenge,
    Criterion,
    Edition,
    EditionReviewer,
    EditionSdg,
    Stage,
)
from apps.evaluations.factories import FinalFormFactory, FinalQuestionFactory
from apps.evaluations.models import FinalForm
from apps.teams.factories import TeamFactory

pytestmark = pytest.mark.django_db


def delete(edition_id, role=UserRole.ADMIN):
    client = APIClient()
    client.force_authenticate(UserFactory(role=role))
    return client.delete(f"/api/admin/editions/{edition_id}")


def configured_edition():
    """Edição em configuração com toda a configuração preenchida."""
    edition = EditionFactory()
    EditionSdgFactory(edition=edition, sdg=SdgFactory())
    CategoryFactory(edition=edition)
    ChallengeFactory(edition=edition)
    criterion = CriterionFactory(edition=edition)
    stage = StageFactory(edition=edition, max_score=Decimal("10"))
    StageCriterionFactory(stage=stage, criterion=criterion)
    EditionReviewerFactory(edition=edition)
    FinalQuestionFactory(form=FinalFormFactory(edition=edition))
    return edition


def test_exclui_edicao_em_configuracao_com_a_configuracao(db):
    edition = configured_edition()
    courses, sdgs = Course.objects.count(), Sdg.objects.count()

    response = delete(edition.pk)

    assert response.status_code == 204
    assert not Edition.objects.filter(pk=edition.pk).exists()
    assert not EditionSdg.objects.filter(edition_id=edition.pk).exists()
    assert not Category.objects.filter(edition_id=edition.pk).exists()
    assert not Challenge.objects.filter(edition_id=edition.pk).exists()
    assert not Stage.objects.filter(edition_id=edition.pk).exists()
    assert not Criterion.objects.filter(edition_id=edition.pk).exists()
    assert not EditionReviewer.objects.filter(edition_id=edition.pk).exists()
    assert not FinalForm.objects.filter(edition_id=edition.pk).exists()
    assert (Course.objects.count(), Sdg.objects.count()) == (courses, sdgs)


@pytest.mark.parametrize("status", [EditionStatus.PUBLISHED, EditionStatus.CLOSED])
def test_nao_exclui_fora_de_configuracao(status):
    edition = EditionFactory(status=status)

    response = delete(edition.pk)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "edition_not_in_setup"
    assert Edition.objects.filter(pk=edition.pk).exists()


def test_nao_exclui_com_dado_de_uso_e_desfaz_tudo():
    edition = configured_edition()
    TeamFactory(edition=edition)

    response = delete(edition.pk)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "edition_in_use"
    assert Edition.objects.filter(pk=edition.pk).exists()
    assert Challenge.objects.filter(edition_id=edition.pk).exists()
    assert Stage.objects.filter(edition_id=edition.pk).exists()
    assert FinalForm.objects.filter(edition_id=edition.pk).exists()


@pytest.mark.parametrize("role", [UserRole.STUDENT, UserRole.TEACHER])
def test_exclusao_exige_admin(role):
    edition = EditionFactory()

    assert delete(edition.pk, role).status_code == 403
    assert Edition.objects.filter(pk=edition.pk).exists()


def test_exclusao_exige_login():
    edition = EditionFactory()

    assert APIClient().delete(f"/api/admin/editions/{edition.pk}").status_code == 401


def test_exclusao_de_edicao_inexistente_e_404():
    assert delete(999999).status_code == 404


def test_ano_e_semestre_ficam_livres_depois_de_excluir():
    edition = EditionFactory()
    year, semester = edition.year, edition.semester

    delete(edition.pk)

    assert not Edition.objects.filter(year=year, semester=semester).exists()
    EditionFactory(year=year, semester=semester)
