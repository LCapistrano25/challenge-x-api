"""Avisos do app evaluations (RF12, RF37)."""

import pytest

from apps.accounts.enums import UserRole
from apps.accounts.factories import UserFactory
from apps.editions.factories import EditionReviewerFactory
from apps.evaluations.factories import FinalFormFactory, FinalQuestionFactory
from apps.evaluations.models import ProjectEvaluator
from apps.evaluations.tests.test_draw_evaluators import (  # noqa: F401
    challenge,
    draw,
    edition,
    projects,
    teachers,
)
from apps.evaluations.use_cases.publish_final_form import publish_final_form
from apps.evaluations.use_cases.replace_evaluator import replace_evaluator
from apps.notifications.models import Notification, NotificationType

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return UserFactory(role=UserRole.ADMIN)


def test_formulario_publicado_avisa_os_avaliadores_da_edicao(admin):
    form = FinalFormFactory()
    FinalQuestionFactory(form=form)
    link = EditionReviewerFactory(edition=form.edition)
    EditionReviewerFactory()  # outra edição

    publish_final_form(actor=admin, form=form)

    [sent] = Notification.objects.all()
    assert sent.user == link.reviewer.user
    assert sent.type == NotificationType.EVALUATION
    assert sent.title == "Formulário final publicado"
    assert sent.link == "/evaluator/finalists"


def test_sorteio_avisa_cada_professor_do_projeto(edition, challenge):  # noqa: F811
    (project,) = projects(challenge)
    teachers(challenge.course, 2)

    draw(edition)
    draw(edition)

    sent = Notification.objects.all()
    assert sorted(n.user_id for n in sent) == sorted(
        ProjectEvaluator.objects.values_list("teacher_id", flat=True)
    )
    assert sent[0].title == "Projeto atribuído a você"
    assert project.team.name in sent[0].message
    assert sent[0].link == "/teacher/projects"


def test_troca_avisa_o_substituto(admin, edition, challenge):  # noqa: F811
    (project,) = projects(challenge)
    teachers(challenge.course, 2)
    draw(edition)
    (substitute,) = teachers(challenge.course, 1)
    leaving = project.evaluators.first()
    Notification.objects.all().delete()

    replace_evaluator(
        actor=admin,
        project=project,
        teacher_id=leaving.teacher_id,
        substitute_id=substitute.pk,
    )

    [sent] = Notification.objects.all()
    assert sent.user_id == substitute.pk
    assert sent.title == "Projeto atribuído a você"
