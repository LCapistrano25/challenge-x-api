from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.editions.enums import FieldKind
from apps.editions.factories import (
    CategoryFactory,
    ChallengeFactory,
    EditionFactory,
    StageFactory,
    StageSubmissionFieldFactory,
)
from apps.projects.factories import (
    DeadlineExtensionFactory,
    ProjectFactory,
    SubmissionFactory,
    SubmissionItemFactory,
    SubmissionReceiptFactory,
    SubmissionVersionFactory,
)
from apps.projects.models import Project, Submission, SubmissionVersion
from apps.projects.tests.conftest import valid_canvas
from apps.teams.factories import TeamFactory

pytestmark = pytest.mark.django_db


# Unicidades


def test_titulo_unico_na_edicao_sem_diferenciar_maiusculas():
    projeto = ProjectFactory(title="Água Limpa")
    equipe = TeamFactory(edition=projeto.edition)
    with pytest.raises(IntegrityError):
        ProjectFactory(team=equipe, title="ÁGUA LIMPA")


def test_mesmo_titulo_em_outra_edicao_pode():
    ProjectFactory(title="Água Limpa")
    assert ProjectFactory(title="Água Limpa").pk


def test_um_projeto_por_equipe():
    projeto = ProjectFactory()
    with pytest.raises(IntegrityError):
        ProjectFactory(team=projeto.team)


def test_uma_entrega_por_etapa():
    entrega = SubmissionFactory()
    with pytest.raises(IntegrityError):
        SubmissionFactory(project=entrega.project, stage=entrega.stage)


def test_numero_da_versao_unico_na_entrega():
    versao = SubmissionVersionFactory(number=1)
    with pytest.raises(IntegrityError):
        SubmissionVersionFactory(submission=versao.submission, number=1)


def test_numero_da_versao_comeca_em_1():
    with pytest.raises(IntegrityError):
        SubmissionVersionFactory(number=0)


def test_um_comprovante_por_versao():
    comprovante = SubmissionReceiptFactory()
    with pytest.raises(IntegrityError):
        SubmissionReceiptFactory(version=comprovante.version)


def test_comprovante_protege_a_versao_contra_exclusao():
    comprovante = SubmissionReceiptFactory()
    with pytest.raises(ProtectedError):
        comprovante.version.delete()


def test_comprovante_gera_codigo_de_verificacao_unico():
    assert SubmissionReceiptFactory().verification_code != (
        SubmissionReceiptFactory().verification_code
    )


# Item da entrega: o conteúdo bate com o tipo


def test_item_link_exige_link():
    with pytest.raises(IntegrityError):
        SubmissionItemFactory(kind=FieldKind.LINK, link="")


def test_item_arquivo_exige_arquivo():
    with pytest.raises(IntegrityError):
        SubmissionItemFactory(kind=FieldKind.FILE, link="", file_url="")


def test_item_arquivo_valido():
    item = SubmissionItemFactory(
        kind=FieldKind.FILE, link="", file_url="entregas/relatorio.pdf"
    )
    assert item.pk


# Regras de edição (validadas no admin e nos casos de uso)


def test_projeto_recusa_desafio_de_outra_edicao():
    equipe = TeamFactory()
    projeto = Project(
        team=equipe,
        edition=equipe.edition,
        challenge=ChallengeFactory(edition=EditionFactory()),
        title="Projeto",
        summary="Resumo",
    )
    with pytest.raises(ValidationError, match="desafio"):
        projeto.full_clean()


def test_projeto_recusa_categoria_de_outra_edicao():
    equipe = TeamFactory()
    projeto = Project(
        team=equipe,
        edition=equipe.edition,
        challenge=ChallengeFactory(edition=equipe.edition),
        category=CategoryFactory(edition=EditionFactory()),
        title="Projeto",
        summary="Resumo",
    )
    with pytest.raises(ValidationError, match="categoria"):
        projeto.full_clean()


def test_entrega_recusa_etapa_de_outra_edicao():
    entrega = Submission(project=ProjectFactory(), stage=StageFactory())
    with pytest.raises(ValidationError, match="etapa"):
        entrega.full_clean()


# Factories válidas para os próximos apps


@pytest.mark.parametrize(
    "factory",
    [
        ProjectFactory,
        SubmissionFactory,
        SubmissionVersionFactory,
        SubmissionItemFactory,
        SubmissionReceiptFactory,
    ],
)
def test_factory_gera_registro_valido(factory):
    factory().full_clean()


# Revisão: título, item x campo e histórico só leitura


def test_titulo_ignora_espacos_extras():
    projeto = ProjectFactory(title="  Água   Limpa ")
    assert projeto.title == "Água Limpa"
    with pytest.raises(IntegrityError):
        ProjectFactory(team=TeamFactory(edition=projeto.edition), title="Água  Limpa ")


