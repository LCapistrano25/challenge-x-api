from collections import defaultdict
from datetime import UTC, datetime, timedelta
from io import StringIO

import pytest
from django.apps import apps as django_apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.management.color import no_style
from django.db import connection
from django.db.models import F
from django.utils import timezone

from apps.accounts.models import (
    EmailDomain,
    Student,
    Teacher,
    TeacherCourse,
    TermsAcceptance,
    User,
)
from apps.accounts.rules import TERMS_VERSION
from apps.core.management.commands.seed_homologacao import (
    CHALLENGES,
    REGULATION_SDGS,
    Seeder,
)
from apps.core.models import Course, Sdg
from apps.editions.defaults import DEFAULT_CATEGORIES, DEFAULT_CRITERIA
from apps.editions.enums import EditionStatus, FieldKind, StageKind
from apps.editions.factories import EditionFactory
from apps.editions.models import Challenge, Edition, Stage
from apps.editions.rules import ensure_stage_videos_are_valid
from apps.evaluations.enums import ScoreStatus
from apps.evaluations.models import Evaluation, ProjectEvaluator, StageScore
from apps.evaluations.selectors import list_teacher_rows
from apps.projects.models import DeadlineExtension, Project, SubmissionItem
from apps.projects.rules import ensure_canvas_content, ensure_swot_content
from apps.results.models import ProjectResult
from apps.support.enums import SupportTicketStatus
from apps.support.models import SupportTicket
from apps.teams.enums import MemberRole, RequestStatus, TeamSituation, TeamStatus
from apps.teams.models import LeadershipRequest, Team, TeamMember
from apps.teams.rules import ensure_teacher_can_decide_leadership

pytestmark = pytest.mark.django_db
DIA = timedelta(days=1)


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


def conta(saida, rotulo):
    """E-mail da conta de teste que o comando lista com o rótulo."""
    linha = next(x for x in saida.splitlines() if x.strip().startswith(rotulo))
    return linha.split()[-1]


