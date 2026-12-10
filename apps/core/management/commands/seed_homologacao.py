"""Banco de homologação com o volume de uma faculdade (#303).

Cria alunos de todos os cursos e períodos, professores, avaliadores externos,
três edições encerradas com resultado homologado, a edição vigente (a 4ª) no meio
do caminho e uma edição em configuração, com os casos de borda que os testes
manuais precisam. Categorias, critérios, ODS, desafios e etapas seguem o
Regulamento do Desafio X 2026. As notas e os resultados saem dos próprios casos
de uso.
"""

import random
import string
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.accounts.models import (
    EmailDomain,
    ExternalReviewer,
    Student,
    Teacher,
    TeacherCourse,
    User,
)
from apps.accounts.rules import TERMS_VERSION
from apps.accounts.use_cases.accept_terms import accept_terms
from apps.core.models import Course, Sdg
from apps.editions.defaults import DEFAULT_CATEGORIES, DEFAULT_CRITERIA
from apps.editions.enums import EditionStatus, FieldKind, StageKind
from apps.editions.models import (
    Category,
    Challenge,
    Criterion,
    Edition,
    EditionReviewer,
    EditionSdg,
    Stage,
    StageCriterion,
    StageSubmissionField,
)
from apps.editions.use_cases.set_stage_videos import set_stage_videos
from apps.evaluations.enums import EvaluationStatus, FinalEvaluationStatus, QuestionKind
from apps.evaluations.models import (
    Evaluation,
    EvaluationItem,
    FinalAnswer,
    FinalEvaluation,
    FinalForm,
    FinalQuestion,
    ProjectEvaluator,
)
from apps.evaluations.use_cases.apply_zero_for_missing_submission import (
    apply_zero_for_missing_submission,
)
from apps.evaluations.use_cases.draw_evaluators import draw_evaluators
from apps.evaluations.use_cases.recalculate_stage_score import (
    recalculate_stage_score,
)
from apps.notifications.models import Notification, NotificationType
from apps.projects.enums import ProjectStatus
from apps.projects.models import (
    DeadlineExtension,
    Project,
    Submission,
    SubmissionItem,
    SubmissionReceipt,
    SubmissionVersion,
)
from apps.projects.rules import CANVAS_BLOCKS, SWOT_QUADRANTS
from apps.results.models import ProjectResult
from apps.results.use_cases.approve_finalists import approve_finalists
from apps.results.use_cases.calculate_results import calculate_results
from apps.results.use_cases.compute_awards import compute_awards
from apps.results.use_cases.select_finalists import select_finalists
from apps.support.enums import SupportTicketPriority, SupportTicketStatus
from apps.support.models import SupportTicket
from apps.teams.enums import (
    InvitationStatus,
    MemberRole,
    RequestStatus,
    TeamSituation,
    TeamStatus,
)
from apps.teams.models import (
    Invitation,
    JoinRequest,
    LeadershipRequest,
    MemberNote,
    Team,
    TeamMember,
)

STUDENT_DOMAIN = "aluno.desafiox.local"
TEACHER_DOMAIN = "professor.desafiox.local"
DAY = timedelta(days=1)

