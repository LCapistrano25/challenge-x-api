import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    StudentFactory,
    TeacherCourseFactory,
    TeacherFactory,
    UserFactory,
)
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus
from apps.notifications.models import Notification
from apps.projects.factories import ProjectFactory
from apps.teams.enums import MemberRole, RequestStatus, TeamStatus
from apps.teams.factories import (
    LeadershipRequestFactory,
    TeamFactory,
    TeamMemberFactory,
)

pytestmark = pytest.mark.django_db


def authenticated_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def create_team_without_leader():
    team = TeamFactory(leader=False)
    project = ProjectFactory(team=team)
    student = StudentFactory(course=project.challenge.course)

    TeamMemberFactory(
        team=team,
        student=student,
        role=MemberRole.MEMBER,
    )

    return team, project, student


def test_lider_transfere_lideranca_pela_api():
    team = TeamFactory()
    leader = team.members.get(
        role=MemberRole.LEADER,
        active=True,
    ).student

    new_leader = StudentFactory()
    new_membership = TeamMemberFactory(
        team=team,
        student=new_leader,
        role=MemberRole.MEMBER,
    )

    client = authenticated_client(leader.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": new_membership.pk},
        format="json",
    )

    assert response.status_code == 200, response.data
    leader_ids = [
        m["student"]["user_id"]
        for m in response.data["members"]
        if m["role"] == MemberRole.LEADER
    ]
    assert leader_ids == [new_leader.user_id]

    team.refresh_from_db()

    assert team.members.get(student=leader).role == MemberRole.MEMBER
    assert team.members.get(student=new_leader).role == MemberRole.LEADER


def test_aluno_que_nao_e_lider_nao_transfere_lideranca():
    team = TeamFactory()
    student = StudentFactory()

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": 1},
        format="json",
    )

    assert response.status_code == 403


def test_professor_nao_transfere_lideranca():
    from apps.accounts.factories import TeacherFactory

    team = TeamFactory()
    teacher = TeacherFactory()

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": 1},
        format="json",
    )

    assert response.status_code == 403


def test_transferencia_sem_member_id_retorna_400():
    team = TeamFactory()
    leader = team.members.get(
        role=MemberRole.LEADER,
        active=True,
    ).student

    client = authenticated_client(leader.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {},
        format="json",
    )

    assert response.status_code == 400


def test_nao_transfere_lideranca_para_aluno_de_outra_equipe():
    team = TeamFactory()
    leader = team.members.get(
        role=MemberRole.LEADER,
        active=True,
    ).student
    other_student = StudentFactory()

    client = authenticated_client(leader.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": TeamMemberFactory(student=other_student).pk},
        format="json",
    )

    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"


def test_lider_nao_transfere_lideranca_para_si_mesmo():
    team = TeamFactory()
    leader = team.members.get(
        role=MemberRole.LEADER,
        active=True,
    ).student

    client = authenticated_client(leader.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": team.members.get(student=leader).pk},
        format="json",
    )

    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"


def test_aluno_solicita_lideranca_pela_api():
    team, project, student = create_team_without_leader()

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "A equipe precisa de um novo líder."},
        format="json",
    )

    assert response.status_code == 201, response.data
    assert response.data["status"] == RequestStatus.PENDING
    assert response.data["justification"] == "A equipe precisa de um novo líder."
    assert response.data["requester"]["user_id"] == student.user_id
    assert response.data["team"]["id"] == team.id


def test_aluno_nao_solicita_lideranca_com_edicao_encerrada():
    team, project, student = create_team_without_leader()
    team.edition.status = EditionStatus.CLOSED
    team.edition.save(update_fields=["status"])

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "edition_closed"


def test_aluno_nao_solicita_lideranca_de_equipe_com_lider_ativo():
    team = TeamFactory()
    project = ProjectFactory(team=team)
    student = StudentFactory(course=project.challenge.course)

    TeamMemberFactory(
        team=team,
        student=student,
        role=MemberRole.MEMBER,
    )

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "team_has_leader"


