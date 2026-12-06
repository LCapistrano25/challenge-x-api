import re

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.enums import UserRole
from apps.editions.enums import FieldKind, StageKind
from apps.projects.exceptions import (
    CategoryNotAvailable,
    ChallengeNotEligible,
    ChallengeNotSelected,
    DeadlineExtensionAlreadyGranted,
    FileFormatNotAllowed,
    FileTooLarge,
    FormationClosed,
    NotTeamLeader,
    ProjectAccessDenied,
    ProjectEditingClosed,
    ProjectNotFound,
    ProjectTitleTaken,
    StageDeadlineClosed,
    StageNotFound,
    StageNotOpen,
    TeamDisqualified,
    TeamIncomplete,
)
from apps.projects.files import (
    BLOCKED_EXTENSIONS,
    SIGNATURE_SIZE,
    SIGNATURES,
    get_extension,
)
from apps.teams.enums import TeamSituation, TeamStatus

# Os models importam estas regras; por isso as que consultam outro app pegam os
# models pelo registro do Django, sem import que fecharia o ciclo.


def ensure_project_in_team_edition(project) -> None:
    """Equipe, desafio e categoria do projeto são todos da mesma edição (RN01)."""
    edition_id = project.edition_id
    if project.team.edition_id != edition_id:
        raise ValidationError({"edition": "A edição não é a da equipe."})
    if project.challenge_id and project.challenge.edition_id != edition_id:
        raise ValidationError({"challenge": "O desafio é de outra edição."})
    if project.category_id and project.category.edition_id != edition_id:
        raise ValidationError({"category": "A categoria é de outra edição."})


def ensure_project_complete(project) -> None:
    """Só entrega projeto com desafio, categoria, título e resumo (RF30, RF31, D-06)."""
    filled = {
        "challenge": project.challenge_id,
        "category": project.category_id,
        "title": project.title,
        "summary": project.summary,
    }
    missing = {
        f: "Obrigatório para enviar a entrega." for f, v in filled.items() if not v
    }
    if missing:
        raise ValidationError(missing)


def ensure_item_matches_field(item) -> None:
    """O item responde a um campo da etapa da entrega, com o mesmo tipo (RF31)."""
    if item.field.stage_id != item.version.submission.stage_id:
        raise ValidationError({"field": "O campo é de outra etapa."})
    if item.field.kind != item.kind:
        raise ValidationError({"kind": "O tipo do item não é o tipo do campo."})


def ensure_stage_in_project_edition(record) -> None:
    """Entrega ou prorrogação só de etapa da edição do projeto (RF14, RF31)."""
    if record.stage.edition_id != record.project.edition_id:
        raise ValidationError({"stage": "A etapa é de outra edição."})


def ensure_extension_after_stage_end(extension) -> None:
    """A prorrogação só estende o prazo da etapa, nunca encurta (RF14)."""
    if extension.ends_at <= extension.stage.ends_at:
        raise ValidationError(
            {"ends_at": "O novo prazo precisa ser depois do fim da etapa."}
        )


def ensure_no_extension_for_stage(project, stage) -> None:
    """Só uma prorrogação por projeto e etapa (RF14)."""
    if project.deadline_extensions.filter(stage=stage).exists():
        raise DeadlineExtensionAlreadyGranted()


def ensure_actor_is_team_leader(team, actor) -> None:
    """Exige que quem age seja o líder ativo da equipe (RF29, RF30)."""
    members = apps.get_model("teams", "TeamMember").objects
    # student_id recebe actor.pk porque a PK de Student é o próprio user (OneToOne).
    is_leader = (
        actor is not None
        and members.filter(
            team=team, student_id=actor.pk, role="LEADER", active=True
        ).exists()
    )
    if not is_leader:
        raise NotTeamLeader()


def ensure_formation_period_is_open(team) -> None:
    """Exige a formação aberta para a equipe: etapa ou janela extra (RF29, #319).

    A mesma regra de teams: sem ela a equipe que ganhou a janela extra repunha o
    integrante, mas não escolhia o desafio de novo. Só edição publicada (#301).
    """
    # Import aqui: teams importa de projects (invalidar o desafio ao sair).
    from apps.teams.rules import is_formation_open_for_team

    if not is_formation_open_for_team(team):
        raise FormationClosed()


def ensure_project_details_editable(project) -> None:
    """Os textos só mudam da formação até o último prazo de entrega (RF30)."""
    # Import aqui: selectors importa os models de projects, que importam este módulo.
    from apps.projects.selectors import get_details_editable_until

    if get_details_editable_until(project) is None:
        raise ProjectEditingClosed()


def ensure_challenge_eligible(team, challenge) -> None:
    """O desafio é ativo, da edição e de curso de integrante ativo da equipe (RF29)."""
    # Import aqui: selectors importa os models de projects, que importam este módulo.
    from apps.projects.selectors import get_eligible_challenges

    if not get_eligible_challenges(team).filter(pk=challenge.pk).exists():
        raise ChallengeNotEligible()