FIRST_NAMES = (
    "Ana", "Bruno", "Camila", "Daniel", "Eduarda", "Felipe", "Gabriela", "Heitor",
    "Isabela", "João", "Larissa", "Lucas", "Mariana", "Mateus", "Natália",
    "Otávio", "Paula", "Rafael", "Sofia", "Thiago", "Valentina", "Vinícius",
    "Yasmin", "Arthur", "Beatriz", "Caio", "Débora", "Enzo", "Fernanda",
    "Guilherme", "Helena", "Igor", "Júlia", "Kaique", "Lívia", "Miguel",
    "Nicole", "Pedro", "Rebeca", "Samuel",
)  # fmt: skip
LAST_NAMES = (
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves",
    "Pereira", "Lima", "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho",
    "Almeida", "Lopes", "Soares", "Fernandes", "Vieira", "Barbosa", "Rocha",
    "Dias", "Nascimento", "Andrade", "Moreira", "Nunes", "Marques", "Machado",
    "Mendes", "Freitas", "Cardoso", "Ramos", "Gonçalves", "Santana", "Teixeira",
    "Araújo", "Batista", "Moura", "Coelho", "Pinto",
)  # fmt: skip
TEAM_WORDS = (
    "Ipê", "Araguaia", "Jalapão", "Capim Dourado", "Buriti", "Cerrado",
    "Tocantins", "Siriema", "Pequi", "Arara", "Lobo-guará", "Babaçu",
)  # fmt: skip
TITLE_PREFIXES = (
    "Plataforma", "Aplicativo", "Sistema", "Programa", "Rede", "Laboratório",
    "Observatório", "Hub",
)  # fmt: skip
TITLE_SUBJECTS = (
    "de monitoramento hídrico", "de apoio a pequenos produtores",
    "de saúde mental", "de reaproveitamento de resíduos", "de inclusão digital",
    "de mobilidade urbana", "de educação financeira", "de segurança alimentar",
    "de acessibilidade", "de energia solar", "de adoção responsável",
    "de telessaúde", "de regularização fundiária", "de manejo do solo",
)  # fmt: skip
TITLE_AUDIENCES = (
    "no Tocantins", "para escolas públicas", "para comunidades ribeirinhas",
    "em Palmas", "para idosos", "para a agricultura familiar",
    "na periferia urbana", "para cooperativas",
)  # fmt: skip
INSTITUTIONS = (
    ("Sebrae Tocantins", "sebrae-to.com.br"),
    ("Embrapa Pesca e Aquicultura", "embrapa.br"),
    ("Prefeitura de Palmas", "palmas.to.gov.br"),
    ("Energisa", "energisa.com.br"),
    ("Hospital Geral de Palmas", "hgp.to.gov.br"),
    ("Startup Cerrado Tech", "cerradotech.com.br"),
)
# shortcut: número fixo da edição vigente (2026/2 é a 4ª), trocar se a carga rodar
# em outro semestre.
CURRENT_EDITION_NUMBER = 4
# As 5 ODS do regulamento 2026 (p. 3–4): toda edição da carga usa só estas.
REGULATION_SDGS = (1, 2, 3, 9, 16)
_PSYCHOLOGY = "A partir da Psicologia como ciência e profissão, "
# O regulamento repete os mesmos três desafios para as Engenharias e para
# Administração e Ciências Contábeis.
_ENGINEERING_AND_BUSINESS = (
    (1, "Desenvolver uma proposta técnica viável de geração de trabalho e renda "
        "para um grupo social vulnerável da comunidade local (mulheres chefes de "
        "família, jovens em situação de vulnerabilidade ou população tradicional), "
        "utilizando ferramentas de Administração e Ciências Contábeis."),
    (9, "Desenvolver uma proposta de inovação tecnológica ou melhoria de processos "
        "para uma pequena ou média empresa local, promovendo: Aumento de "
        "produtividade, Redução de custos, Sustentabilidade ambiental e "
        "Competitividade de mercado."),
    (9, "Desenvolver uma proposta de parceria estratégica estruturada entre: "
        "Instituição de Ensino Superior, Empresa (micro, pequena ou média), Poder "
        "Público Municipal ou Estadual, com foco em pesquisa aplicada e solução de "
        "um problema do setor produtivo."),
)  # fmt: skip
_AGRONOMY = (
    (2, "Elaborar projeto/protótipo, metodologia ou processo de soluções "
        "contemplando Fome Zero e Agricultura Sustentável."),
    (3, "Elaborar projeto/protótipo, metodologia ou processo de soluções "
        "contemplando Saúde e Bem-Estar"),
    (9, "Elaborar projeto/protótipo, metodologia ou processo de soluções "
        "contemplando Indústria, Inovação e Infraestrutura."),
)  # fmt: skip
_SOFTWARE_AND_AI = (
    (1, "Facilitar o acesso a serviços essenciais ou oportunidades de geração de "
        "renda para populações em situação de vulnerabilidade social, utilizando "
        "tecnologia para reduzir a desigualdade econômica."),
    (9, "Potencializar a eficiência e a sustentabilidade de infraestruturas ou "
        "processos produtivos regionais, eliminando gargalos tecnológicos que "
        "impedem a inovação e o crescimento econômico de pequeno e médio porte"),
    (16, "Fortalecer a transparência, o combate à corrupção e a participação social "
         "nas instituições, eliminando obstáculos informacionais ou burocráticos que "
         "afastam o cidadão do acesso pleno à justiça e ao controle público."),
)  # fmt: skip
# Desafios do Apêndice A (p. 14–19) por curso: (ODS principal, texto). Desafio com
# duas ODS fica na principal e cita a outra no texto (D-03). Na Psicologia o PDF
# diz "ODS 4" e "ODS 5" com os títulos das ODS 9 e 16: vale o título.
CHALLENGES = {
    "Administração": _ENGINEERING_AND_BUSINESS,
    "Ciências Contábeis": _ENGINEERING_AND_BUSINESS,
    "Engenharia Civil": _ENGINEERING_AND_BUSINESS,
    "Agronomia": _AGRONOMY,
    "Zootecnia": _AGRONOMY,
    "Engenharia de Software": _SOFTWARE_AND_AI,
    "Inteligência Artificial": _SOFTWARE_AND_AI,
    "Arquitetura e Urbanismo": (
        (1, "Como a arquitetura pode se materializar em produtos acessíveis, "
            "replicáveis e economicamente viáveis que contribuam para a redução da "
            "pobreza e geração de renda?"),
        (3, "Como o espaço construído — ou os sistemas espaciais — podem atuar como "
            "agentes ativos na promoção da saúde e do bem-estar coletivo?"),
        (9, "Como a arquitetura pode desenvolver produtos, sistema construtivo ou "
            "microinfraestrutura inovadora, economicamente viável e replicável, que "
            "fortaleça a produção local, a infraestrutura comunitária, ou a inovação "
            "aplicada à realidade regional."),
    ),
    "Biomedicina": (
        (3, "Propor a correlação entre o saneamento precário e a incidência de "
            "doenças negligenciadas e infecções comuns, avaliando o impacto da "
            "contaminação ambiental em espaços públicos como lagos, praias e "
            "parques."),
        (9, "Investigar a biodiversidade do Cerrado em busca de novos compostos "
            "bioativos que apresentem potencial antimicrobiano relevante, visando o "
            "desenvolvimento de alternativas terapêuticas inovadoras e o "
            "aproveitamento sustentável dos recursos naturais do cerrado "
            "brasileiro."),
    ),
    "Farmácia": (
        (3, "Propor para os métodos de descarte e armazenamento doméstico de "
            "medicamentos, estabelecendo estratégias educativas para mitigar a "
            "automedicação e o uso irracional de fármacos."),
        (9, "Criar formulações de alimentos funcionais e fitoterápicos através da "
            "bioprospecção de espécies nativas do bioma Cerrado, visando o "
            "isolamento de compostos bioativos que promovam benefícios terapêuticos "
            "e auxiliem na manutenção da saúde e prevenção de patologias."),
    ),
    "Terapia Ocupacional": (
        (1, "Desenvolver uma solução inovadora que promova geração de renda, "
            "qualificação profissional ou inclusão produtiva para populações em "
            "situação de vulnerabilidade social, utilizando recursos locais e "
            "estratégias sustentáveis."),
        (3, "Desenvolver uma proposta inovadora que fortaleça a promoção da saúde, a "
            "prevenção de doenças ou o bem-estar físico e emocional, com foco em "
            "populações vulneráveis ou territórios com baixa cobertura "
            "assistencial."),
        (9, "Desenvolver ferramentas que melhorem a acessibilidade e a qualidade de "
            "vida em ambientes urbanos, com foco em pessoas com mobilidade reduzida "
            "ou deficiência."),
        (16, "Desenvolver uma estratégia ou ferramenta que promova cultura de paz, "
             "participação social, acesso à informação ou fortalecimento de "
             "instituições comunitárias em contextos de vulnerabilidade."),
    ),
    "Direito": (
        (16, "Como estruturar critérios jurídicos para distinguir conflitos que "
             "exigem tutela judicial daqueles passíveis de solução extrajudicial, de "
             "modo a otimizar a resolução de demandas envolvendo direitos "
             "disponíveis e indisponíveis e promover a efetiva pacificação social?"),
        (16, "Quais são as principais barreiras de acesso à justiça enfrentadas por "
             "grupos vulneráveis em Palmas e como o sistema jurídico pode ser "
             "estruturado para promover inclusão social e efetiva garantia de "
             "direitos?"),
        (16, "Os estudantes devem analisar um problema urbano de Palmas — como "
             "mobilidade, ocupação do solo, gestão de resíduos ou preservação das "
             "áreas verdes — e propor uma solução jurídica viável, fundamentada em "
             "legislação municipal, estadual e federal."),
    ),
    "Enfermagem": (
        (1, "Desenvolver uma solução tecnológica, produto ou modelo de negócio "
            "inovador que contribua para reduzir os impactos da pobreza na saúde, "
            "ampliando acesso a serviços essenciais, educação em saúde ou "
            "oportunidades de geração de renda."),
        (2, "Criar uma solução inovadora que utilize tecnologia, automação, educação "
            "digital ou modelos sustentáveis para reduzir a insegurança alimentar e "
            "promover alimentação saudável em populações vulneráveis."),
        (3, "Criar uma solução inovadora que prepare comunidades ou instituições de "
            "saúde para enfrentar impactos das mudanças climáticas, como ondas de "
            "calor, surtos de doenças emergentes ou desastres ambientais."),
        (9, "Desenvolver um produto, sistema, protótipo ou modelo de negócio "
            "inovador que integre tecnologia, sustentabilidade e impacto social, com "
            "potencial de mercado e viabilidade econômica.\n\n"
            "Também ODS 3 – Saúde e Bem-Estar."),
    ),
    "Psicologia": (
        (1, _PSYCHOLOGY + "desenvolver projetos e ações que reconheçam e fortaleçam "
            "estratégias coletivas de sustento da vida, organização econômica e "
            "cuidado mútuo nos territórios, sem abordagens assistencialistas ou "
            "centradas em carências individuais."),
        (2, _PSYCHOLOGY + "criar estratégias que incentivem mudanças "
            "comportamentais e culturais voltadas ao consumo consciente, à "
            "sustentabilidade e ao fortalecimento de redes locais de produção e "
            "cuidado ambiental."),
        (3, _PSYCHOLOGY + "elaborar projetos de promoção e prevenção em saúde "
            "mental que ampliem o acesso ao cuidado, fortaleçam vínculos "
            "comunitários e valorizem práticas coletivas de bem-estar."),
        (9, _PSYCHOLOGY + "propor estratégias que contribuam para a construção de "
            "ambientes organizacionais e produtivos mais éticos, colaborativos e com "
            "relações de trabalho saudáveis pautados no respeito e na valorização "
            "das pessoas."),
        (16, _PSYCHOLOGY + "propor intervenções que promovam cultura de direitos, "
             "enfrentamento das violências e fortalecimento de vínculos comunitários "
             "e institucionais."),
    ),
    "Medicina Veterinária": (
        (2, "Criar dispositivos ou métodos de baixo custo que aumentem a eficiência "
            "produtiva de pequenos produtores, gerando renda e autonomia econômica "
            "para comunidades vulneráveis.\n\n"
            "Também ODS 1 – Erradicação da Pobreza."),
        (2, "Desenvolver protótipos acessíveis voltados à conservação de alimentos ou "
            "à suplementação animal, que contribuam para o aumento da produção, a "
            "redução de perdas e para a agropecuária sustentável, especialmente em "
            "sistemas de pequena escala."),
        (3, "Desenvolver soluções inovadoras que possibilitem o monitoramento, a "
            "prevenção e/ou a promoção da saúde e do bem-estar animal em diferentes "
            "contextos, como clínicas, domicílios e propriedades rurais."),
    ),
}  # fmt: skip
# Etapas do Cap. VIII (Quadro 2). A Entrega Preliminar é marco presencial, sem
# entrega digital (D-06): não vira etapa.
FORMATION, IDEA, PROTOTYPE, PITCH, FINAL = (
    "Formação de equipes",
    "Ideia do projeto",
    "Protótipo do projeto (parcial)",
    "Momento final (pitch)",
    "Apresentação final",
)
# Textos do Canvas e da SWOT, sorteados por entrega. {p} é o título do projeto.
CANVAS_TEXTS = {
    "value_propositions": (
        "{p} reduz o tempo de resposta a problemas que hoje levam semanas.",
        "Informação confiável e gratuita, na linguagem de quem usa.",
        "Menos custo e menos deslocamento para resolver o mesmo problema.",
        "Acompanhamento em tempo real com alertas pelo celular.",
        "Une quem oferece e quem precisa do serviço num só lugar.",
    ),
    "key_partnerships": (
        "Prefeitura de Palmas, Sebrae Tocantins e a universidade.",
        "Associações de moradores e cooperativas da região.",
        "Unidades básicas de saúde e escolas estaduais.",
        "Empresas de tecnologia do polo local.",
    ),
    "target_audience": (
        "Moradores atendidos pelo projeto {p} que têm pouco acesso a serviços.",
        "Pequenos produtores e cooperativas da região que hoje não usam tecnologia.",
        "Escolas públicas e famílias de baixa renda do município.",
        "Idosos e cuidadores que dependem de atendimento contínuo.",
    ),
    "channels_relationships": (
        "Aplicativo para celular, com suporte por mensagem às comunidades.",
        "Oficinas nas escolas e visitas periódicas para ouvir sugestões.",
        "Site responsivo e comunidade de usuários que compartilha resultados.",
    ),
    "key_activities_resources": (
        "Manter a plataforma com a equipe dos cursos e mentoria dos professores.",
        "Coletar dados em campo com sensores de baixo custo e voluntários.",
        "Capacitar usuários usando o aplicativo desenvolvido pela equipe.",
    ),
    "costs_sustainability": (
        "Hospedagem e deslocamento, pagos por convênio com a prefeitura.",
        "Material das oficinas, coberto por patrocínio de empresas locais.",
        "Suporte técnico, mantido por assinatura de instituições.",
    ),
}  # fmt: skip
SWOT_TEXTS = {
    "strengths": (
        "Equipe com cursos complementares", "Baixo custo de implantação",
        "Apoio dos professores orientadores", "Protótipo já testado com usuários",
        "Conhecimento da realidade local", "Solução simples de usar",
    ),
    "weaknesses": (
        "Pouca experiência em gestão", "Depende de internet nas comunidades",
        "Equipe pequena para a manutenção", "Ainda sem fonte de receita fixa",
        "Dados iniciais incompletos", "Prazo curto para validar com usuários",
    ),
    "opportunities": (
        "Editais de inovação abertos", "Interesse da prefeitura no tema",
        "Crescimento do uso de celular no interior", "Parcerias com empresas locais",
        "Políticas públicas alinhadas às ODS", "Pouca concorrência na região",
    ),
    "threats": (
        "Mudança de gestão municipal", "Concorrentes com mais recursos",
        "Resistência dos usuários à tecnologia", "Corte de verbas públicas",
        "Instabilidade da conexão em áreas rurais", "Exigências da LGPD",
    ),
}  # fmt: skip
ABOUT_TEXTS = (
    "Gosto de programar e quero aplicar o que aprendo em problemas reais.",
    "Tenho experiência com design de interfaces e pesquisa com usuários.",
    "Busco uma equipe para desenvolver um projeto de impacto social.",
    "Já participei de um hackathon e gosto de apresentar ideias.",
    "Trabalho no comércio e entendo bem as dificuldades de quem empreende.",
    "Curto análise de dados e planilhas; posso cuidar dos números do projeto.",
    "Moro no interior e conheço de perto os problemas do campo.",
)
PROBLEMS = (
    "Sem uma solução como {p}, as famílias andam longe atrás do serviço.",
    "Falta informação organizada sobre o tema, e as decisões são tomadas no escuro.",
    "O atendimento atual é lento e deixa de fora quem mora longe do centro.",
    "Os dados existem, mas ficam espalhados e ninguém consegue usá-los.",
    "O custo da solução comercial é alto demais para a comunidade.",
)
METHODOLOGIES = (
    "Entrevistas com o público, protótipo em papel, versão digital e teste piloto.",
    "Ciclos quinzenais: levantar requisitos, construir, testar com usuários e ajustar.",
    "Diagnóstico em campo, oficina de cocriação e validação com indicadores.",
    "Revisão de literatura, desenho da solução e piloto em uma escola parceira.",
)
PROJECT_AUDIENCES = (
    "Agricultores familiares", "Estudantes da rede pública", "Idosos e cuidadores",
    "Moradores da periferia", "Pequenos empreendedores", "Comunidades ribeirinhas",
)  # fmt: skip
LOCATIONS = (
    "Palmas (TO)", "Porto Nacional (TO)", "Paraíso do Tocantins (TO)",
    "Gurupi (TO)", "Araguaína (TO)", "Zona rural de Palmas (TO)",
)  # fmt: skip
# Vídeos de orientação por etapa (RF07); a final fica sem vídeo. Vídeos públicos do
# YouTube conferidos em 10/12/2026 (título e canal); troque pelos da coordenação.
_YT = "https://www.youtube.com/watch?v="
STAGE_VIDEOS = {
    FORMATION: [
        ("Conheça os 17 Objetivos de Desenvolvimento Sustentável", _YT + "_3ejiX6AvLY"),
        ("Aprendendo a trabalhar em equipe", _YT + "A80JamGnrYE"),
    ],
    IDEA: [
        ("Sebrae Canvas: crie o seu modelo de negócios", _YT + "fkxRC0_x48E"),
        (
            "Como preencher o Canvas e construir um modelo de negócios",
            _YT + "DNCqI9n3lMw",
        ),
    ],
    PROTOTYPE: [("Análise SWOT na prática", _YT + "fcb_ldqnlX8")],
    PITCH: [
        ("Como fazer um bom pitch (Empreende Sebrae)", _YT + "PuODtHM-iWI"),
        ("Cinco dicas para fazer o pitch perfeito", _YT + "eLJb10OKQzE"),
    ],
}
TICKET_SUBJECTS = (
    "Não consigo enviar a entrega",
    "Convite da equipe não aparece",
    "Erro ao abrir o comprovante",
    "Nota da etapa não apareceu",
    "Quero trocar de equipe",
    "Professor não consegue avaliar meu projeto",
    "Dúvida sobre o prazo de formação",
    "Arquivo maior que o limite",
)