def test_lider_desativado_libera_pedido_e_aprovacao_de_lideranca():
    """Conta desativada não conta como líder ativo (caso S2, docs/casos-atipicos.md)."""
    team, project, student = create_team_without_leader()
    old_leader = TeamMemberFactory(team=team, role=MemberRole.LEADER)
    old_leader.student.user.is_active = False
    old_leader.student.user.save(update_fields=["is_active"])
    teacher = TeacherFactory()
    TeacherCourseFactory(teacher=teacher, course=project.challenge.course, active=True)

    pedido = authenticated_client(student.user).post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "O líder teve a conta desativada."},
        format="json",
    )
    assert pedido.status_code == 201, pedido.data

    decisao = authenticated_client(teacher.user).post(
        f"/api/leadership-requests/{pedido.data['id']}/decide",
        {"status": "APPROVED", "decision_justification": "Líder sem acesso."},
        format="json",
    )
    assert decisao.status_code == 200, decisao.data

    old_leader.refresh_from_db()
    assert old_leader.role == MemberRole.MEMBER
    assert team.members.get(student=student, active=True).role == MemberRole.LEADER


def test_professor_nao_solicita_lideranca_pela_api():
    from apps.accounts.factories import TeacherFactory

    team, project, student = create_team_without_leader()
    teacher = TeacherFactory()

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 403


def test_solicitacao_sem_justificativa_retorna_400():
    team, project, student = create_team_without_leader()

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": ""},
        format="json",
    )

    assert response.status_code == 400


def test_aluno_que_nao_faz_parte_da_equipe_nao_solicita_lideranca():
    team, project, student = create_team_without_leader()
    other_student = StudentFactory()

    client = authenticated_client(other_student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 404


def test_nao_permite_duas_solicitacoes_pendentes_pela_api():
    team, project, student = create_team_without_leader()

    client = authenticated_client(student.user)
    url = f"/api/teams/{team.id}/leadership-requests"

    first_response = client.post(
        url,
        {"justification": "Primeira solicitação."},
        format="json",
    )

    second_response = client.post(
        url,
        {"justification": "Segunda solicitação."},
        format="json",
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.data["error"]["code"] == "leadership_request_pending_exists"


def test_equipe_desclassificada_nao_aceita_solicitacao_de_lideranca():
    team = TeamFactory(disqualified=True, leader=False)
    project = ProjectFactory(team=team)
    student = StudentFactory(course=project.challenge.course)

    TeamMemberFactory(
        team=team,
        student=student,
        role=MemberRole.MEMBER,
    )

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "leadership_request_rejected"


def test_equipe_desfeita_nao_aceita_solicitacao_de_lideranca():
    team = TeamFactory(status=TeamStatus.DISBANDED, leader=False)
    project = ProjectFactory(team=team)
    student = StudentFactory(course=project.challenge.course)

    TeamMemberFactory(
        team=team,
        student=student,
        role=MemberRole.MEMBER,
    )

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "Quero assumir a liderança."},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "leadership_request_rejected"


def test_integrante_consulta_solicitacoes_de_lideranca_da_equipe():
    team, project, student = create_team_without_leader()

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
        justification="A equipe precisa de um novo líder.",
    )

    client = authenticated_client(student.user)

    response = client.get(f"/api/teams/{team.id}/leadership-requests")

    assert response.status_code == 200, response.data
    assert len(response.data) == 1
    assert response.data[0]["id"] == leadership_request.id
    assert response.data[0]["status"] == RequestStatus.PENDING
    assert response.data[0]["requester"]["user_id"] == student.user_id


def test_aluno_de_outra_equipe_nao_consulta_solicitacoes():
    team, project, student = create_team_without_leader()
    other_student = StudentFactory()

    LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(other_student.user)

    response = client.get(f"/api/teams/{team.id}/leadership-requests")

    assert response.status_code == 404


def test_consulta_solicitacoes_filtrando_por_status():
    team, project, student = create_team_without_leader()

    pending_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.REJECTED,
    )

    client = authenticated_client(student.user)

    response = client.get(f"/api/teams/{team.id}/leadership-requests?status=PENDING")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["id"] == pending_request.id


def test_professor_consulta_solicitacoes_dos_seus_cursos():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.get("/api/teacher/leadership-requests")

    assert response.status_code == 200, response.data
    # Página do contrato (PaginatedLeadershipRequest), não lista solta.
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == leadership_request.id


