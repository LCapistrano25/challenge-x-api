"""Quem vê o `about` e bordas dos cursos procurados e do resumo (perfil e equipes)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.enums import UserRole
from apps.accounts.factories import StudentFactory, TeacherCourseFactory, UserFactory
from apps.core.factories import CourseFactory
from apps.projects.factories import ProjectFactory
from apps.teams.factories import JoinRequestFactory, TeamFactory, TeamMemberFactory
from apps.teams.tests.test_rename_team import open_formation

pytestmark = pytest.mark.django_db

SECRET = "SEGREDO-DE-APRESENTACAO"


def get(user, url):
    client = APIClient()
    if user is not None:
        client.force_login(user)
    return client.get(url)


def leader_of(team):
    return team.members.get(role="LEADER", active=True).student.user


@pytest.fixture
def team():
    team = TeamFactory()
    ProjectFactory(team=team)
    TeamMemberFactory(team=team, student=StudentFactory(about=SECRET))
    return team


def test_detalhe_mostra_o_about_a_integrante_professor_do_curso_e_admin(team):
    course = team.project.challenge.course
    teacher = TeacherCourseFactory(course=course).teacher.user
    admin = UserFactory(role=UserRole.ADMIN)

    for user in (leader_of(team), teacher, admin):
        response = get(user, f"/api/teams/{team.pk}")
        assert response.status_code == 200
        assert SECRET in response.content.decode()


def test_detalhe_nao_mostra_o_about_a_quem_nao_e_da_equipe(team):
    other_teacher = TeacherCourseFactory(course=CourseFactory()).teacher.user
    outsiders = [
        StudentFactory().user,
        leader_of(TeamFactory()),
        other_teacher,
        None,
    ]

    for user in outsiders:
        response = get(user, f"/api/teams/{team.pk}")
        assert response.status_code in (401, 404)
        assert SECRET not in response.content.decode()


def test_integrante_que_saiu_nao_aparece_com_o_about(team):
    team.members.filter(student__about=SECRET).update(
        active=False, left_at=timezone.now()
    )

    response = get(leader_of(team), f"/api/teams/{team.pk}")

    assert SECRET not in response.content.decode()


def test_pedidos_da_equipe_so_para_a_lideranca(team):
    JoinRequestFactory(team=team, student=StudentFactory(about=SECRET))
    member = team.members.get(student__about=SECRET).student.user
    outsiders = [
        member,
        leader_of(TeamFactory()),
        UserFactory(role=UserRole.ADMIN),
        TeacherCourseFactory().teacher.user,
        None,
    ]

    for user in outsiders:
        response = get(user, f"/api/teams/{team.pk}/join-requests")
        assert response.status_code in (401, 403, 404)
        assert SECRET not in response.content.decode()


def test_meus_pedidos_nao_trazem_o_about_de_outro_aluno(team):
    other = StudentFactory(about=SECRET)
    JoinRequestFactory(team=team, student=other)
    viewer = StudentFactory()

    response = get(viewer.user, "/api/me/join-requests")

    assert SECRET not in response.content.decode()


def test_convites_e_rotas_publicas_nao_trazem_o_about(team):
    student = StudentFactory(about=SECRET)
    viewer = StudentFactory()
    urls = [
        (viewer.user, "/api/me/invitations"),
        (viewer.user, "/api/me/dashboard"),
        (UserFactory(role=UserRole.ADMIN), "/api/admin/teams"),
        (None, "/api/public/projects"),
        (None, f"/api/public/projects/{team.project.pk}"),
    ]
    JoinRequestFactory(team=team, student=student)

    for user, url in urls:
        response = get(user, url)
        assert SECRET not in response.content.decode(), url


def test_resumo_nao_traz_o_e_mail_do_orientador():
    team = TeamFactory()
    ProjectFactory(
        team=team, advisor_name="Prof. Sigilo", advisor_email="sigilo@exemplo.com"
    )

    row = next(
        r
        for r in get(StudentFactory().user, "/api/teams").json()["results"]
        if r["id"] == team.pk
    )

    assert row["project"]["advisor_name"] == "Prof. Sigilo"
    assert "advisor_email" not in row["project"]
    assert "sigilo@" not in str(row["project"])


def _count(queries, table):
    return [q for q in queries if f'FROM "{table}"' in q["sql"]]


def test_meus_pedidos_nao_consultam_projeto_nem_curso_por_pedido():
    student = StudentFactory()
    for _ in range(3):
        JoinRequestFactory(
            team=ProjectFactory(team=TeamFactory()).team, student=student
        )
    client = APIClient()
    client.force_login(student.user)

    with CaptureQueriesContext(connection) as queries:
        response = client.get("/api/me/join-requests")

    assert len(response.json()) == 3
    assert _count(queries, "projects_project") == []


def test_pedidos_da_lideranca_nao_consultam_projeto_por_pedido():
    team = TeamFactory()
    ProjectFactory(team=team)
    for _ in range(3):
        JoinRequestFactory(team=team, student=StudentFactory())
    client = APIClient()
    client.force_login(leader_of(team))

    with CaptureQueriesContext(connection) as queries:
        response = client.get(f"/api/teams/{team.pk}/join-requests")

    assert len(response.json()) == 3
    assert len(queries) <= 8, [q["sql"][:80] for q in queries]


def test_listagem_nao_consulta_cursos_procurados_por_equipe():
    courses = [CourseFactory() for _ in range(2)]
    for _ in range(3):
        TeamFactory().wanted_courses.set(courses)
    client = APIClient()
    client.force_login(StudentFactory().user)

    with CaptureQueriesContext(connection) as queries:
        response = client.get("/api/teams")

    assert len(response.json()["results"]) == 3
    assert len(_count(queries, "core_course")) <= 2, [q["sql"][:90] for q in queries]


@pytest.mark.parametrize(
    "ids",
    [
        None,
        [True],
        [None],
        {"a": 1},
        [[1]],
        [1.5],
        [1.0],
        ["1"],
    ],
)
def test_cursos_procurados_de_tipo_errado_sao_400(ids):
    team = TeamFactory()
    open_formation(team.edition)
    client = APIClient()
    client.force_login(leader_of(team))

    response = client.patch(
        f"/api/teams/{team.pk}",
        {"name": "Nova", "wanted_course_ids": ids},
        format="json",
    )

    assert response.status_code == 400, response.content
    assert not team.wanted_courses.exists()


def test_repetir_o_mesmo_patch_nao_muda_o_resultado():
    team = TeamFactory()
    open_formation(team.edition)
    course = CourseFactory()
    client = APIClient()
    client.force_login(leader_of(team))
    body = {"name": "Nova", "wanted_course_ids": [course.pk]}

    first = client.patch(f"/api/teams/{team.pk}", body, format="json")
    second = client.patch(f"/api/teams/{team.pk}", body, format="json")

    assert first.status_code == second.status_code == 200
    assert first.json()["wanted_courses"] == second.json()["wanted_courses"]
    assert team.wanted_courses.count() == 1


def test_cursos_procurados_acima_de_50_itens_sao_400():
    team = TeamFactory()
    open_formation(team.edition)
    ids = [CourseFactory().pk for _ in range(51)]
    client = APIClient()
    client.force_login(leader_of(team))

    response = client.patch(
        f"/api/teams/{team.pk}",
        {"name": "Nova", "wanted_course_ids": ids},
        format="json",
    )

    assert response.status_code == 400, response.content
    assert "wanted_course_ids" in response.json()["error"]["details"]
