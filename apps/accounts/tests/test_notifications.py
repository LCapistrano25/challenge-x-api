"""Aviso ao novo coordenador sobre os pedidos de liderança pendentes (RF40)."""

import pytest

from apps.accounts.enums import UserRole
from apps.accounts.factories import (
    StudentFactory,
    TeacherCourseFactory,
    TeacherFactory,
    UserFactory,
)
from apps.accounts.use_cases.update_teacher import update_teacher
from apps.notifications.models import Notification
from apps.projects.factories import ProjectFactory
from apps.teams.enums import RequestStatus
from apps.teams.factories import LeadershipRequestFactory, TeamFactory

pytestmark = pytest.mark.django_db


def pending_request(course, **team_fields):
    team = TeamFactory(leader=False, **team_fields)
    project = ProjectFactory(team=team, challenge__course=course)
    request = LeadershipRequestFactory(
        team=team, requester=StudentFactory(course=project.challenge.course)
    )
    return request


def make_coordinator(teacher, course):
    return update_teacher(
        actor=UserFactory(role=UserRole.ADMIN),
        user_id=teacher.pk,
        courses=[{"course_id": course.pk, "active": True, "is_coordinator": True}],
    )


def test_novo_coordenador_e_avisado_dos_pedidos_pendentes_do_curso():
    link = TeacherCourseFactory()
    course = link.course
    open_one = pending_request(course)
    pending_request(course, disqualified=True)
    pending_request(TeacherCourseFactory().course)  # outro curso
    decided = pending_request(course)
    decided.status = RequestStatus.REJECTED
    decided.save()

    make_coordinator(link.teacher, course)

    [sent] = Notification.objects.all()
    assert sent.user == link.teacher.user
    assert sent.title == "Pedido de liderança aguardando você"
    assert sent.link == f"/equipes/{open_one.team_id}"


def test_quem_ja_era_coordenador_nao_e_avisado_de_novo():
    link = TeacherCourseFactory(is_coordinator=True)
    pending_request(link.course)

    make_coordinator(link.teacher, link.course)

    assert not Notification.objects.exists()


def test_tirar_a_marca_nao_avisa_ninguem():
    link = TeacherCourseFactory(is_coordinator=True)
    pending_request(link.course)

    update_teacher(
        actor=UserFactory(role=UserRole.ADMIN),
        user_id=link.teacher.pk,
        courses=[
            {"course_id": link.course.pk, "active": True, "is_coordinator": False}
        ],
    )

    assert not Notification.objects.exists()


def test_substituir_o_coordenador_avisa_so_o_novo():
    old = TeacherCourseFactory(is_coordinator=True)
    new = TeacherCourseFactory(course=old.course, teacher=TeacherFactory())
    pending_request(old.course)

    make_coordinator(new.teacher, old.course)

    assert {n.user for n in Notification.objects.all()} == {new.teacher.user}