def test_professor_sem_vinculo_nao_consulta_solicitacoes():
    team, _, student = create_team_without_leader()

    teacher = TeacherFactory()

    LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.get("/api/teacher/leadership-requests")

    assert response.status_code == 200
    assert response.data["results"] == []


def test_professor_com_vinculo_inativo_nao_consulta_solicitacoes():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=False,
    )

    LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.get("/api/teacher/leadership-requests")

    assert response.status_code == 200
    assert response.data["results"] == []


def test_professor_aprova_solicitacao_de_lideranca_pela_api():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": (
                "O aluno atende aos critérios para assumir a liderança."
            ),
        },
        format="json",
    )

    assert response.status_code == 200, response.data
    assert response.data["status"] == RequestStatus.APPROVED

    membership = team.members.get(student=student, active=True)
    assert membership.role == MemberRole.LEADER

    leadership_request.refresh_from_db()
    assert leadership_request.teacher == teacher
    assert leadership_request.decided_at is not None


def test_professor_rejeita_solicitacao_de_lideranca_pela_api():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "REJECTED",
            "decision_justification": (
                "A solicitação não atende aos critérios estabelecidos."
            ),
        },
        format="json",
    )

    assert response.status_code == 200, response.data
    assert response.data["status"] == RequestStatus.REJECTED

    membership = team.members.get(student=student, active=True)
    assert membership.role == MemberRole.MEMBER

    leadership_request.refresh_from_db()
    assert leadership_request.teacher == teacher
    assert leadership_request.decided_at is not None


def test_professor_sem_vinculo_nao_decide_solicitacao_de_lideranca():
    team, _, student = create_team_without_leader()

    teacher = TeacherFactory()

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING
    assert leadership_request.teacher is None
    assert leadership_request.decided_at is None
    assert not team.members.filter(role=MemberRole.LEADER, active=True).exists()


def test_professor_sem_vinculo_recebe_403_mesmo_com_solicitacao_ja_decidida():
    """A autorização vem antes do estado: não revela a situação do pedido."""
    team, _, student = create_team_without_leader()
    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.REJECTED,
    )

    response = authenticated_client(TeacherFactory().user).post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {"status": "APPROVED", "decision_justification": "Solicitação analisada."},
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_professor_com_vinculo_inativo_nao_decide_solicitacao():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=False,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING
    assert leadership_request.teacher is None


def test_aluno_nao_pode_decidir_solicitacao_de_lideranca():
    team, _, student = create_team_without_leader()

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(student.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 403

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING


def test_decisao_sem_justificativa_retorna_400():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "",
        },
        format="json",
    )

    assert response.status_code == 400

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING


def test_professor_nao_decide_solicitacao_ja_decidida():
    team, project, student = create_team_without_leader()

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.REJECTED,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Nova análise da solicitação.",
        },
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "leadership_request_not_pending"

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.REJECTED


def test_professor_nao_decide_solicitacao_inexistente():
    teacher = TeacherFactory()
    client = authenticated_client(teacher.user)

    response = client.post(
        "/api/leadership-requests/999999/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 404


def test_professor_nao_decide_solicitacao_de_equipe_desclassificada():
    team, project, student = create_team_without_leader()

    admin = UserFactory(role=UserRole.ADMIN)

    team.status = TeamStatus.DISQUALIFIED
    team.disqualification_reason = "Descumprimento do regulamento."
    team.disqualified_at = timezone.now()
    team.disqualified_by = admin
    team.save(
        update_fields=[
            "status",
            "disqualification_reason",
            "disqualified_at",
            "disqualified_by",
        ]
    )

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "team_disqualified"

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING
    assert leadership_request.teacher is None


def test_professor_nao_decide_solicitacao_de_equipe_com_lider_ativo():
    team = TeamFactory()
    leader = team.members.get(
        role=MemberRole.LEADER,
        active=True,
    ).student

    project = ProjectFactory(team=team)

    teacher = TeacherFactory()
    TeacherCourseFactory(
        teacher=teacher,
        course=project.challenge.course,
        active=True,
    )

    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=leader,
        status=RequestStatus.PENDING,
    )

    client = authenticated_client(teacher.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Solicitação analisada.",
        },
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "team_has_leader"

    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING
    assert leadership_request.teacher is None


