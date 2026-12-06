from http import HTTPStatus

from apps.core.exceptions import BusinessRuleViolation, ExternalServiceError


class ProjectError(BusinessRuleViolation):
    """Base das violações de regra de negócio do app projects."""

    code = "project_error"
    default_message = "Operação não permitida para o projeto."


class NotTeamLeader(ProjectError):
    code = "not_team_leader"
    default_message = "Apenas o líder pode realizar esta ação."
    http_status = HTTPStatus.FORBIDDEN


class FormationClosed(ProjectError):
    code = "formation_closed"
    default_message = "O prazo de formação de equipes está encerrado."


class ProjectEditingClosed(ProjectError):
    code = "project_editing_closed"
    default_message = "O prazo para editar o projeto está encerrado."


class ChallengeNotEligible(ProjectError):
    code = "challenge_not_eligible"
    default_message = "O desafio não é de um curso dos integrantes ativos da equipe."
    http_status = HTTPStatus.BAD_REQUEST


class ChallengeNotSelected(ProjectError):
    code = "challenge_not_selected"
    default_message = "Escolha o desafio antes de cadastrar os dados do projeto."


class ProjectTitleTaken(ProjectError):
    code = "project_title_taken"
    default_message = "Já existe projeto com título equivalente nesta edição."


class ProjectAccessDenied(ProjectError):
    code = "project_access_denied"
    default_message = "Você não tem acesso ao projeto desta equipe."
    http_status = HTTPStatus.FORBIDDEN


class ProjectNotFound(ProjectError):
    code = "project_not_found"
    default_message = "A equipe ainda não tem projeto. Escolha o desafio primeiro."


class CategoryNotAvailable(ProjectError):
    code = "category_not_available"
    default_message = "A categoria não está disponível para esta edição."
    http_status = HTTPStatus.BAD_REQUEST


class TeamDisqualified(ProjectError):
    code = "team_disqualified"
    default_message = "A equipe está desclassificada."


class TeamIncomplete(ProjectError):
    code = "team_incomplete"
    default_message = "Equipes incompletas não podem realizar entregas."


class StageDeadlineClosed(ProjectError):
    code = "stage_deadline_closed"
    default_message = "O prazo da etapa está encerrado."


class StageNotOpen(ProjectError):
    code = "stage_not_open"
    default_message = "A etapa ainda não está aberta."


class StageNotFound(ProjectError):
    code = "stage_not_found"
    default_message = "Etapa de entrega não encontrada neste projeto."
    http_status = HTTPStatus.NOT_FOUND


class FileFormatNotAllowed(ProjectError):
    code = "file_format_not_allowed"
    default_message = "Formato de arquivo não permitido para este campo."
    http_status = HTTPStatus.BAD_REQUEST


class FileTooLarge(ProjectError):
    code = "file_too_large"
    default_message = "O arquivo passa do tamanho máximo permitido."
    http_status = HTTPStatus.BAD_REQUEST


class DeadlineExtensionAlreadyGranted(ProjectError):
    code = "deadline_extension_already_granted"
    default_message = "A equipe já tem prorrogação de prazo nesta etapa."


class StorageUnavailable(ExternalServiceError):
    code = "storage_unavailable"
    default_message = "Armazenamento indisponível."