def test_item_responde_a_campo_da_propria_etapa():
    item = SubmissionItemFactory()
    item.field = StageSubmissionFieldFactory(
        stage=item.version.submission.stage, kind=FieldKind.LINK
    )
    item.full_clean()


def test_item_recusa_campo_de_outra_etapa():
    item = SubmissionItemFactory()
    item.field = StageSubmissionFieldFactory(kind=FieldKind.LINK)
    with pytest.raises(ValidationError, match="outra etapa"):
        item.full_clean()


def test_item_recusa_tipo_diferente_do_campo():
    item = SubmissionItemFactory(kind=FieldKind.LINK)
    item.field = StageSubmissionFieldFactory(
        stage=item.version.submission.stage, kind=FieldKind.FILE
    )
    with pytest.raises(ValidationError, match="tipo"):
        item.full_clean()


def test_admin_nao_altera_nem_apaga_versao_enviada(client):
    client.force_login(UserFactory(role=UserRole.ADMIN))
    versao = SubmissionVersionFactory()
    url = f"/django-admin/projects/submissionversion/{versao.pk}/"

    tela = client.get(url + "change/", HTTP_HOST="localhost")
    assert tela.status_code == 200
    assert b'name="_save"' not in tela.content

    alterar = client.post(url + "change/", {"number": 9}, HTTP_HOST="localhost")
    apagar = client.post(url + "delete/", {"post": "yes"}, HTTP_HOST="localhost")
    assert alterar.status_code == 403
    assert apagar.status_code == 403
    versao.refresh_from_db()
    assert versao.number != 9


# Projeto em preenchimento (P-25)


def test_projeto_nasce_so_com_o_desafio():
    projeto = ProjectFactory(title="", summary="")
    projeto.full_clean()
    assert str(projeto).startswith("Projeto de")


def test_desafio_pode_ser_invalidado():
    projeto = ProjectFactory()
    projeto.challenge = None
    projeto.save()
    projeto.full_clean()


def test_titulos_em_branco_nao_conflitam():
    projeto = ProjectFactory(title="")
    assert ProjectFactory(team=TeamFactory(edition=projeto.edition), title="").pk


@pytest.mark.parametrize(
    "faltando", [{"challenge": None}, {"title": ""}, {"summary": ""}]
)
def test_entrega_exige_projeto_completo(faltando):
    projeto = ProjectFactory(**faltando)
    entrega = SubmissionFactory(project=projeto)
    versao = SubmissionVersion(
        submission=entrega,
        number=1,
        submitted_by=projeto.team.members.get().student,
    )
    with pytest.raises(ValidationError, match="Obrigatório para enviar"):
        versao.full_clean()


# Prorrogação de prazo (RF14, P-21)


def test_uma_prorrogacao_por_projeto_e_etapa():
    extensao = DeadlineExtensionFactory()
    with pytest.raises(IntegrityError):
        DeadlineExtensionFactory(project=extensao.project, stage=extensao.stage)


def test_prorrogacao_exige_justificativa():
    with pytest.raises(IntegrityError):
        DeadlineExtensionFactory(reason="")


def test_prorrogacao_nao_encurta_o_prazo():
    extensao = DeadlineExtensionFactory.build(project=ProjectFactory())
    extensao.stage = StageFactory(edition=extensao.project.edition)
    extensao.granted_by = UserFactory(role=UserRole.ADMIN)
    extensao.ends_at = extensao.stage.ends_at
    with pytest.raises(ValidationError, match="depois do fim da etapa"):
        extensao.full_clean()


def test_prorrogacao_de_etapa_de_outra_edicao():
    extensao = DeadlineExtensionFactory.build(project=ProjectFactory())
    extensao.stage = StageFactory()
    extensao.granted_by = UserFactory(role=UserRole.ADMIN)
    extensao.ends_at = extensao.stage.ends_at + timedelta(days=1)
    with pytest.raises(ValidationError, match="outra edição"):
        extensao.full_clean()


def test_factory_de_prorrogacao_valida():
    DeadlineExtensionFactory().full_clean()


# Canvas e SWOT: o conteúdo é obrigatório no item desses tipos (RF31)


@pytest.mark.parametrize("kind", [FieldKind.CANVAS, FieldKind.SWOT])
def test_item_canvas_ou_swot_exige_conteudo(kind):
    with pytest.raises(IntegrityError):
        SubmissionItemFactory(kind=kind, link="", content=None)


@pytest.mark.parametrize("kind", [FieldKind.CANVAS, FieldKind.SWOT])
def test_item_canvas_ou_swot_com_conteudo_e_valido(kind):
    SubmissionItemFactory(kind=kind, link="", content=valid_canvas()).full_clean()


@pytest.mark.parametrize("url", ["ftp://example.com/a", "ftps://example.com/a"])
def test_link_de_referencia_so_aceita_http_e_https(url):
    projeto = ProjectFactory(reference_url=url)
    with pytest.raises(ValidationError) as erro:
        projeto.full_clean()
    assert "reference_url" in erro.value.message_dict