def ensure_project_has_challenge(project) -> None:
    """Os dados do projeto só se cadastram depois de escolhido o desafio (RF30)."""
    if not project.challenge_id:
        raise ChallengeNotSelected()


def ensure_team_has_project(team) -> None:
    """A categoria só se escolhe com o projeto já criado, junto do desafio (RF30)."""
    projects = apps.get_model("projects", "Project").objects
    if not projects.filter(team=team).exists():
        raise ProjectNotFound()


def ensure_category_available(team, category) -> None:
    """A categoria é ativa e da edição da equipe (RF30, RF49)."""
    if category.edition_id != team.edition_id or not category.active:
        raise CategoryNotAvailable()


def ensure_declaration_is_accepted(project, accept_declaration: bool) -> None:
    """Exige a declaração enquanto o projeto não tiver o registro (RF30, #418)."""
    if project.declaration_accepted_at is None and not accept_declaration:
        raise ValidationError(
            {"accept_declaration": "Aceite a declaração para salvar o projeto."}
        )


def ensure_project_title_is_free(project, title: str) -> None:
    """Impede título igual ao de outro projeto da edição, sem olhar caixa (RN03).

    O banco recusa o mesmo caso (unique_project_title_per_edition); aqui sai o
    erro de negócio em vez de IntegrityError. Título em branco não conta.
    """
    projects = apps.get_model("projects", "Project").objects
    taken = projects.filter(edition_id=project.edition_id, title__iexact=title)
    if title and taken.exclude(pk=project.pk).exists():
        raise ProjectTitleTaken()


def ensure_actor_is_team_member(team, actor) -> None:
    """Exige que quem consulta seja integrante ativo da equipe (RF29)."""
    members = apps.get_model("teams", "TeamMember").objects
    # student_id recebe actor.pk porque a PK de Student é o próprio user (OneToOne).
    if not members.filter(team=team, student_id=actor.pk, active=True).exists():
        raise ProjectAccessDenied()


def ensure_actor_can_view_project(team, actor) -> None:
    """Aluno integrante ativo, professor do curso do desafio ou admin (RF30, RF20)."""
    if actor.role == UserRole.ADMIN:
        return
    if actor.role == UserRole.STUDENT:
        ensure_actor_is_team_member(team, actor)
        return
    project = apps.get_model("projects", "Project").objects.filter(team=team).first()
    links = apps.get_model("accounts", "TeacherCourse").objects
    is_course_teacher = (
        actor.role == UserRole.TEACHER
        and project is not None
        and project.challenge_id is not None
        and links.filter(
            teacher_id=actor.pk, course_id=project.challenge.course_id, active=True
        ).exists()
    )
    if not is_course_teacher:
        raise ProjectAccessDenied()


def ensure_team_not_disqualified(team) -> None:
    """Equipe desclassificada não envia entrega (RF31)."""
    if team.status == TeamStatus.DISQUALIFIED:
        raise TeamDisqualified()


def ensure_team_not_incomplete(team) -> None:
    """Equipe incompleta não envia entrega; sem situação apurada, pode (RF31, RF51)."""
    blocked = {TeamSituation.INCOMPLETE, TeamSituation.REQUIREMENTS_NOT_MET}
    if team.situation in blocked:
        raise TeamIncomplete()


def ensure_stage_accepts_delivery(project, stage) -> None:
    """A etapa é de entrega e da edição do projeto (RF31)."""
    if stage.kind != StageKind.SUBMISSION or stage.edition_id != project.edition_id:
        raise StageNotFound()


def ensure_stage_deadline_open(project, stage) -> None:
    """Só entrega do início da etapa até o prazo da equipe, com prorrogação (RF31)."""
    # Import aqui: selectors importa os models de projects, que importam este módulo.
    from apps.projects.selectors import get_submission_deadline

    now = timezone.now()
    if now < stage.starts_at:
        raise StageNotOpen()
    if now > get_submission_deadline(project, stage):
        raise StageDeadlineClosed()


def ensure_items_match_stage_fields(stage, items: list[dict]) -> None:
    """Cada item responde a um campo da etapa, sem repetir, com o tipo do campo, e
    os campos obrigatórios são respondidos (RF31).

    `items` é uma lista de {"field": StageSubmissionField, "link": str} para campo
    LINK, {"field": StageSubmissionField, "file": UploadedFile} para campo FILE,
    {"field": StageSubmissionField, "content": dict} para campo CANVAS ou SWOT ou
    {"field": StageSubmissionField, "text": str} para campo TEXT.
    """
    if not items:
        raise ValidationError({"items": "Informe ao menos um item."})

    fields = [item["field"] for item in items]
    if any(f.stage_id != stage.pk for f in fields):
        raise ValidationError({"items": "O campo é de outra etapa."})
    if len({f.pk for f in fields}) != len(fields):
        raise ValidationError({"items": "O campo foi enviado mais de uma vez."})
    for item in items:
        field = item["field"]
        if "file" in item:
            sent = FieldKind.FILE
        elif "link" in item:
            sent = FieldKind.LINK
        elif "text" in item:
            sent = FieldKind.TEXT
        else:
            sent = field.kind if field.kind in CONTENT_VALIDATORS else None
        if field.kind != sent:
            raise ValidationError({"items": "O tipo do item não é o tipo do campo."})
        if "content" in item:
            CONTENT_VALIDATORS[field.kind](item["content"])
        if "text" in item and not _is_text(item["text"]):
            raise ValidationError(
                {"items": f"Escreva o texto, até {CONTENT_TEXT_MAX_LENGTH} caracteres."}
            )

    required = stage.submission_fields.filter(required=True)
    if required.exclude(pk__in=[f.pk for f in fields]).exists():
        raise ValidationError({"items": "Preencha todos os campos obrigatórios."})