def test_monta_o_banco_de_homologacao(settings):
    # Um teste só: a carga leva uns 20 s, então todas as conferências rodam juntas.
    settings.DEBUG = True
    antes = timezone.now()
    saida = rodar()
    depois = timezone.now()

    edicoes = list(Edition.objects.order_by("year", "semester"))
    # Sem PDF real na homologação, o link fica vazio e o front esconde o botão.
    assert all(e.regulation_url == "" for e in edicoes)
    assert [e.status for e in edicoes] == [
        EditionStatus.CLOSED,
        EditionStatus.CLOSED,
        EditionStatus.CLOSED,
        EditionStatus.PUBLISHED,
        EditionStatus.SETUP,
    ]
    # A vigente é a 4ª edição (a de 2026/1 foi a 3ª).
    assert [e.name for e in edicoes] == [
        f"Desafio X — {n}ª edição" for n in range(1, 6)
    ]
    assert "4ª edição" in Edition.objects.get(status=EditionStatus.PUBLISHED).name

    # Regulamento: categorias do Art. 2, critérios do Quadro 1 com o desempate do
    # Art. 24, as 5 ODS e os desafios do Apêndice A em todo curso ativo.
    ods_do_regulamento = {1, 2, 3, 9, 16}
    ativos = list(Course.objects.filter(active=True).order_by("name"))
    for edicao in edicoes:
        assert sorted(edicao.categories.values_list("name", flat=True)) == sorted(
            DEFAULT_CATEGORIES
        )
        assert sorted(
            edicao.criteria.values_list("name", "tiebreak_order", "rubric")
        ) == sorted(DEFAULT_CRITERIA)
        assert (
            set(edicao.sdg_links.values_list("sdg__number", flat=True))
            == ods_do_regulamento
        )
    assert not Challenge.objects.exclude(sdg__number__in=ods_do_regulamento).exists()
    for edicao in edicoes[:4]:
        com_desafio = set(edicao.challenges.values_list("course_id", flat=True))
        assert com_desafio == {c.pk for c in ativos}, edicao.name
    enfermagem = Challenge.objects.filter(
        course__name="Enfermagem", sdg__number=9
    ).first()
    assert enfermagem and "ODS 3" in enfermagem.description

    etapas = [
        "Formação de equipes",
        "Ideia do projeto",
        "Protótipo do projeto (parcial)",
        "Momento final (pitch)",
        "Apresentação final",
    ]
    for edicao in edicoes:
        nomes = list(edicao.stages.order_by("order").values_list("name", flat=True))
        assert nomes == etapas[: len(nomes)], edicao.name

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

    # Edição encerrada: cada etapa avaliada é dos dois sorteados do projeto.
    sorteados = defaultdict(set)
    for project_id, teacher_id in assigned:
        sorteados[project_id].add(teacher_id)
    por_etapa = defaultdict(set)
    for project_id, stage_id, teacher_id in Evaluation.objects.filter(
        project__edition__status=EditionStatus.CLOSED
    ).values_list("project_id", "stage_id", "teacher_id"):
        por_etapa[project_id, stage_id].add(teacher_id)
    assert por_etapa
    for (project_id, _stage_id), teachers in por_etapa.items():
        assert len(sorteados[project_id]) == 2
        assert teachers == sorteados[project_id]

    # Campos que entraram depois da carga original.
    abouts = list(Student.objects.values_list("about", flat=True))
    assert "" in abouts and len(set(abouts)) > 3
    assert all(len(about) <= 500 for about in abouts)
    assert Team.objects.filter(wanted_courses__isnull=False).exists()
    projects = Project.objects.exclude(title="")
    assert not projects.filter(declaration_accepted_at__isnull=True).exists()
    for project in projects.select_related("team"):
        assert TeamMember.objects.filter(
            team=project.team, student__user=project.declaration_accepted_by
        ).exists()
    for field in ("problem", "methodology", "target_audience", "location"):
        values = list(projects.values_list(field, flat=True))
        assert all(values) and len(set(values)) > 3
    assert projects.exclude(advisor_email="").exists()
    assert projects.filter(advisor_email="").exists()
    assert projects.exclude(reference_url="").exists()
    assert TeacherCourse.objects.filter(is_coordinator=True).exists()
    decididos = LeadershipRequest.objects.exclude(teacher=None)
    assert decididos.exists()
    for pedido in decididos.select_related("team__project__challenge", "teacher"):
        ensure_teacher_can_decide_leadership(
            pedido.teacher, pedido.team.project.challenge.course_id
        )
    videos = Stage.objects.exclude(videos=[]).values_list("videos", flat=True)
    assert videos
    for lista in videos:
        ensure_stage_videos_are_valid(lista)
        # Vídeos reais do YouTube, conferidos à mão; nenhum link inventado.
        for video in lista:
            assert video["url"].startswith("https://www.youtube.com/watch?v="), video
    assert not User.objects.exclude(terms_acceptances__version=TERMS_VERSION).exists()

    # Gravações diretas passam pelas validações do model, como no admin.
    for model in (Challenge, Project, Student, Team, TeacherCourse):
        for obj in model.objects.all():
            obj.full_clean()

    # Item 1: um em cada três alunos sem apresentação.
    assert len(abouts) / 4 <= abouts.count("") <= len(abouts) / 2

    vigente = Edition.objects.get(status=EditionStatus.PUBLISHED)
    # Item 2: cursos procurados só na edição vigente, em equipe ativa com vaga,
    # cursos ativos e nunca o curso de quem já está na equipe.
    procurando = Team.objects.filter(wanted_courses__isnull=False).distinct()
    abertas = [
        t
        for t in Team.objects.filter(edition=vigente, status=TeamStatus.ACTIVE)
        if t.members.filter(active=True).count() < vigente.max_members
    ]
    assert 0 < procurando.count() <= len(abertas)
    for team in procurando:
        assert team in abertas
        cursos = set(team.wanted_courses.values_list("pk", flat=True))
        assert 0 < len(cursos) <= 50
        assert not Course.objects.filter(pk__in=cursos, active=False).exists()
        atuais = set(
            team.members.filter(active=True).values_list("student__course", flat=True)
        )
        assert not cursos & atuais, team.code

    # Item 3: declaração aceita pelo líder, com ele na equipe, dentro da formação.
    formacao = {s.edition_id: s for s in Stage.objects.filter(kind=StageKind.FORMATION)}
    assert not Project.objects.filter(declaration_accepted_by__isnull=True).exists()
    for project in Project.objects.select_related("team"):
        aceite = project.declaration_accepted_at
        etapa = formacao[project.edition_id]
        assert etapa.starts_at <= aceite <= etapa.ends_at, project.team.code
        lider = TeamMember.objects.get(team=project.team, role=MemberRole.LEADER)
        assert lider.student.user_id == project.declaration_accepted_by_id
        assert lider.joined_at <= aceite, project.team.code
        assert lider.left_at is None or aceite <= lider.left_at, (
            f"{project.team.code} ({project.team.status}): aceite em {aceite}, "
            f"líder saiu em {lider.left_at}"
        )

    # Item 4: um coordenador em cada curso ativo, menos o último.
    coordenacao = TeacherCourse.objects.filter(is_coordinator=True)
    assert sorted(coordenacao.values_list("course", flat=True)) == sorted(
        c.pk for c in ativos[:-1]
    )
    assert not coordenacao.filter(active=False).exists()
    assert coordenacao.filter(
        teacher__user__email=conta(saida, "Professor coordenador de curso")
    ).exists()

    # Item 5: vídeos nas etapas das edições publicadas; a final fica sem.
    for edicao in Edition.objects.exclude(status=EditionStatus.SETUP):
        assert edicao.stages.exclude(videos=[]).exists()
    assert not Stage.objects.filter(kind=StageKind.FINAL).exclude(videos=[]).exists()

    # Item 7: toda edição com sorteio tem avaliação, só de sorteado do curso do
    # desafio; o professor de "avaliações a fazer" tem projetos e nenhuma nota.
    for edicao in Edition.objects.exclude(status=EditionStatus.SETUP):
        avaliacoes = set(
            Evaluation.objects.filter(project__edition=edicao).values_list(
                "project_id", "teacher_id"
            )
        )
        assert avaliacoes and avaliacoes <= assigned, edicao.name
    assert not (
        ProjectEvaluator.objects.filter(removed_at__isnull=True)
        .exclude(course_id=F("project__challenge__course_id"))
        .exists()
    )
    # O roteiro da apresentação abre o painel dele: tem de haver o que avaliar,
    # como o professor vê (entrega no prazo, equipe ativa, sem nota dele).
    pendente = Teacher.objects.get(
        user__email=conta(saida, "Professor com avaliações a fazer (edição vigente)")
    )
    a_fazer = list_teacher_rows(teacher=pendente, pending_only=True)
    assert a_fazer
    assert {row["project"].edition_id for row in a_fazer} == {vigente.pk}
    assert not Evaluation.objects.filter(
        project__edition=vigente, teacher=pendente
    ).exists()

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

    # Chamados abertos em dias variados no passado; respondido só depois de aberto.
    chamados = list(SupportTicket.objects.all())
    assert len({c.created_at.date() for c in chamados}) > 10
    for chamado in chamados:
        assert chamado.created_at < antes, chamado.title
        assert chamado.created_at <= chamado.updated_at <= depois, chamado.title
        if chamado.status in (SupportTicketStatus.RESOLVED, SupportTicketStatus.CLOSED):
            assert chamado.created_at < chamado.resolved_at <= depois, chamado.title
            assert chamado.responded_at == chamado.resolved_at
            assert chamado.updated_at == chamado.resolved_at
        else:
            assert chamado.resolved_at is None and chamado.responded_at is None

    # Cronologia como a tela de etapas confere (por dia, em Brasília): a etapa
    # seguinte começa depois do dia em que a anterior termina.
    dia = timezone.localdate
    for edicao in edicoes:
        etapas_da_edicao = list(edicao.stages.order_by("order"))
        for etapa, seguinte in zip(
            etapas_da_edicao, etapas_da_edicao[1:], strict=False
        ):
            assert dia(seguinte.starts_at) > dia(etapa.ends_at), (
                f"{edicao.name}: {etapa.name} / {seguinte.name}"
            )
        for etapa in etapas_da_edicao:
            assert dia(etapa.ends_at) >= dia(etapa.starts_at)
            if etapa.evaluation_ends_at:
                assert dia(etapa.evaluation_ends_at) > dia(etapa.ends_at)

    # Janelas da vigente no momento da carga, das quais o roteiro depende.
    _formacao, ideia, prototipo, *_ = vigente.stages.order_by("order")
    assert ideia.ends_at < antes
    assert antes + 10 * DIA <= ideia.evaluation_ends_at <= depois + 10 * DIA
    assert prototipo.starts_at < antes
    assert antes + 10 * DIA <= prototipo.ends_at <= depois + 10 * DIA
    prorrogadas = DeadlineExtension.objects.filter(stage=ideia)
    assert prorrogadas.count() == 2
    for prorrogacao in prorrogadas:
        assert antes + 3 * DIA <= prorrogacao.ends_at <= depois + 3 * DIA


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


