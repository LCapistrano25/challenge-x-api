from django.apps import apps
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.editions.enums import EditionStatus, StageKind
from apps.evaluations.enums import EvaluationStatus, FinalEvaluationStatus, QuestionKind
from apps.evaluations.exceptions import (
    FinalEvaluationAlreadyFinalized,
    FinalFormAlreadyPublished,
    FinalFormEmpty,
    FinalFormHasAnswers,
    FinalFormNotPublished,
    FinalistNotFound,
    PointsOutOfRange,
    TeacherNotAssigned,
    TeacherNotInCourse,
)
from apps.teams.enums import TeamStatus

# Os models importam estas regras; por isso elas pegam os models pelo registro
# do Django (como a FK por string), sem import que fecharia o ciclo.


def ensure_same_edition(project, edition_id: int, field: str) -> None:
    """A etapa ou o formulário pertencem à edição do projeto."""
    if project.edition_id != edition_id:
        raise ValidationError({field: "Não é da edição do projeto."})


def ensure_item_within_criterion(item) -> None:
    """Critério da etapa avaliada e pontos entre 0 e o máximo do critério (RF38)."""
    if item.stage_criterion.stage_id != item.evaluation.stage_id:
        raise ValidationError({"stage_criterion": "O critério é de outra etapa."})
    if is_above_criterion_max(item):
        raise ValidationError(
            {"points": f"Máximo do critério: {item.stage_criterion.max_score}."}
        )


def is_above_criterion_max(item) -> bool:
    """Os pontos do item passam do máximo do critério (RF38)."""
    return item.points is not None and item.points > item.stage_criterion.max_score


def ensure_points_within_range(item) -> None:
    """Na avaliação do professor, nota alta tem o código do contrato (RF38).

    Critério de outra etapa fica com ensure_item_within_criterion, no clean().
    """
    same_stage = item.stage_criterion.stage_id == item.evaluation.stage_id
    if same_stage and is_above_criterion_max(item):
        raise PointsOutOfRange(item.stage_criterion.max_score)


def ensure_rectification_within_criterion(rectification) -> None:
    """A nota retificada também respeita o máximo do critério (RF14)."""
    max_score = rectification.item.stage_criterion.max_score
    if rectification.new_points > max_score:
        raise ValidationError({"new_points": f"Máximo do critério: {max_score}."})


def ensure_evaluation_finalized(evaluation) -> None:
    """Só se retifica avaliação finalizada; o rascunho ainda é do professor (RF14)."""
    if evaluation.status != EvaluationStatus.FINALIZED:
        # Chave "item": é o campo do formulário do admin que mostra o erro.
        raise ValidationError({"item": "Só avaliação finalizada pode ser retificada."})


def ensure_edition_not_closed(edition) -> None:
    """Edição encerrada não aceita ajuste, nem do administrador (RN33, UC14 E2)."""
    if edition.status == EditionStatus.CLOSED:
        raise ValidationError({"item": "A edição está encerrada."})


def ensure_within_evaluation_deadline(evaluation) -> None:
    """O professor finaliza até o prazo de avaliação da etapa (RF38, P-19).

    A retificação do admin (RF14) não passa por aqui: ela muda o item, não a
    avaliação.
    """
    deadline = evaluation.stage.evaluation_ends_at
    if evaluation.finalized_at and deadline and evaluation.finalized_at > deadline:
        raise ValidationError(
            {"finalized_at": "O prazo de avaliação da etapa já terminou."}
        )


def ensure_reviewer_in_edition(evaluation) -> None:
    """Só avalia quem foi convidado para a edição do projeto (RF11, RF43)."""
    reviewers = apps.get_model("editions", "EditionReviewer").objects
    if not reviewers.filter(
        edition_id=evaluation.project.edition_id, reviewer_id=evaluation.reviewer_id
    ).exists():
        raise ValidationError({"reviewer": "O avaliador não está nesta edição."})