@dataclass
class Entry:
    """Equipe montada pela carga, com o projeto e os integrantes ativos."""

    team: Team
    project: Project
    members: list[Student]
    quality: float
    left: list[Student] = field(default_factory=list)

    @property
    def leader(self) -> Student:
        return self.members[0]


class Command(BaseCommand):
    help = (
        "Monta o banco de homologação: vários cursos e períodos, edições "
        "encerradas, a vigente e uma em configuração, com casos de borda."
    )

    def add_arguments(self, parser):
        parser.add_argument("--password", required=True, help="Senha de todos.")
        parser.add_argument(
            "--students-per-course",
            type=int,
            default=60,
            help="Alunos por curso (padrão 60; mínimo 10).",
        )
        parser.add_argument(
            "--seed", type=int, default=2026, help="Semente: mesma carga sempre."
        )

    def handle(self, *args, password, students_per_course, seed, **options):
        # Senha conhecida por todos: só em desenvolvimento ou homologação.
        if not (settings.DEBUG or settings.ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES):
            raise CommandError(
                "seed_homologacao só roda com DEBUG=True ou com "
                "ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES=True (homologação)."
            )
        if students_per_course < 10:
            raise CommandError("Use pelo menos 10 alunos por curso.")
        if Edition.objects.exists():
            raise CommandError(
                "O banco já tem edição. Rode num banco recém-migrado "
                "(apague o banco, rode migrate e depois este comando)."
            )

        with transaction.atomic():
            seeder = Seeder(random.Random(seed), password, students_per_course)
            accounts = seeder.run()

        self.stdout.write(self.style.SUCCESS("Banco de homologação montado."))
        for label, model in (
            ("alunos", Student),
            ("professores", Teacher),
            ("avaliadores externos", ExternalReviewer),
            ("edições", Edition),
            ("equipes", Team),
            ("versões de entrega", SubmissionVersion),
            ("avaliações", Evaluation),
            ("resultados", ProjectResult),
            ("notificações", Notification),
            ("chamados", SupportTicket),
        ):
            self.stdout.write(f"  {model.objects.count():>6} {label}")
        self.stdout.write("\nContas para os testes (todas com a mesma senha):")
        for label, email in accounts.items():
            self.stdout.write(f"  {label:<55} {email}")


