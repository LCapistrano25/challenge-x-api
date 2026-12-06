"""Pré-carga da edição nova: Quadro 1 e categorias do regulamento (Art. 2, 22 e 24)."""

import pytest

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.editions import use_cases
from apps.editions.exceptions import EditionAlreadyExists
from apps.editions.factories import EditionFactory
from apps.editions.models import Category, Criterion, Edition
from apps.editions.use_cases.create_edition import create_edition
from apps.editions.use_cases.delete_criterion import delete_criterion
from apps.editions.use_cases.delete_edition import delete_edition
from apps.editions.use_cases.update_criterion import update_criterion

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


@pytest.fixture
def edicao(admin):
    return create_edition(actor=admin, year=2030, semester=1)


def test_edicao_nova_tem_as_duas_categorias_ativas(edicao):
    categorias = edicao.categories.order_by("id")

    assert [(c.name, c.active) for c in categorias] == [
        ("A) Protótipos e Artefatos", True),
        ("B) Processos, Protocolos, Metodologias e Ferramentas", True),
    ]


def test_edicao_nova_tem_os_sete_criterios_na_ordem(edicao):
    criterios = edicao.criteria.order_by("id")

    assert [(c.name, c.tiebreak_order) for c in criterios] == [
        ("Observância das regras propostas", 1),
        ("Aplicabilidade do Projeto", None),
        ("Responsabilidade Social junto à comunidade externa", None),
        ("Clareza e objetividade dos resultados", 2),
        ("Potencial de Inovação", None),
        ("Criatividade na Solução do Problema", None),
        ("Potencial técnico-científico", None),
    ]
    for criterio in criterios:
        # bulk_create não valida: o nome precisa caber na coluna.
        criterio.full_clean(validate_unique=False, validate_constraints=False)


def test_rubrica_traz_um_nivel_por_linha_com_a_faixa(edicao):
    criterio = edicao.criteria.get(name="Aplicabilidade do Projeto")

    assert criterio.rubric == (
        "Insatisfatório (0 a 2,5): Não atendeu à temática proposta.\n"
        "Regular (2,6 a 5,0): Elaborou o projeto parcialmente.\n"
        "Bom (5,1 a 7,4): Elaborou o projeto, mas não resultou em ação aplicável.\n"
        "Excelente (7,5 a 10): O projeto possui aplicação prática."
    )


def test_edicao_nova_pode_ser_excluida(admin, edicao):
    delete_edition(actor=admin, edition=edicao)

    assert not Edition.objects.exists()
    assert not Category.objects.exists()
    assert not Criterion.objects.exists()


def test_admin_renomeia_e_apaga_criterio_pre_carregado(admin, edicao):
    primeiro, segundo = edicao.criteria.order_by("id")[:2]

    update_criterion(actor=admin, criterion=primeiro, name="Outro nome")
    delete_criterion(actor=admin, criterion=segundo)

    primeiro.refresh_from_db()
    assert primeiro.name == "Outro nome"
    assert edicao.criteria.count() == 6


def test_edicao_repetida_nao_deixa_cadastro_solto(admin, monkeypatch):
    # Sem a checagem prévia, quem recusa é o banco, já dentro da transação.
    monkeypatch.setattr(
        use_cases.create_edition,
        "ensure_edition_identification_is_free",
        lambda *a: None,
    )
    EditionFactory(year=2030, semester=1)

    with pytest.raises(EditionAlreadyExists):
        create_edition(actor=admin, year=2030, semester=1)

    assert not Category.objects.exists()
    assert not Criterion.objects.exists()


def test_falha_na_pre_carga_nao_deixa_edicao(admin, monkeypatch):
    def falhar(*args, **kwargs):
        raise RuntimeError

    monkeypatch.setattr(Criterion.objects, "bulk_create", falhar)

    with pytest.raises(RuntimeError):
        create_edition(actor=admin, year=2030, semester=1)

    assert not Edition.objects.exists()
    assert not Category.objects.exists()


def test_toda_rubrica_tem_os_quatro_niveis_na_ordem(edicao):
    niveis = [
        "Insatisfatório (0 a 2,5)",
        "Regular (2,6 a 5,0)",
        "Bom (5,1 a 7,4)",
        "Excelente (7,5 a 10)",
    ]
    for criterio in edicao.criteria.all():
        linhas = criterio.rubric.split("\n")

        assert [linha.split(": ", 1)[0] for linha in linhas] == niveis, criterio.name
        # O regulamento termina todo descritor com ponto (único acréscimo: critério 3).
        assert all(linha.endswith(".") for linha in linhas), criterio.name