def test_aluno_nao_consulta_solicitacoes_de_lideranca_destinadas_a_professores():
    student = StudentFactory()
    client = authenticated_client(student.user)

    response = client.get("/api/teacher/leadership-requests")

    assert response.status_code == 403


def test_aluno_nao_decide_solicitacao_de_lideranca():
    team, _, student = create_team_without_leader()
    leadership_request = LeadershipRequestFactory(
        team=team,
        requester=student,
        status=RequestStatus.PENDING,
    )

    another_student = StudentFactory()
    client = authenticated_client(another_student.user)

    response = client.post(
        f"/api/leadership-requests/{leadership_request.id}/decide",
        {
            "status": "APPROVED",
            "decision_justification": "Tentativa de decisão por aluno.",
        },
        format="json",
    )

    assert response.status_code == 403


def test_solicitar_lideranca_sem_desafio_retorna_challenge_not_selected():
    """Sem desafio não há professor para decidir: 409 challenge_not_selected (#285)."""
    team = TeamFactory(leader=False)
    student = StudentFactory()
    TeamMemberFactory(team=team, student=student, role=MemberRole.MEMBER)

    response = authenticated_client(student.user).post(
        f"/api/teams/{team.id}/leadership-requests",
        {"justification": "O líder saiu."},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "challenge_not_selected"


def test_transferencia_em_equipe_desclassificada_retorna_team_disqualified():
    team = TeamFactory(disqualified=True)
    leader = team.members.get(role=MemberRole.LEADER, active=True).student
    member = TeamMemberFactory(team=team, role=MemberRole.MEMBER)

    response = authenticated_client(leader.user).post(
        f"/api/teams/{team.id}/leadership-transfer",
        {"member_id": member.pk},
        format="json",
    )

    assert response.status_code == 409
    assert response.data["error"]["code"] == "team_disqualified"


# Coordenador do curso decide


def course_with_pending_request():
    team, project, student = create_team_without_leader()
    leadership_request = LeadershipRequestFactory(team=team, requester=student)
    teacher = TeacherCourseFactory(course=project.challenge.course).teacher
    return team, project, student, leadership_request, teacher


def decide(user, leadership_request):
    return authenticated_client(user).post(
        f"/api/leadership-requests/{leadership_request.pk}/decide",
        {"status": "APPROVED", "decision_justification": "Procedente."},
        format="json",
    )


def teacher_list(user):
    response = authenticated_client(user).get("/api/teacher/leadership-requests")
    assert response.status_code == 200
    assert mismatches(response.json(), schema("PaginatedLeadershipRequest")) == []
    return response.json()["results"]


def test_outro_professor_do_curso_recebe_403_com_coordenador():
    team, project, student, leadership_request, other = course_with_pending_request()
    coordinator = TeacherCourseFactory(
        course=project.challenge.course, is_coordinator=True
    ).teacher

    response = decide(other.user, leadership_request)

    assert response.status_code == 403
    assert response.data["error"]["code"] == "not_course_coordinator"
    accepted = decide(coordinator.user, leadership_request)
    assert accepted.status_code == 200
    assert accepted.data["can_decide"] is True
    assert mismatches(accepted.json(), schema("LeadershipRequest")) == []


def test_nao_coordenador_recebe_403_mesmo_com_pedido_ja_decidido():
    """A autorização vem antes do estado: quem não decide não vê a situação (#408)."""
    team, project, student, leadership_request, other = course_with_pending_request()
    TeacherCourseFactory(course=project.challenge.course, is_coordinator=True)
    leadership_request.status = RequestStatus.REJECTED
    leadership_request.save()

    response = decide(other.user, leadership_request)

    assert response.status_code == 403
    assert response.data["error"]["code"] == "not_course_coordinator"


def test_lista_visivel_a_todos_com_quem_pode_decidir():
    team, project, student, leadership_request, other = course_with_pending_request()

    (row,) = teacher_list(other.user)
    assert (row["can_decide"], row["coordinator_name"]) == (True, None)

    link = TeacherCourseFactory(course=project.challenge.course, is_coordinator=True)
    name = link.teacher.user.name

    (row,) = teacher_list(other.user)
    assert (row["can_decide"], row["coordinator_name"]) == (False, name)
    (row,) = teacher_list(link.teacher.user)
    assert (row["can_decide"], row["coordinator_name"]) == (True, name)

    link.teacher.user.is_active = False
    link.teacher.user.save()
    (row,) = teacher_list(other.user)
    assert (row["can_decide"], row["coordinator_name"]) == (True, None)


def test_aluno_ve_o_coordenador_mas_nao_decide():
    team, project, student, leadership_request, teacher = course_with_pending_request()
    link = TeacherCourseFactory(course=project.challenge.course, is_coordinator=True)

    response = authenticated_client(student.user).get(
        f"/api/teams/{team.pk}/leadership-requests"
    )

    (row,) = response.json()
    assert row["can_decide"] is False
    assert row["coordinator_name"] == link.teacher.user.name
    assert mismatches(row, schema("LeadershipRequest")) == []


@pytest.mark.parametrize("has_coordinator", [True, False])
def test_pedido_notifica_so_quem_pode_decidir(has_coordinator):
    team, project, student = create_team_without_leader()
    course = project.challenge.course
    plain = TeacherCourseFactory(course=course).teacher
    other = TeacherCourseFactory(course=course, is_coordinator=has_coordinator).teacher

    response = authenticated_client(student.user).post(
        f"/api/teams/{team.pk}/leadership-requests",
        {"justification": "Sem líder."},
        format="json",
    )

    assert response.status_code == 201
    assert mismatches(response.json(), schema("LeadershipRequest")) == []
    notified = set(
        Notification.objects.filter(title="Nova solicitação de liderança").values_list(
            "user_id", flat=True
        )
    )
    assert notified == ({other.pk} if has_coordinator else {plain.pk, other.pk})


def test_lista_do_professor_nao_consulta_por_pedido(django_assert_num_queries):
    team, project, student, leadership_request, teacher = course_with_pending_request()
    client = authenticated_client(teacher.user)
    url = "/api/teacher/leadership-requests"
    with CaptureQueriesContext(connection) as one:
        client.get(url)
    for _ in range(3):
        another = TeamFactory(edition=team.edition, leader=False)
        ProjectFactory(team=another, challenge=project.challenge)
        LeadershipRequestFactory(team=another)

    with django_assert_num_queries(len(one)):
        assert client.get(url).json()["count"] == 4


def assert_decision_conflict(response, leadership_request, code):
    assert response.status_code == 409
    assert response.json()["error"]["code"] == code
    assert mismatches(response.json(), schema("Error")) == []
    leadership_request.refresh_from_db()
    assert leadership_request.status == RequestStatus.PENDING
    assert leadership_request.teacher is None


def test_decidir_pedido_de_equipe_desfeita_retorna_team_disqualified():
    team, project, student, leadership_request, teacher = course_with_pending_request()
    team.status = TeamStatus.DISBANDED
    team.save(update_fields=["status"])

    response = decide(teacher.user, leadership_request)

    assert_decision_conflict(response, leadership_request, "team_disqualified")
    assert response.json()["error"]["message"] == "Esta equipe foi desfeita."


def test_decidir_pedido_de_solicitante_que_saiu_retorna_requester_not_member():
    team, project, student, leadership_request, teacher = course_with_pending_request()
    team.members.filter(student=student).update(active=False, left_at=timezone.now())

    response = decide(teacher.user, leadership_request)

    assert_decision_conflict(response, leadership_request, "requester_not_member")


def test_decidir_pedido_com_edicao_encerrada_retorna_edition_closed():
    team, project, student, leadership_request, teacher = course_with_pending_request()
    team.edition.status = EditionStatus.CLOSED
    team.edition.save(update_fields=["status"])

    response = decide(teacher.user, leadership_request)

    assert_decision_conflict(response, leadership_request, "edition_closed")
    assert not team.members.filter(role=MemberRole.LEADER, active=True).exists()