class Seeder:
    def __init__(self, rng: random.Random, password: str, per_course: int):
        self.rng = rng
        self.password_hash = make_password(password)
        self.per_course = per_course
        self.now = timezone.now()
        self.emails: set[str] = set()
        self.codes: set[str] = set()
        self.accounts: dict[str, str] = {}

    # Pessoas -----------------------------------------------------------------

    def run(self) -> dict[str, str]:
        self.courses = list(Course.objects.filter(active=True).order_by("name"))
        self.sdgs = list(Sdg.objects.filter(active=True, number__in=REGULATION_SDGS))
        if not self.courses or len(self.sdgs) != len(REGULATION_SDGS):
            raise CommandError("Faltam cursos ou ODS: rode o migrate antes.")
        missing = [c.name for c in self.courses if c.name not in CHALLENGES]
        if missing:
            raise CommandError(f"Curso sem desafio no regulamento: {missing}.")
        EmailDomain.objects.get_or_create(
            name=STUDENT_DOMAIN, defaults={"role": UserRole.STUDENT}
        )
        EmailDomain.objects.get_or_create(
            name=TEACHER_DOMAIN, defaults={"role": UserRole.TEACHER}
        )
        self.admin = self._admin("admin@desafiox.local", "Administrador")
        self._admin("coordenacao@desafiox.local", "Coordenação do Desafio X")
        self.accounts["Admin"] = self.admin.email
        self.accounts["Admin (coordenação)"] = "coordenacao@desafiox.local"
        self.students = self._students()
        self.teachers_by_course = self._teachers()
        self.reviewers = self._reviewers()

        year, semester = self.now.year, 1 if self.now.month <= 6 else 2
        current_base = self.now - 80 * DAY
        third = self._previous(year, semester)
        second = self._previous(*third)
        first = self._previous(*second)
        n = CURRENT_EDITION_NUMBER
        self._closed_edition(n - 3, *first, current_base - 546 * DAY)
        self._closed_edition(n - 2, *second, current_base - 364 * DAY)
        self._closed_edition(n - 1, *third, current_base - 182 * DAY)
        self._current_edition(n, year, semester, current_base)
        self._setup_edition(n + 1, *self._next(year, semester))
        self._support_tickets()
        # Termos já aceitos: as contas de teste não caem na tela de aceite.
        for user in User.objects.filter(email__in=self.emails):
            accept_terms(actor=user, version=TERMS_VERSION)
        return self.accounts

    def _admin(self, email: str, name: str) -> User:
        user, _ = User.objects.get_or_create(
            email=email,
            defaults={
                "name": name,
                "role": UserRole.ADMIN,
                "is_active": True,
                "email_confirmed": True,
            },
        )
        user.password = self.password_hash
        user.save(update_fields=["password"])
        self.emails.add(email)
        return user

    def _person(self, domain: str, role: str) -> User:
        first = self.rng.choice(FIRST_NAMES)
        middle, last = self.rng.sample(LAST_NAMES, 2)
        base = _ascii(f"{first}.{last}").lower()
        email, n = f"{base}@{domain}", 1
        while email in self.emails:
            n += 1
            email = f"{base}{n}@{domain}"
        self.emails.add(email)
        return User(
            email=email,
            name=f"{first} {middle} {last}",
            role=role,
            is_active=True,
            email_confirmed=True,
            password=self.password_hash,
        )

    def _students(self) -> list[Student]:
        users, students = [], []
        for index, course in enumerate(self.courses, start=1):
            for i in range(self.per_course):
                user = self._person(STUDENT_DOMAIN, UserRole.STUDENT)
                term = 1 + i % course.term_count  # todos os períodos do curso
                entry_year = self.now.year - (term - 1) // 2
                users.append(user)
                students.append(
                    Student(
                        user=user,
                        course=course,
                        term=term,
                        registration_number=f"{entry_year}{index:02d}{i:04d}",
                        # Um em cada três sem apresentação, o caso do campo vazio.
                        about=ABOUT_TEXTS[(index + i) % len(ABOUT_TEXTS)]
                        if i % 3
                        else "",
                    )
                )
        User.objects.bulk_create(users)
        return Student.objects.bulk_create(students)

    def _teachers(self) -> dict[int, list[Teacher]]:
        by_course: dict[int, list[Teacher]] = {c.pk: [] for c in self.courses}
        links = []
        for course in self.courses:
            for n in range(3):
                user = self._person(TEACHER_DOMAIN, UserRole.TEACHER)
                user.save()
                teacher = Teacher.objects.create(user=user)
                by_course[course.pk].append(teacher)
                # O primeiro coordena o curso (RF40); o último curso fica sem.
                links.append(
                    TeacherCourse(
                        teacher=teacher,
                        course=course,
                        is_coordinator=n == 0 and course != self.courses[-1],
                    )
                )
        # Alguns professores dão aula em dois cursos (RF10).
        for course, other in list(zip(self.courses, self.courses[1:], strict=False))[
            :5
        ]:
            teacher = by_course[course.pk][0]
            by_course[other.pk].append(teacher)
            links.append(TeacherCourse(teacher=teacher, course=other))
        TeacherCourse.objects.bulk_create(links)
        shared = by_course[self.courses[0].pk][0]
        self.accounts["Professor em dois cursos"] = shared.user.email
        self.accounts["Professor coordenador de curso"] = by_course[self.courses[1].pk][
            0
        ].user.email
        self.accounts["Professor com avaliações a fazer (edição vigente)"] = by_course[
            self.courses[1].pk
        ][1].user.email
        return by_course

    def _reviewers(self) -> list[ExternalReviewer]:
        reviewers = []
        for i in range(12):
            institution, domain = INSTITUTIONS[i % len(INSTITUTIONS)]
            user = self._person(domain, UserRole.EXTERNAL_REVIEWER)
            user.save()
            reviewers.append(
                ExternalReviewer.objects.create(user=user, institution=institution)
            )
        return reviewers

    # Edições -----------------------------------------------------------------

    @staticmethod
    def _previous(year: int, semester: int) -> tuple[int, int]:
        return (year, 1) if semester == 2 else (year - 1, 2)

    @staticmethod
    def _next(year: int, semester: int) -> tuple[int, int]:
        return (year, 2) if semester == 1 else (year + 1, 1)

    def _edition(self, number, year, semester, base, status=EditionStatus.PUBLISHED):
        edition = Edition.objects.create(
            year=year,
            semester=semester,
            name=f"Desafio X — {number}ª edição",
            status=status,
            # shortcut: sem link, o front esconde "Baixar edital"; o PDF real
            # exige o arquivo no servidor (não está no git nem na imagem).
            regulation_url="",
            published_at=base - 7 * DAY if status != EditionStatus.SETUP else None,
        )
        EditionSdg.objects.bulk_create(
            EditionSdg(edition=edition, sdg=sdg) for sdg in self.sdgs
        )
        # As mesmas categorias e critérios que create_edition cadastra.
        categories = Category.objects.bulk_create(
            Category(edition=edition, name=name) for name in DEFAULT_CATEGORIES
        )
        criteria = Criterion.objects.bulk_create(
            Criterion(edition=edition, name=name, tiebreak_order=order, rubric=rubric)
            for name, order, rubric in DEFAULT_CRITERIA
        )
        return edition, categories, criteria

    def _challenges(self, edition) -> dict[int, list[Challenge]]:
        sdg_by_number = {sdg.number: sdg for sdg in self.sdgs}
        return {
            course.pk: Challenge.objects.bulk_create(
                Challenge(
                    edition=edition,
                    course=course,
                    sdg=sdg_by_number[number],
                    description=text,
                )
                for number, text in CHALLENGES[course.name]
            )
            for course in self.courses
        }

    def _stages(self, edition, base, criteria) -> list[Stage]:
        """Formação, três entregas pontuadas (3 + 4 + 3 = 10) e a final."""
        # Cada etapa começa no dia seguinte ao fim da anterior, como pede a
        # cronologia da tela de etapas (comparação por dia).
        plan = (
            (StageKind.FORMATION, FORMATION, 0, 30, None, None, 1),
            (StageKind.SUBMISSION, IDEA, 31, 60, 30, "3.00", 2),
            (StageKind.SUBMISSION, PROTOTYPE, 61, 90, 30, "4.00", 2),
            (StageKind.SUBMISSION, PITCH, 91, 120, 30, "3.00", 1),
            (StageKind.FINAL, FINAL, 155, 156, None, None, 1),
        )
        stages = []
        for order, (kind, name, start, end, review, score, minimum) in enumerate(
            plan, start=1
        ):
            stages.append(
                Stage.objects.create(
                    edition=edition,
                    order=order,
                    name=name,
                    kind=kind,
                    starts_at=base + start * DAY,
                    ends_at=base + end * DAY,
                    evaluation_ends_at=base + (end + review) * DAY if review else None,
                    scored=score is not None,
                    max_score=Decimal(score) if score else None,
                    min_evaluations=minimum,
                )
            )
        for stage in stages:
            set_stage_videos(
                actor=self.admin,
                stage=stage,
                videos=[
                    {"title": title, "url": url}
                    for title, url in STAGE_VIDEOS.get(stage.name, [])
                ],
            )
        ideation, prototype, pitch = stages[1:4]
        StageSubmissionField.objects.bulk_create(
            [
                StageSubmissionField(
                    stage=ideation,
                    kind=FieldKind.LINK,
                    label="Proposta (texto ou esboço, com cronograma e orçamento)",
                ),
                StageSubmissionField(stage=ideation, kind=FieldKind.CANVAS),
                StageSubmissionField(
                    stage=prototype,
                    kind=FieldKind.LINK,
                    label="Vídeo do protótipo (2 a 5 min)",
                ),
                StageSubmissionField(stage=prototype, kind=FieldKind.SWOT),
                StageSubmissionField(
                    stage=prototype,
                    kind=FieldKind.FILE,
                    label="Relatório técnico",
                    required=False,
                    formats="pdf",
                    max_size_mb=10,
                ),
                StageSubmissionField(
                    stage=pitch, kind=FieldKind.LINK, label="Vídeo do pitch (até 5 min)"
                ),
                StageSubmissionField(
                    stage=pitch,
                    kind=FieldKind.FILE,
                    label="Slides",
                    required=False,
                    formats="pdf,pptx",
                    max_size_mb=20,
                ),
            ]
        )
        StageCriterion.objects.bulk_create(
            StageCriterion(stage=stage, criterion=criterion, max_score=Decimal(10))
            for stage in (ideation, prototype, pitch)
            for criterion in criteria
        )
        return stages

    def _reviewer_links(self, edition, count: int, scoped: int = 0):
        reviewers = self.rng.sample(self.reviewers, count)
        EditionReviewer.objects.bulk_create(
            EditionReviewer(
                edition=edition,
                reviewer=reviewer,
                course=self.courses[i] if i < scoped else None,
            )
            for i, reviewer in enumerate(reviewers)
        )
        return reviewers

    def _final_form(self, edition, published: bool) -> FinalForm:
        form = FinalForm.objects.create(
            edition=edition, title="Avaliação da banca", published=published
        )
        questions = [
            ("Inovação e originalidade da solução", QuestionKind.SCORE),
            ("Viabilidade de implantação", QuestionKind.SCORE),
            ("Qualidade da apresentação", QuestionKind.SCORE),
            ("Comentário geral para a equipe", QuestionKind.TEXT),
        ]
        FinalQuestion.objects.bulk_create(
            FinalQuestion(
                form=form,
                order=order,
                prompt=prompt,
                kind=kind,
                max_score=Decimal(10) if kind == QuestionKind.SCORE else None,
            )
            for order, (prompt, kind) in enumerate(questions, start=1)
        )
        return form

    # Equipes e projetos ------------------------------------------------------

    def _code(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        while True:
            code = "".join(self.rng.choice(alphabet) for _ in range(6))
            if code not in self.codes:
                self.codes.add(code)
                return code

    def _teams(self, edition, base, challenges, categories, share) -> list[Entry]:
        """Equipes de 3 a 5 alunos de cursos misturados; o líder define o desafio."""
        pool = self.rng.sample(self.students, int(len(self.students) * share))
        groups = []
        while len(pool) >= 3:
            size = self.rng.randint(edition.min_members, edition.max_members)
            groups.append(pool[:size])
            pool = pool[size:]

        titles: set[str] = set()
        entries = []
        for i, members in enumerate(groups):
            team = Team(
                edition=edition,
                name=f"{self.rng.choice(TEAM_WORDS)} {i + 1}",
                code=self._code(),
                situation=TeamSituation.COMPLETE,
            )
            challenge = self.rng.choice(challenges[members[0].course_id])
            title = " ".join(
                (
                    self.rng.choice(TITLE_PREFIXES),
                    self.rng.choice(TITLE_SUBJECTS),
                    self.rng.choice(TITLE_AUDIENCES),
                )
            )
            if title in titles:
                title = f"{title} — {team.code}"
            titles.add(title)
            # Gerador próprio por projeto, como em _item: não muda o resto da carga.
            detail = random.Random(title)
            advisor = detail.choice(self.teachers_by_course[challenge.course_id]).user
            advisor = advisor if detail.random() < 0.7 else None
            project = Project(
                team=team,
                edition=edition,
                title=title,
                summary=(
                    f"{title} é uma proposta da equipe {team.name} para o desafio "
                    f"de {challenge.course.name}, com foco na ODS "
                    f"{challenge.sdg.number}."
                ),
                objective="Validar a solução com o público-alvo até o fim da edição.",
                problem=detail.choice(PROBLEMS).format(p=title),
                methodology=detail.choice(METHODOLOGIES),
                target_audience=detail.choice(PROJECT_AUDIENCES),
                location=detail.choice(LOCATIONS),
                advisor_name=advisor.name if advisor else "",
                advisor_email=advisor.email if advisor else "",
                reference_url=f"https://desafiox.local/referencias/{team.code.lower()}"
                if detail.random() < 0.5
                else "",
                # Depois da entrada do líder (até o 20º dia) e antes da dissolução
                # das equipes desfeitas (29º dia), dentro da formação.
                declaration_accepted_at=base + detail.uniform(20, 28) * DAY,
                declaration_accepted_by=members[0].user,
                challenge=challenge,
                category=self.rng.choice(categories),
            )
            entries.append(
                Entry(team, project, members, quality=self.rng.uniform(4.5, 9.8))
            )

        Team.objects.bulk_create(e.team for e in entries)
        for entry in entries:
            entry.project.team = entry.team
        Project.objects.bulk_create(e.project for e in entries)
        TeamMember.objects.bulk_create(
            TeamMember(
                team=e.team,
                edition=edition,
                student=student,
                role=MemberRole.LEADER if n == 0 else MemberRole.MEMBER,
                joined_at=base + self.rng.uniform(0, 20) * DAY,
            )
            for e in entries
            for n, student in enumerate(e.members)
        )
        return entries

    def _disqualify(self, entry: Entry, when, reason: str) -> None:
        team = entry.team
        team.status = TeamStatus.DISQUALIFIED
        team.disqualification_reason = reason
        team.disqualified_at = when
        team.disqualified_by = self.admin
        team.save()
        entry.project.status = ProjectStatus.DISQUALIFIED
        entry.project.save(update_fields=["status", "updated_at"])

    # Entregas e avaliações ---------------------------------------------------

    def _deliver(self, entry: Entry, stage: Stage, start, end, versions: int):
        submission = Submission.objects.create(project=entry.project, stage=stage)
        fields = list(stage.submission_fields.exclude(kind=FieldKind.FILE))
        times = sorted(
            start + (end - start) * self.rng.random() for _ in range(versions)
        )
        for number, submitted_at in enumerate(times, start=1):
            version = SubmissionVersion.objects.create(
                submission=submission,
                number=number,
                submitted_by=entry.leader,
                submitted_at=submitted_at,
                notes="Versão revisada após a mentoria." if number > 1 else "",
            )
            SubmissionItem.objects.bulk_create(
                self._item(version, f, entry, number) for f in fields
            )
            SubmissionReceipt.objects.create(version=version, generated_at=submitted_at)
        return submission

    def _item(self, version, field_, entry, number) -> SubmissionItem:
        code = entry.team.code.lower()
        if field_.kind == FieldKind.LINK:
            return SubmissionItem(
                version=version,
                field=field_,
                kind=FieldKind.LINK,
                link=f"https://desafiox.local/demo/{code}/{field_.stage_id}/v{number}",
            )
        # Gerador próprio por item: sortear no self.rng mudaria o resto da carga
        # (equipes e contas do documento de testes).
        rng = random.Random(f"{entry.project.pk}-{field_.pk}-{number}")
        if field_.kind == FieldKind.CANVAS:
            content = {
                block: rng.choice(CANVAS_TEXTS[block]).format(p=entry.project.title)
                for block in CANVAS_BLOCKS
            }
        else:
            content = {
                quadrant: rng.sample(SWOT_TEXTS[quadrant], rng.randint(2, 4))
                for quadrant in SWOT_QUADRANTS
            }
        return SubmissionItem(
            version=version, field=field_, kind=field_.kind, content=content
        )

    def _points(self, quality: float) -> Decimal:
        value = min(10.0, max(0.0, self.rng.gauss(quality, 1.0)))
        return Decimal(round(value * 2) / 2).quantize(Decimal("0.01"))

    def _evaluate(self, entry, stage, teacher, finalized: bool) -> Evaluation:
        when = stage.ends_at + self.rng.uniform(1, 20) * DAY
        evaluation = Evaluation.objects.create(
            project=entry.project,
            stage=stage,
            teacher=teacher,
            comment="Boa evolução; detalhar o modelo de negócio.",
            status=EvaluationStatus.FINALIZED if finalized else EvaluationStatus.DRAFT,
            finalized_at=when if finalized else None,
        )
        EvaluationItem.objects.bulk_create(
            EvaluationItem(
                evaluation=evaluation,
                stage_criterion=link,
                points=self._points(entry.quality),
            )
            for link in stage.criterion_links.all()
        )
        return evaluation

    def _assign_evaluators(self, edition) -> dict[int, list[Teacher]]:
        """Sorteia os avaliadores, como o comando faria; devolve os de cada projeto."""
        # Sorteio com semente própria: não muda o restante da carga.
        draw_evaluators(edition=edition, rng=random.Random(edition.pk))
        assigned = defaultdict(list)
        for link in (
            ProjectEvaluator.objects.filter(
                project__edition=edition, removed_at__isnull=True
            )
            .select_related("teacher")
            .order_by("pk")
        ):
            assigned[link.project_id].append(link.teacher)
        return assigned

    def _course_teachers(self, entry: Entry) -> list[Teacher]:
        return self.teachers_by_course[entry.project.challenge.course_id]

    # Edição encerrada --------------------------------------------------------

    def _closed_edition(self, number, year, semester, base) -> None:
        """Ciclo completo, do cadastro à homologação, e depois encerrada."""
        edition, categories, criteria = self._edition(number, year, semester, base)
        challenges = self._challenges(edition)
        stages = self._stages(edition, base, criteria)
        entries = self._teams(edition, base, challenges, categories, share=0.75)
        for entry in entries[-2:]:
            self._disqualify(
                entry,
                base + 40 * DAY,
                "Plágio comprovado na entrega da ideia do projeto.",
            )
        active = entries[:-2]
        # Sorteio antes das notas: cada professor avalia os projetos dele (RF37).
        evaluators = self._assign_evaluators(edition)
        for entry in active:
            entry.project.status = ProjectStatus.COMPLETED
            entry.project.save(update_fields=["status", "updated_at"])
            for stage in stages[1:4]:
                if self.rng.random() < 0.04:
                    continue  # sem entrega: nota zero abaixo
                self._deliver(
                    entry, stage, stage.starts_at, stage.ends_at, self.rng.randint(1, 2)
                )
                for teacher in evaluators[entry.project.pk]:
                    self._evaluate(entry, stage, teacher, finalized=True)
                recalculate_stage_score(project=entry.project, stage=stage)
        for entry in active:
            for stage in stages[1:4]:
                apply_zero_for_missing_submission(project=entry.project, stage=stage)

        calculate_results(actor=self.admin, edition=edition)
        select_finalists(actor=self.admin, edition=edition)
        reviewers = self._reviewer_links(edition, 6)
        form = self._final_form(edition, published=True)
        finalists = ProjectResult.objects.filter(
            project__edition=edition, finalist=True
        ).values_list("project_id", flat=True)
        quality = {e.project.pk: e.quality for e in entries}
        for project_id in finalists:
            for reviewer in self.rng.sample(reviewers, 2):
                self._final_evaluation(
                    project_id, reviewer, form, quality[project_id], stages[4]
                )
        compute_awards(actor=self.admin, edition=edition)
        approve_finalists(actor=self.admin, edition=edition)
        edition.status = EditionStatus.CLOSED
        edition.closed_at = base + 160 * DAY
        edition.save(update_fields=["status", "closed_at", "updated_at"])

        winner = (
            ProjectResult.objects.filter(project__edition=edition, award=1)
            .select_related("project__team")
            .first()
        )
        if winner:
            leader = winner.project.team.members.get(role=MemberRole.LEADER)
            self.accounts[f"Aluno de projeto premiado ({edition})"] = (
                leader.student.user.email
            )
        self.accounts[f"Avaliador externo ({edition}, encerrada)"] = reviewers[
            0
        ].user.email

    def _final_evaluation(self, project_id, reviewer, form, quality, stage) -> None:
        evaluation = FinalEvaluation.objects.create(
            project_id=project_id,
            reviewer=reviewer,
            form=form,
            comment="Projeto consistente e bem apresentado.",
            status=FinalEvaluationStatus.EVALUATED,
            finalized_at=stage.ends_at,
        )
        FinalAnswer.objects.bulk_create(
            FinalAnswer(
                evaluation=evaluation,
                question=question,
                value=self._points(quality)
                if question.kind == QuestionKind.SCORE
                else None,
                text=""
                if question.kind == QuestionKind.SCORE
                else "Recomendo seguir com a validação em campo.",
            )
            for question in form.questions.all()
        )

    # Edição vigente ----------------------------------------------------------

    def _current_edition(self, number, year, semester, base) -> None:
        """Formação encerrada, ideação em avaliação, protótipo aberto, pitch futuro."""
        edition, categories, criteria = self._edition(number, year, semester, base)
        challenges = self._challenges(edition)
        stages = self._stages(edition, base, criteria)
        _formation, ideation, prototype, _pitch, _final = stages
        entries = self._teams(edition, base, challenges, categories, share=0.85)

        disbanded, disqualified = entries[-2:], entries[-5:-2]
        incomplete, regular = entries[-13:-5], entries[:-13]
        for entry in disbanded:
            entry.team.status = TeamStatus.DISBANDED
            entry.team.situation = None
            entry.team.save(update_fields=["status", "situation", "updated_at"])
            # Saída ainda na formação (RF23), depois de todas as entradas (até o 20º).
            entry.team.members.update(active=False, left_at=base + 29 * DAY)
            entry.left, entry.members = entry.members, []
        for entry in disqualified:
            self._disqualify(
                entry,
                self.now - 25 * DAY,
                "Integrantes não compareceram à mentoria obrigatória.",
            )
        for n, entry in enumerate(incomplete):
            # Dois integrantes e projeto sem categoria (metade também sem resumo).
            extra = entry.members[2:]
            entry.team.members.filter(student__in=extra).update(
                active=False, left_at=base + 25 * DAY
            )
            entry.members, entry.left = entry.members[:2], extra
            entry.team.situation = TeamSituation.INCOMPLETE
            entry.team.save(update_fields=["situation", "updated_at"])
            entry.project.category = None
            if n % 2:
                entry.project.summary = ""
            entry.project.save(update_fields=["category", "summary", "updated_at"])

        # Prorrogações: duas na ideação (prazo ainda aberto) e duas no protótipo.
        extended = {e.project.pk for e in regular[:2]}
        for entry, stage, until in (
            (regular[0], ideation, self.now + 3 * DAY),
            (regular[1], ideation, self.now + 3 * DAY),
            (regular[2], prototype, prototype.ends_at + 7 * DAY),
            (regular[3], prototype, prototype.ends_at + 7 * DAY),
        ):
            DeadlineExtension.objects.create(
                project=entry.project,
                stage=stage,
                ends_at=until,
                reason="Integrante hospitalizado durante o prazo.",
                granted_by=self.admin,
            )

        # Sorteio antes das notas, depois das desclassificações e dissoluções.
        evaluators = self._assign_evaluators(edition)
        # O sorteio equilibra a carga: com poucos alunos o 2º professor do curso
        # pode ficar sem projeto; a conta passa ao primeiro que recebeu algum.
        drawn = {t.pk for teachers in evaluators.values() for t in teachers}
        pending_teacher = next(
            (
                teachers[1]
                for teachers in (
                    self.teachers_by_course[c.pk] for c in self.courses[1:]
                )
                if teachers[1].pk in drawn
            ),
            self.teachers_by_course[self.courses[1].pk][1],
        )
        self.accounts["Professor com avaliações a fazer (edição vigente)"] = (
            pending_teacher.user.email
        )
        for i, entry in enumerate(regular):
            if entry.project.pk in extended or self.rng.random() < 0.1:
                continue  # sem entrega na ideação
            versions = self.rng.randint(1, 3)
            submission = self._deliver(
                entry, ideation, ideation.starts_at, ideation.ends_at, versions
            )
            if i % 15 == 0:
                # Versão depois do prazo: não vale, a anterior continua valendo.
                SubmissionVersion.objects.create(
                    submission=submission,
                    number=versions + 1,
                    submitted_by=entry.leader,
                    submitted_at=ideation.ends_at + timedelta(hours=2),
                    notes="Enviada depois do prazo.",
                )
            teachers = [t for t in evaluators[entry.project.pk] if t != pending_teacher]
            draw = self.rng.random()
            if draw < 0.6:
                chosen = self.rng.sample(teachers, min(2, len(teachers)))
                for teacher in chosen:
                    self._evaluate(entry, ideation, teacher, finalized=True)
            elif draw < 0.8:
                self._evaluate(entry, ideation, teachers[0], finalized=True)
            elif draw < 0.9:
                self._evaluate(entry, ideation, teachers[0], finalized=False)
            if Evaluation.objects.filter(
                project=entry.project, stage=ideation, status=EvaluationStatus.FINALIZED
            ).exists():
                recalculate_stage_score(project=entry.project, stage=ideation)
        for entry in regular + incomplete:
            apply_zero_for_missing_submission(project=entry.project, stage=ideation)

        for entry in regular:
            if self.rng.random() < 0.5:
                self._deliver(
                    entry,
                    prototype,
                    prototype.starts_at,
                    self.now,
                    self.rng.randint(1, 2),
                )

        reviewers = self._reviewer_links(edition, 8, scoped=2)
        self._final_form(edition, published=False)
        self._team_activity(edition, base, entries, regular, incomplete)

        leader, member = regular[5].leader, regular[5].members[1]
        self.accounts["Aluno líder de equipe completa"] = leader.user.email
        self.accounts["Aluno integrante (não líder)"] = member.user.email
        self.accounts["Aluno líder de equipe incompleta"] = incomplete[
            0
        ].leader.user.email
        self.accounts["Aluno de equipe desclassificada"] = disqualified[
            0
        ].leader.user.email
        self.accounts["Aluno com prorrogação na ideia do projeto"] = regular[
            0
        ].leader.user.email
        self.accounts["Avaliador externo da edição vigente"] = reviewers[-1].user.email

    def _team_activity(self, edition, base, entries, regular, incomplete) -> None:
        """Convites, pedidos de entrada e de liderança, saídas e observações."""
        in_team = set(
            TeamMember.objects.filter(edition=edition, active=True).values_list(
                "student_id", flat=True
            )
        )
        free = [s for s in self.students if s.pk not in in_team]
        self.rng.shuffle(free)
        open_teams = [e for e in regular if len(e.members) < edition.max_members]
        formation_end = base + 30 * DAY

        # Metade das equipes com vaga diz quais cursos procura.
        Team.wanted_courses.through.objects.bulk_create(
            Team.wanted_courses.through(team=entry.team, course=course)
            for entry in open_teams[::2]
            for course in random.Random(entry.team.code).sample(
                [
                    c
                    for c in self.courses
                    if c.pk not in {m.course_id for m in entry.members}
                ],
                2,
            )
        )

        # Quem saiu de uma equipe e hoje está sem equipe (histórico de saída).
        TeamMember.objects.bulk_create(
            TeamMember(
                team=entry.team,
                edition=edition,
                student=student,
                joined_at=base + 2 * DAY,
                left_at=base + 12 * DAY,
                active=False,
            )
            for entry, student in zip(open_teams[:6], free[:6], strict=False)
        )
        invited, requesting = free[6:26], free[26:46]
        invitations = [
            Invitation(team=self.rng.choice(open_teams).team, student=student)
            for student in invited
        ]
        invitations += [
            Invitation(
                team=self.rng.choice(open_teams).team,
                student=student,
                status=InvitationStatus.DECLINED,
                responded_at=base + 8 * DAY,
            )
            for student in free[46:52]
        ]
        Invitation.objects.bulk_create(invitations)
        Notification.objects.bulk_create(
            Notification(
                user=invitation.student.user,
                type=NotificationType.TEAM,
                title="Convite para equipe",
                message=f"A equipe {invitation.team.name} convidou você.",
            )
            for invitation in invitations
            if invitation.status == InvitationStatus.PENDING
        )
        JoinRequest.objects.bulk_create(
            JoinRequest(team=self.rng.choice(open_teams).team, student=student)
            for student in requesting
        )
        if invited:
            self.accounts["Aluno sem equipe com convite pendente"] = invited[
                0
            ].user.email
        if requesting:
            self.accounts["Aluno sem equipe com pedido de entrada"] = requesting[
                0
            ].user.email
        if len(free) > 52:
            self.accounts["Aluno sem equipe e sem pendências"] = free[-1].user.email

        # Pedidos de liderança: três pendentes e dois recusados pelo professor.
        # Pedido pendente só existe em equipe sem líder ativo (RF28): o líder
        # abandonou e o admin desativou a conta, como request_leadership exige.
        for n, entry in enumerate(regular[10:15]):
            pending = n < 3
            requester = entry.members[-1]
            if pending:
                User.objects.filter(
                    student__memberships__team=entry.team,
                    student__memberships__role=MemberRole.LEADER,
                    student__memberships__active=True,
                ).update(is_active=False)
            LeadershipRequest.objects.create(
                team=entry.team,
                requester=requester,
                justification="O líder não responde há três semanas.",
                status=RequestStatus.PENDING if pending else RequestStatus.REJECTED,
                teacher=None if pending else self._course_teachers(entry)[0],
                decision_justification=""
                if pending
                else "O líder voltou a participar.",
                decided_at=None if pending else formation_end + 5 * DAY,
            )
            if n == 0:
                self.accounts["Aluno com pedido de liderança pendente"] = (
                    requester.user.email
                )

        notes = []
        for entry in regular[:30]:
            leader = entry.team.members.get(role=MemberRole.LEADER, active=True)
            for member in entry.team.members.filter(
                active=True, role=MemberRole.MEMBER
            )[:2]:
                notes.append(
                    MemberNote(
                        member=member,
                        author=leader.student,
                        text="Participou de todas as reuniões e entregou sua parte.",
                    )
                )
        MemberNote.objects.bulk_create(notes)

    # Edição em configuração e suporte ----------------------------------------

    def _setup_edition(self, number, year, semester) -> None:
        """Configuração pela metade: publicar deve recusar e listar o que falta."""
        base = self.now + 90 * DAY
        edition, _categories, criteria = self._edition(
            number, year, semester, base, status=EditionStatus.SETUP
        )
        Stage.objects.create(
            edition=edition,
            order=1,
            name=FORMATION,
            kind=StageKind.FORMATION,
            starts_at=base,
            ends_at=base + 30 * DAY,
            scored=False,
        )
        stage = Stage.objects.create(
            edition=edition,
            order=2,
            name=IDEA,
            kind=StageKind.SUBMISSION,
            starts_at=base + 31 * DAY,
            ends_at=base + 60 * DAY,
            evaluation_ends_at=base + 75 * DAY,
            max_score=Decimal("4.00"),
        )
        StageCriterion.objects.bulk_create(
            StageCriterion(stage=stage, criterion=c, max_score=Decimal(10))
            for c in criteria
        )

    def _support_tickets(self) -> None:
        users = [s.user for s in self.rng.sample(self.students, 30)]
        users += [t.user for ts in self.teachers_by_course.values() for t in ts][:10]
        statuses = [
            SupportTicketStatus.OPEN,
            SupportTicketStatus.IN_PROGRESS,
            SupportTicketStatus.RESOLVED,
            SupportTicketStatus.CLOSED,
        ]
        tickets, opened = [], []
        for i, user in enumerate(users):
            status = statuses[i % len(statuses)]
            done = status in (SupportTicketStatus.RESOLVED, SupportTicketStatus.CLOSED)
            opened.append(self.now - self.rng.uniform(1, 60) * DAY)
            tickets.append(
                SupportTicket(
                    requester=user,
                    assigned_to=self.admin
                    if status != SupportTicketStatus.OPEN
                    else None,
                    title=TICKET_SUBJECTS[i % len(TICKET_SUBJECTS)],
                    description="Descrevo o problema e os passos que fiz no sistema.",
                    status=status,
                    priority=self.rng.choice(SupportTicketPriority.values),
                    support_response="Ajustado; teste de novo, por favor."
                    if done
                    else None,
                    resolved_at=opened[-1]
                    + (self.now - opened[-1]) * self.rng.uniform(0.1, 0.9)
                    if done
                    else None,
                )
            )
            tickets[-1].responded_at = tickets[-1].resolved_at
        SupportTicket.objects.bulk_create(tickets)
        # created_at e updated_at são automáticos: as datas reais vão depois.
        for ticket, when in zip(tickets, opened, strict=True):
            ticket.created_at = when
            ticket.updated_at = ticket.resolved_at or when
        SupportTicket.objects.bulk_update(tickets, ["created_at", "updated_at"])


def _ascii(text: str) -> str:
    """Sem acento nem espaço, para montar o e-mail."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return plain.replace(" ", "")