def nada_gravado():
    return not (
        User.objects.exists()
        or EmailDomain.objects.exists()
        or Edition.objects.exists()
    )


@pytest.mark.parametrize("numero", REGULATION_SDGS)
def test_recusa_sem_ods_do_regulamento_ativa(settings, numero):
    settings.DEBUG = True
    Sdg.objects.filter(number=numero).update(active=False)
    with pytest.raises(CommandError, match="ODS"):
        rodar()
    assert nada_gravado()


def test_recusa_curso_ativo_sem_desafio_no_regulamento(settings):
    settings.DEBUG = True
    Course.objects.create(name="Medicina", term_count=10)
    with pytest.raises(CommandError, match="Curso sem desafio.*Medicina"):
        rodar()
    assert nada_gravado()


class PassouDasConferencias(Exception):
    pass


def test_curso_inativo_sem_desafio_nao_recusa(settings, monkeypatch):
    # Para a carga logo depois das conferências: não precisa montar as edições.
    def parar(*args, **kwargs):
        raise PassouDasConferencias

    settings.DEBUG = True
    Course.objects.create(name="Medicina", term_count=10, active=False)
    monkeypatch.setattr(Seeder, "_admin", parar)
    with pytest.raises(PassouDasConferencias):
        rodar()


def test_desafios_do_regulamento_cobrem_os_cursos_da_migracao():
    # Chave a mais ou com nome errado em CHALLENGES seria ignorada em silêncio.
    assert set(CHALLENGES) == set(Course.objects.values_list("name", flat=True))
    desafios = [n for itens in CHALLENGES.values() for n, _texto in itens]
    assert len(desafios) == 47  # Apêndice A, p. 14–19
    assert set(desafios) == set(REGULATION_SDGS)


