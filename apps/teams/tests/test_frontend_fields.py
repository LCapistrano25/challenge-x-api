"""Campos calculados que as telas de equipe usam (#338)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APIClient

from apps.accounts.factories import StudentFactory
from apps.core.tests.contract import mismatches, schema
from apps.editions.enums import EditionStatus, StageKind
from apps.editions.factories import EditionFactory, StageFactory
from apps.projects.factories import DeadlineExtensionFactory, ProjectFactory
from apps.teams.enums import InvitationStatus, MemberRole
from apps.teams.factories import InvitationFactory, TeamFactory, TeamMemberFactory

pytestmark = pytest.mark.django_db


def _get(student, url):
    client = APIClient()
    client.force_authenticate(user=student.user)
    response = client.get(url)
    assert response.status_code == 200
    return response.data


def _formation(edition):
    return StageFactory(
        edition=edition,
        formation=True,
        starts_at=timezone.now() - timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=7),
    )


def _leader_of(team):
    student = team.members.get(role=MemberRole.LEADER, active=True).student
    return {
        "name": student.user.name,
        "course": {"id": student.course_id, "name": student.course.name},
    }


def _my_invitation(invitation):
    [data] = _get(invitation.student, "/api/me/invitations")
    assert mismatches(data, schema("Invitation")) == []
    return data


def test_painel_informa_os_limites_de_integrantes_da_edicao():
    EditionFactory(status=EditionStatus.PUBLISHED, min_members=2, max_members=6)

    data = _get(StudentFactory(), "/api/me/dashboard")

    assert (data["min_members"], data["max_members"]) == (2, 6)
    assert mismatches(data, schema("StudentDashboard")) == []


def test_painel_informa_o_prazo_da_equipe_com_prorrogacao():
    """team_ends_at no painel: prorrogação da equipe; nulo fora de entrega (#368)."""
    edition = EditionFactory(status=EditionStatus.PUBLISHED)
    now = timezone.now()
    formation = StageFactory(edition=edition, order=1, kind=StageKind.FORMATION)
    entrega = StageFactory(
        edition=edition,
        order=2,
        starts_at=now - timedelta(days=5),
        ends_at=now - timedelta(days=1),
    )
    student = StudentFactory()
    team = TeamFactory(edition=edition)
    TeamMemberFactory(team=team, student=student)
    project = ProjectFactory(team=team)
    extension = DeadlineExtensionFactory(
        project=project, stage=entrega, ends_at=now + timedelta(days=2)
    )

    data = _get(student, "/api/me/dashboard")

    by_stage = {item["stage"]["id"]: item for item in data["stages"]}
    assert by_stage[entrega.pk]["team_ends_at"] == extension.ends_at
    assert by_stage[formation.pk]["team_ends_at"] is None
    assert mismatches(data, schema("StudentDashboard")) == []


def test_painel_sem_edicao_publicada_nao_informa_limites():
    data = _get(StudentFactory(), "/api/me/dashboard")

    assert (data["min_members"], data["max_members"]) == (None, None)
    assert mismatches(data, schema("StudentDashboard")) == []


def test_listagem_informa_o_lider_da_equipe():
    team = TeamFactory()

    data = _get(StudentFactory(), "/api/teams")

    assert data["results"][0]["leader"] == _leader_of(team)
    assert mismatches(data, schema("PaginatedTeamListing")) == []


def test_listagem_de_equipe_sem_lider_informa_nulo():
    TeamFactory(leader=False)

    data = _get(StudentFactory(), "/api/teams")

    assert data["results"][0]["leader"] is None
    assert mismatches(data, schema("PaginatedTeamListing")) == []


def test_convite_pendente_informa_lider_e_prazo_da_formacao():
    team = TeamFactory()
    stage = _formation(team.edition)

    data = _my_invitation(InvitationFactory(team=team))

    assert data["leader"] == _leader_of(team)
    assert parse_datetime(data["expires_at"]) == stage.ends_at


@pytest.mark.parametrize("extension_days", [2, -2])
def test_prazo_do_convite_e_o_mais_tarde_entre_etapa_e_janela_extra(extension_days):
    # -2: a etapa foi adiada para depois da janela extra já concedida (#333).
    team = TeamFactory()
    stage = _formation(team.edition)
    team.formation_extended_until = stage.ends_at + timedelta(days=extension_days)
    team.save()

    data = _my_invitation(InvitationFactory(team=team))

    expected = max(stage.ends_at, team.formation_extended_until)
    assert parse_datetime(data["expires_at"]) == expected


def test_convite_respondido_nao_tem_prazo():
    team = TeamFactory()
    _formation(team.edition)
    invitation = InvitationFactory(team=team, status=InvitationStatus.DECLINED)

    assert _my_invitation(invitation)["expires_at"] is None


def test_convite_sem_etapa_de_formacao_nao_tem_prazo():
    assert _my_invitation(InvitationFactory())["expires_at"] is None


def test_convite_de_equipe_sem_lider_informa_nulo():
    invitation = InvitationFactory(team=TeamFactory(leader=False))

    assert _my_invitation(invitation)["leader"] is None