def ensure_answer_matches_question(answer) -> None:
    """Pergunta do mesmo formulário; nota só em SCORE, texto nos demais (RF43)."""
    question = answer.question
    if question.form_id != answer.evaluation.form_id:
        raise ValidationError({"question": "A pergunta é de outro formulário."})
    if question.kind == QuestionKind.SCORE:
        if answer.value is None or answer.text:
            raise ValidationError({"value": "Pergunta de nota exige só o valor."})
        if not 0 <= answer.value <= question.max_score:
            raise ValidationError({"value": f"Entre 0 e {question.max_score}."})
    elif answer.value is not None or not answer.text:
        raise ValidationError(
            {"text": "Pergunta de texto ou conceito exige só o texto."}
        )


def ensure_teacher_in_challenge_course(teacher, project) -> None:
    """Só avalia o professor com vínculo ativo no curso do desafio (RF38, RN04)."""
    course_id = project.challenge.course_id if project.challenge_id else None
    if not teacher.course_links.filter(course_id=course_id, active=True).exists():
        raise TeacherNotInCourse()


def ensure_teacher_assigned(teacher, project) -> None:
    """Só avalia o professor sorteado para o projeto, no curso do desafio (RF38)."""
    if not project.evaluators.filter(
        teacher=teacher,
        course_id=project.challenge.course_id,
        removed_at__isnull=True,
    ).exists():
        raise TeacherNotAssigned()


def is_formation_closed(team, formation_stage) -> bool:
    """A formação já começou e terminou para a equipe, com a janela extra (RF23).

    shortcut: repete teams.rules.get_formation_deadline com a etapa já lida, para
    não consultar uma vez por equipe.
    """
    now = timezone.now()
    if formation_stage is None or formation_stage.starts_at > now:
        return False
    extended = team.formation_extended_until or formation_stage.ends_at
    return max(formation_stage.ends_at, extended) < now


def get_formation_stage(edition):
    stages = apps.get_model("editions", "Stage").objects
    return stages.filter(edition=edition, kind=StageKind.FORMATION).first()


def ensure_project_can_be_drawn(project, edition) -> None:
    """Só tem avaliadores o projeto de equipe ativa, com desafio e formação encerrada.

    Quem já tem avaliador continua podendo (janela extra concedida depois).
    """
    if edition.status != EditionStatus.PUBLISHED:
        raise ValidationError({"project": "A edição não está publicada."})
    if project.challenge_id is None:
        raise ValidationError({"project": "O projeto não tem desafio."})
    ensure_team_is_active(project)
    if not (
        project.evaluators.filter(removed_at__isnull=True).exists()
        or is_formation_closed(project.team, get_formation_stage(edition))
    ):
        raise ValidationError({"project": "A formação da equipe ainda não terminou."})


def ensure_substitute_is_available(project, teacher_id: int) -> None:
    """O substituto é professor disponível do curso e ainda não está no projeto."""
    links = apps.get_model("accounts", "TeacherCourse").objects
    if not links.filter(
        teacher_id=teacher_id,
        course_id=project.challenge.course_id,
        active=True,
        teacher__user__is_active=True,
    ).exists():
        raise ValidationError(
            {"teacher_id": "Escolha um professor ativo do curso do desafio."}
        )
    if project.evaluators.filter(
        teacher_id=teacher_id, removed_at__isnull=True
    ).exists():
        raise ValidationError({"teacher_id": "O professor já avalia este projeto."})


def ensure_stage_is_evaluable(stage) -> None:
    """Só etapas pontuadas de entrega têm avaliação do professor (RF38)."""
    if stage.kind != StageKind.SUBMISSION or not stage.scored:
        raise ValidationError({"stage": "A etapa não tem avaliação do professor."})


def ensure_team_is_active(project) -> None:
    """Equipe desclassificada ou desfeita está fora da disputa: não se avalia."""
    if project.team.status != TeamStatus.ACTIVE:
        raise ValidationError({"team": "A equipe não está ativa no desafio."})