def retrato():
    """A carga sem chaves, senhas e carimbos de gravação."""
    return {
        "alunos": sorted(
            Student.objects.values_list("user__email", "course__name", "about")
        ),
        "vinculos": sorted(
            TeacherCourse.objects.values_list(
                "teacher__user__email", "course__name", "is_coordinator"
            )
        ),
        "equipes": sorted(
            (t.code, t.name, t.status, str(t.situation))
            + tuple(sorted(t.wanted_courses.values_list("name", flat=True)))
            for t in Team.objects.all()
        ),
        "projetos": sorted(
            Project.objects.values_list(
                "team__code",
                "title",
                "problem",
                "methodology",
                "target_audience",
                "location",
                "advisor_name",
                "advisor_email",
                "reference_url",
                "declaration_accepted_at",
                "declaration_accepted_by__email",
            )
        ),  # fmt: skip
        "videos": sorted(
            (s.edition.name, s.name, str(s.videos))
            for s in Stage.objects.select_related("edition")
        ),
        "sorteio": sorted(
            ProjectEvaluator.objects.filter(removed_at__isnull=True).values_list(
                "project__team__code", "teacher__user__email"
            )
        ),
        "notas": sorted(
            Evaluation.objects.values_list(
                "project__team__code", "stage__name", "teacher__user__email", "status"
            )
        ),
        "termos": sorted(TermsAcceptance.objects.values_list("user__email", "version")),
    }


def banco_de_migracao(migrado):
    """Volta ao banco recém-migrado, com as sequências do zero (o uso real)."""
    # Confere já as FKs adiadas: com elas pendentes o TRUNCATE do flush falha.
    connection.check_constraints()
    call_command("flush", interactive=False, verbosity=0, inhibit_post_migrate=True)
    connection.creation.deserialize_db_from_string(migrado)
    with connection.cursor() as cursor:
        for sql in connection.ops.sequence_reset_sql(
            no_style(), django_apps.get_models()
        ):
            cursor.execute(sql)


def test_mesma_semente_gera_a_mesma_carga(settings, monkeypatch):
    # Teste comum, não transacional: o retrato do banco migrado sai daqui e o
    # rollback devolve o banco. Com serialized_rollback a preparação quebrava
    # depois de outro teste transacional (content types recriados com outro id).
    migrado = connection.creation.serialize_db_to_string()
    settings.DEBUG = True
    agora = datetime(2026, 5, 4, 15, 0, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: agora)
    retratos = []
    for _ in range(2):
        banco_de_migracao(migrado)
        rodar()
        retratos.append(retrato())
    for chave in retratos[0]:
        assert retratos[0][chave], chave
        assert retratos[0][chave] == retratos[1][chave], chave