# Só o envio novo é validado: as entregas antigas, de nove blocos, ficam como estão.
CANVAS_BLOCKS = (
    "value_propositions",
    "target_audience",
    "channels_relationships",
    "key_activities_resources",
    "key_partnerships",
    "costs_sustainability",
)
SWOT_QUADRANTS = ("strengths", "weaknesses", "opportunities", "threats")


# shortcut: limites fixos no código, sem configuração; ajustar se o professor pedir
# mais (P-47). Sem eles, uma versão (que nunca é apagada) poderia ter megabytes.
CONTENT_TEXT_MAX_LENGTH = 5000
SWOT_QUADRANT_MAX_ITEMS = 20


def _is_text(value) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value) <= CONTENT_TEXT_MAX_LENGTH
    )


def _ensure_exact_keys(content, keys: tuple[str, ...], label: str) -> None:
    if not isinstance(content, dict):
        raise ValidationError({"items": f"{label}: o conteúdo deve ser um objeto."})
    unknown = sorted(set(content) - set(keys))
    if unknown:
        raise ValidationError(
            {"items": f"{label}: chave desconhecida: {', '.join(unknown)}."}
        )
    missing = [key for key in keys if key not in content]
    if missing:
        raise ValidationError(
            {"items": f"{label}: faltam os blocos {', '.join(missing)}."}
        )


def ensure_canvas_content(content) -> None:
    """Canvas completo: um texto não vazio em cada um dos seis blocos (RF31)."""
    _ensure_exact_keys(content, CANVAS_BLOCKS, "Canvas")
    for block in CANVAS_BLOCKS:
        if not _is_text(content[block]):
            raise ValidationError(
                {
                    "items": f"Canvas: o bloco {block} precisa de um texto de até "
                    f"{CONTENT_TEXT_MAX_LENGTH} caracteres."
                }
            )


def ensure_swot_content(content) -> None:
    """SWOT completo: ao menos um texto não vazio em cada quadrante (RF31)."""
    _ensure_exact_keys(content, SWOT_QUADRANTS, "SWOT")
    for quadrant in SWOT_QUADRANTS:
        texts = content[quadrant]
        if (
            not isinstance(texts, list)
            or not 1 <= len(texts) <= SWOT_QUADRANT_MAX_ITEMS
            or not all(map(_is_text, texts))
        ):
            raise ValidationError(
                {
                    "items": f"SWOT: o quadrante {quadrant} precisa de uma lista de "
                    f"1 a {SWOT_QUADRANT_MAX_ITEMS} textos, cada um não vazio e de "
                    f"até {CONTENT_TEXT_MAX_LENGTH} caracteres."
                }
            )


# Um envio com conteúdo é validado pelo formato fixo do tipo do campo.
CONTENT_VALIDATORS = {
    FieldKind.CANVAS: ensure_canvas_content,
    FieldKind.SWOT: ensure_swot_content,
}


def _allowed_extensions(field) -> set[str]:
    parts = re.split(r"[,;\s]+", (field.formats or "").lower())
    return {p.lstrip(".") for p in parts if p.lstrip(".")}


def ensure_file_matches_field(field, file) -> None:
    """O arquivo não é vazio, tem extensão permitida pelo campo, cabe no tamanho
    máximo e começa como a extensão diz (RF31).

    Vale a extensão do nome e o começo do arquivo; o Content-Type enviado pelo
    cliente é ignorado. Campo sem formatos aceita qualquer extensão, menos as
    bloqueadas (executáveis e scripts).
    """
    if file.size == 0:
        raise ValidationError({"files": "O arquivo está vazio."})

    extension = get_extension(file.name)
    allowed = _allowed_extensions(field)
    if not extension or extension in BLOCKED_EXTENSIONS:
        raise FileFormatNotAllowed()
    if allowed and extension not in allowed:
        raise FileFormatNotAllowed()

    ceiling = settings.DELIVERY_MAX_FILE_MB
    limit_mb = min(field.max_size_mb, ceiling) if field.max_size_mb else ceiling
    if file.size > limit_mb * 1024 * 1024:
        raise FileTooLarge()

    signatures = SIGNATURES.get(extension)
    if signatures:
        head = file.read(SIGNATURE_SIZE)
        file.seek(0)
        if not head.startswith(signatures):
            raise FileFormatNotAllowed()
