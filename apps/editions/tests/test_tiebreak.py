"""Desempate ajustável até a homologação (RF06, RF15, Art. 24)."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.core.factories import CourseFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.editions.factories import (
    ChallengeFactory,
    CriterionFactory,
    EditionFactory,
    StageCriterionFactory,
    StageFactory,
)
from apps.editions.models import Criterion, TiebreakChange
from apps.evaluations.factories import (
    EvaluationFactory,
    EvaluationItemFactory,
    StageScoreFactory,
)
from apps.projects.factories import ProjectFactory
from apps.results.models import ProjectResult
from apps.results.use_cases.calculate_results import calculate_results
from apps.results.use_cases.compute_awards import compute_awards
from apps.teams.factories import TeamFactory

pytestmark = pytest.mark.django_db


def url(edition):
    return f"/api/admin/editions/{edition.pk}/tiebreak"


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


@pytest.fixture
def edition():
    return EditionFactory(status=EditionStatus.PUBLISHED)


@pytest.fixture
def criteria(edition):
    return [
        CriterionFactory(edition=edition, name="A", tiebreak_order=1),
        CriterionFactory(edition=edition, name="B", tiebreak_order=2),
        CriterionFactory(edition=edition, name="C"),
    ]


def put(admin, edition, ids):
    return client_for(admin).put(url(edition), {"criterion_ids": ids}, format="json")


def orders(edition):
    return dict(
        Criterion.objects.filter(edition=edition).values_list("name", "tiebreak_order")
    )


def test_troca_posicoes_mesmo_com_avaliacoes_em_edicao_publicada(
    admin, edition, criteria
):
    a, b, c = criteria
    stage = StageFactory(edition=edition)
    link = StageCriterionFactory(stage=stage, criterion=a)
    EvaluationItemFactory(
        evaluation=EvaluationFactory(
            project=ProjectFactory(team__edition=edition), stage=stage, finalized=True
        ),
        stage_criterion=link,
    )

    response = put(admin, edition, [b.pk, a.pk])

    assert response.status_code == 200, response.json()
    assert orders(edition) == {"B": 1, "A": 2, "C": None}
    data = response.json()
    assert mismatches(data, schema("TiebreakResult")) == []
    assert data["ranking_recalculated"] is False
    assert [(x["name"], x["tiebreak_order"]) for x in data["criteria"]] == [
        ("B", 1),
        ("A", 2),
        ("C", None),
    ]
    [change] = data["history"]
    assert change["changed_by"] == {"user_id": admin.pk, "name": admin.name}
    assert [x["name"] for x in change["previous"]] == ["A", "B"]
    assert [x["name"] for x in change["current"]] == ["B", "A"]


def test_fora_da_lista_fica_sem_ordem_e_lista_vazia_limpa(admin, edition, criteria):
    a, b, c = criteria

    assert put(admin, edition, [c.pk]).status_code == 200
    assert orders(edition) == {"A": None, "B": None, "C": 1}
    assert put(admin, edition, []).status_code == 200
    assert orders(edition) == {"A": None, "B": None, "C": None}
    assert TiebreakChange.objects.count() == 2


def test_sem_mudanca_nao_grava_historico(admin, edition, criteria):
    a, b, _ = criteria

    response = put(admin, edition, [a.pk, b.pk])

    assert response.status_code == 200
    assert response.json()["history"] == []
    assert not TiebreakChange.objects.exists()


def test_historico_vem_do_mais_novo_para_o_mais_antigo(admin, edition, criteria):
    a, b, _ = criteria
    put(admin, edition, [b.pk])
    put(admin, edition, [a.pk])

    data = client_for(admin).get(url(edition)).json()

    assert mismatches(data, schema("Tiebreak")) == []
    assert "ranking_recalculated" not in data
    assert [h["current"][0]["name"] for h in data["history"]] == ["A", "B"]


@pytest.mark.parametrize("invalid", ["repeated", "other_edition", "missing"])
def test_lista_invalida_e_400(admin, edition, criteria, invalid):
    a = criteria[0]
    ids = {
        "repeated": [a.pk, a.pk],
        "other_edition": [CriterionFactory().pk],
        "missing": [999999],
    }[invalid]

    response = put(admin, edition, ids)

    assert response.status_code == 400
    assert "criterion_ids" in response.json()["error"]["details"]
    assert orders(edition) == {"A": 1, "B": 2, "C": None}


@pytest.mark.parametrize(
    "body", [{}, {"criterion_ids": None}, {"criterion_ids": ["1"]}, {"other": []}]
)
def test_corpo_invalido_e_400(admin, edition, criteria, body):
    response = client_for(admin).put(url(edition), body, format="json")

    assert response.status_code == 400
    assert orders(edition)["A"] == 1


def test_edicao_encerrada_e_409(admin, edition, criteria):
    edition.status = EditionStatus.CLOSED
    edition.save()

    response = put(admin, edition, [])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "edition_closed"
    assert orders(edition)["A"] == 1


def test_resultado_homologado_e_409(admin, edition, criteria):
    ProjectResult.objects.create(
        project=ProjectFactory(team__edition=edition), approved_at=timezone.now()
    )

    response = put(admin, edition, [])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "results_already_approved"
    assert orders(edition)["A"] == 1


@pytest.mark.parametrize("method", ["get", "put"])
def test_so_admin(edition, method):
    call = getattr(client_for(UserFactory(role=UserRole.TEACHER)), method)

    assert call(url(edition)).status_code == 403
    assert getattr(APIClient(), method)(url(edition)).status_code == 401


@pytest.mark.parametrize("method", ["get", "put"])
def test_edicao_inexistente_e_404(admin, method):
    call = getattr(client_for(admin), method)

    response = call("/api/admin/editions/999999/tiebreak", {"criterion_ids": []})

    assert response.status_code == 404


@pytest.fixture
def ranked(admin, edition):
    """Dois projetos empatados na nota; um vence no critério A, o outro no B."""
    stage = StageFactory(edition=edition)
    a = CriterionFactory(edition=edition, name="A", tiebreak_order=1)
    b = CriterionFactory(edition=edition, name="B")
    links = [StageCriterionFactory(stage=stage, criterion=c) for c in (a, b)]
    course = CourseFactory()
    projects = []
    for points in (("1.00", "0.10"), ("0.10", "1.00")):
        project = ProjectFactory(
            team=TeamFactory(edition=edition),
            challenge=ChallengeFactory(edition=edition, course=course),
        )
        StageScoreFactory(project=project, stage=stage, definitive=True)
        evaluation = EvaluationFactory(project=project, stage=stage, finalized=True)
        for link, value in zip(links, points, strict=True):
            EvaluationItemFactory(
                evaluation=evaluation, stage_criterion=link, points=Decimal(value)
            )
        projects.append(project)
    calculate_results(actor=admin, edition=edition)
    ProjectResult.objects.filter(project=projects[0]).update(finalist=True)
    return SimpleNamespace(a=a, b=b, projects=projects)


def result_of(project):
    return ProjectResult.objects.get(project=project)


def test_ranking_gravado_e_recalculado_e_finalistas_ficam(admin, edition, ranked):
    first, second = ranked.projects
    assert result_of(first).course_rank == 1

    response = put(admin, edition, [ranked.b.pk])

    assert response.json()["ranking_recalculated"] is True
    assert result_of(first).course_rank == 2
    assert result_of(second).course_rank == 1
    assert result_of(first).finalist is True
    assert result_of(second).finalist is False
    assert result_of(first).category_rank is None


def test_sem_mudanca_nao_recalcula(admin, edition, ranked):
    response = put(admin, edition, [ranked.a.pk])

    assert response.json()["ranking_recalculated"] is False


def test_podio_ja_calculado_e_refeito(admin, edition, ranked):
    from apps.editions.factories import CategoryFactory
    from apps.evaluations.factories import FinalEvaluationFactory, FinalFormFactory

    category = CategoryFactory(edition=edition)
    form = FinalFormFactory(edition=edition)
    for project in ranked.projects:
        project.category = category
        project.save()
        FinalEvaluationFactory(project=project, form=form, evaluated=True)
    ProjectResult.objects.update(finalist=True)
    compute_awards(actor=admin, edition=edition)
    assert result_of(ranked.projects[0]).award == 1

    put(admin, edition, [ranked.b.pk])

    assert result_of(ranked.projects[0]).award == 2
    assert result_of(ranked.projects[1]).award == 1


def test_edicao_em_configuracao_com_historico_ainda_pode_ser_excluida(admin):
    edition = EditionFactory()
    criterion = CriterionFactory(edition=edition)
    put(admin, edition, [criterion.pk])

    response = client_for(admin).delete(f"/api/admin/editions/{edition.pk}")

    assert response.status_code == 204
    assert not TiebreakChange.objects.exists()


def test_falha_no_recalculo_desfaz_a_troca_e_o_historico(
    admin, edition, ranked, monkeypatch
):
    import importlib

    from apps.editions.use_cases.set_tiebreak_order import set_tiebreak_order

    module = importlib.import_module("apps.results.use_cases.calculate_results")

    def broken(**kwargs):
        raise RuntimeError("falha no cálculo")

    monkeypatch.setattr(module, "calculate_results", broken)
    before = orders(edition)

    with pytest.raises(RuntimeError):
        set_tiebreak_order(actor=admin, edition=edition, criterion_ids=[ranked.b.pk])

    assert orders(edition) == before
    assert not TiebreakChange.objects.exists()
    assert result_of(ranked.projects[0]).course_rank == 1


def test_homologado_recusa_sem_gravar_nada_e_a_leitura_continua(admin, edition, ranked):
    ProjectResult.objects.filter(project=ranked.projects[0]).update(
        approved_at=timezone.now()
    )
    before = orders(edition)

    response = put(admin, edition, [ranked.b.pk])

    assert response.status_code == 409
    assert orders(edition) == before
    assert not TiebreakChange.objects.exists()
    assert result_of(ranked.projects[0]).course_rank == 1
    assert client_for(admin).get(url(edition)).status_code == 200


def test_homologacao_de_outra_edicao_nao_trava(admin, edition, criteria):
    other = EditionFactory(status=EditionStatus.PUBLISHED)
    ProjectResult.objects.create(
        project=ProjectFactory(team__edition=other), approved_at=timezone.now()
    )

    assert put(admin, edition, [criteria[1].pk]).status_code == 200


def test_repetir_o_mesmo_pedido_grava_o_historico_uma_vez(admin, edition, criteria):
    ids = [criteria[1].pk, criteria[0].pk]

    assert put(admin, edition, ids).status_code == 200
    again = put(admin, edition, ids)

    assert again.status_code == 200
    assert again.json()["ranking_recalculated"] is False
    assert TiebreakChange.objects.count() == 1


def test_ids_de_outra_edicao_nao_alteram_nada(admin, edition, criteria):
    foreign = CriterionFactory(edition=EditionFactory())

    response = put(admin, edition, [criteria[1].pk, foreign.pk])

    assert response.status_code == 400
    assert orders(edition) == {"A": 1, "B": 2, "C": None}
    assert not TiebreakChange.objects.exists()
