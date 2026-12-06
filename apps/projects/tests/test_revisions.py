"""Histórico das alterações dos textos do projeto (RF30)."""

import json

import pytest
from django.contrib import admin
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    ExternalReviewerFactory,
    StudentFactory,
    TeacherCourseFactory,
    TeacherFactory,
    UserFactory,
)
from apps.core.tests.contract import mismatches, schema
from apps.editions.factories import StageFactory
from apps.projects.exceptions import ProjectTitleTaken
from apps.projects.factories import ProjectFactory
from apps.projects.models import ProjectRevision
from apps.projects.use_cases.save_project_details import save_project_details
from apps.teams.enums import MemberRole
from apps.teams.factories import TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.force_login(user)
    return client


def revisions_url(project):
    return f"/api/projects/{project.pk}/revisions"


@pytest.fixture
def team():
    team = TeamFactory()
    StageFactory(formation=True, edition=team.edition)
    return team


@pytest.fixture
def leader(team):
    return team.members.get(role=MemberRole.LEADER).student.user


@pytest.fixture
def project(team):
    return ProjectFactory(
        team=team,
        title="Água",
        summary="Resumo antigo",
        declaration_accepted_at=timezone.now(),
    )


def save(project, leader, **fields):
    body = {"title": "Água", "summary": "Resumo antigo", **fields}
    return save_project_details(actor=leader, team=project.team, **body)


def test_primeiro_cadastro_nao_cria_revisao(team, leader):
    project = ProjectFactory(team=team, title="", summary="")

    save_project_details(
        actor=leader,
        team=team,
        title="Água",
        summary="Resumo",
        accept_declaration=True,
    )

    assert not project.revisions.exists()


def test_uma_revisao_com_os_campos_alterados(project, leader):
    save(project, leader, summary="Resumo novo", problem="Vazamentos.")

    revision = project.revisions.get()
    assert revision.edited_by_id == leader.pk
    assert revision.changes == [
        {"field": "summary", "previous": "Resumo antigo", "current": "Resumo novo"},
        {"field": "problem", "previous": "", "current": "Vazamentos."},
    ]


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"title": "  Água  ", "summary": " Resumo antigo\n", "problem": "   "},
    ],
)
def test_salvar_sem_mudar_ou_so_espacos_nao_cria(project, leader, fields):
    save(project, leader, **fields)

    assert not project.revisions.exists()


def test_espaco_gravado_pelo_admin_nao_conta_como_mudanca(project, leader):
    project.summary = "Resumo antigo  "
    project.save()

    save(project, leader)

    assert not project.revisions.exists()


def test_lista_a_mais_recente_primeiro_conforme_o_contrato(project, leader):
    save(project, leader, summary="Segundo")
    save(project, leader, summary="Terceiro")

    response = client_for(leader).get(revisions_url(project))

    assert response.status_code == 200
    body = response.json()
    contract = {"type": "array", "items": schema("ProjectRevision")}
    assert mismatches(body, contract) == []
    assert [item["changes"][0]["current"] for item in body] == ["Terceiro", "Segundo"]
    assert body[0]["edited_by"] == {"user_id": leader.pk, "name": leader.name}
    assert body[0]["created_at"]


def test_sem_alteracao_a_lista_vem_vazia(project, leader):
    assert client_for(leader).get(revisions_url(project)).json() == []


def test_integrante_professor_do_curso_e_admin_leem(project, leader):
    save(project, leader, summary="Novo")
    member = TeamMemberFactory(team=project.team).student.user
    teacher = TeacherCourseFactory(course=project.challenge.course).teacher.user
    admin_user = UserFactory(role=UserRole.ADMIN)

    for user in (member, teacher, admin_user):
        response = client_for(user).get(revisions_url(project))
        assert response.status_code == 200
        assert len(response.json()) == 1


@pytest.mark.parametrize(
    ("make_user", "code"),
    [
        (lambda: StudentFactory().user, "project_access_denied"),
        (lambda: TeacherCourseFactory().teacher.user, "project_access_denied"),
        (lambda: TeacherFactory().user, "project_access_denied"),
        (lambda: ExternalReviewerFactory().user, "permission_denied"),
    ],
)
def test_terceiros_nao_leem(project, make_user, code):
    response = client_for(make_user()).get(revisions_url(project))

    assert response.status_code == 403
    assert response.data["error"]["code"] == code


def test_exige_login_e_projeto_existente(project, leader):
    assert APIClient().get(revisions_url(project)).status_code == 401
    missing = client_for(leader).get("/api/projects/999999/revisions")
    assert missing.status_code == 404


def test_rotas_publicas_nao_trazem_revisoes(project, leader):
    save(project, leader, summary="Resumo novo")

    for path in ("/api/public/projects", f"/api/public/projects/{project.pk}"):
        response = APIClient().get(path)
        assert response.status_code == 200
        body = json.dumps(response.json())
        assert "Resumo antigo" not in body
        assert "revisions" not in body


def test_consulta_nao_cresce_com_o_numero_de_revisoes(
    project, leader, django_assert_max_num_queries
):
    for number in range(5):
        save(project, leader, summary=f"Resumo {number}")
    client = APIClient()
    client.force_authenticate(user=UserFactory(role=UserRole.ADMIN))

    with django_assert_max_num_queries(3):
        assert len(client.get(revisions_url(project)).json()) == 5


def test_admin_do_django_so_consulta(rf):
    model_admin = admin.site._registry[ProjectRevision]
    request = rf.get("/")

    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)


@pytest.mark.parametrize("who", ["ex_integrante", "professor_com_vinculo_inativo"])
def test_quem_perdeu_o_vinculo_deixa_de_ler(project, who):
    if who == "ex_integrante":
        member = TeamMemberFactory(team=project.team)
        user = member.student.user
        link, saida = member, {"left_at": timezone.now()}
    else:
        link = TeacherCourseFactory(course=project.challenge.course)
        user, saida = link.teacher.user, {}
    assert client_for(user).get(revisions_url(project)).status_code == 200

    type(link).objects.filter(pk=link.pk).update(active=False, **saida)

    response = client_for(user).get(revisions_url(project))
    assert response.status_code == 403
    assert response.data["error"]["code"] == "project_access_denied"


def test_salvamento_recusado_nao_cria_revisao(team, project, leader):
    other = TeamFactory(edition=team.edition)
    ProjectFactory(team=other, title="Energia")

    with pytest.raises(ProjectTitleTaken):
        save(project, leader, title="ENERGIA", summary="Resumo novo")

    assert not project.revisions.exists()