def ensure_has_valid_submission(project, stage) -> None:
    """A avaliação incide sobre a versão válida da entrega (RF38)."""
    # Import tardio: os models de evaluations importam este módulo.
    from apps.projects.selectors import get_valid_version

    submission = project.submissions.filter(stage=stage).first()
    if submission is None or get_valid_version(submission) is None:
        raise ValidationError({"submission": "O projeto não tem entrega válida."})


def ensure_submission_period_closed(project, stage) -> None:
    """Só finaliza depois do prazo da equipe, com a prorrogação se houver (RF38).

    Antes disso a equipe ainda pode enviar uma versão que invalidaria a nota.
    """
    from apps.projects.selectors import get_submission_deadline

    if timezone.now() <= get_submission_deadline(project, stage):
        raise ValidationError(
            {"stage": "O prazo de entrega da equipe ainda está aberto."}
        )


def ensure_evaluation_is_draft(evaluation) -> None:
    """Avaliação finalizada é imutável; só a retificação do admin muda (RF14)."""
    if evaluation.status == EvaluationStatus.FINALIZED:
        raise ValidationError({"status": "A avaliação já foi finalizada."})


def ensure_all_criteria_scored(evaluation) -> None:
    """Finalizar exige pontos em todos os critérios da etapa (RF38)."""
    scored = evaluation.items.values_list("stage_criterion_id", flat=True)
    criteria = evaluation.stage.criterion_links
    if not criteria.exists() or criteria.exclude(pk__in=scored).exists():
        raise ValidationError({"items": "Pontue todos os critérios da etapa."})


def ensure_final_form_editable(form) -> None:
    """Formulário publicado não muda se já houver resposta (RF12)."""
    if form.published and form.evaluations.filter(answers__isnull=False).exists():
        raise FinalFormHasAnswers


def ensure_final_form_publishable(form) -> None:
    """Publica só formulário ainda não publicado e com perguntas (RF12)."""
    if form.published:
        raise FinalFormAlreadyPublished
    if not form.questions.exists():
        raise FinalFormEmpty


def ensure_reviewer_covers_finalist(reviewer, project) -> None:
    """Só avalia finalista da edição para a qual o avaliador foi vinculado (RF42).

    O vínculo sem curso vale para todos os cursos; com curso, só para os projetos
    de desafios daquele curso. Fora disso o projeto "não existe" para ele.
    """
    result = getattr(project, "result", None)
    links = apps.get_model("editions", "EditionReviewer").objects.filter(
        edition_id=project.edition_id, reviewer=reviewer
    )
    covered = any(
        link.course_id in (None, project.challenge.course_id) for link in links
    )
    if result is None or not result.finalist or not covered:
        raise FinalistNotFound


def ensure_final_form_published(form) -> None:
    """A etapa final só abre com o formulário publicado (RF12)."""
    if form is None or not form.published:
        raise FinalFormNotPublished


def ensure_final_evaluation_is_draft(evaluation) -> None:
    """Avaliação finalizada é imutável (RF43)."""
    if evaluation.status == FinalEvaluationStatus.EVALUATED:
        raise FinalEvaluationAlreadyFinalized


def ensure_final_comment_filled(evaluation) -> None:
    """Finalizar exige o parecer, que a equipe lê depois da homologação (RF43)."""
    if not evaluation.comment.strip():
        raise ValidationError({"comment": "Escreva o parecer final para finalizar."})


def ensure_all_questions_answered(evaluation) -> None:
    """Finalizar exige resposta para todas as perguntas do formulário (RF43)."""
    answered = set(evaluation.answers.values_list("question_id", flat=True))
    missing = set(evaluation.form.questions.values_list("pk", flat=True)) - answered
    if missing:
        raise ValidationError(
            {"answers": "Responda todas as perguntas para finalizar."}
        )
