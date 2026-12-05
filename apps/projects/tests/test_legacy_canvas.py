"""Entrega antiga, com o canvas de nove blocos, continua avaliável (RF38)."""

import pytest

from apps.editions.enums import FieldKind
from apps.editions.factories import StageSubmissionFieldFactory
from apps.evaluations.tests.test_api import client_for, corpo, ctx  # noqa: F401
from apps.projects.factories import SubmissionItemFactory
from apps.projects.models import SubmissionVersion
from apps.projects.tests.conftest import legacy_canvas

pytestmark = pytest.mark.django_db


def test_entrega_com_canvas_antigo_pode_ser_avaliada(ctx):  # noqa: F811
    version = SubmissionVersion.objects.get()
    SubmissionItemFactory(
        version=version,
        field=StageSubmissionFieldFactory(
            stage=version.submission.stage, kind=FieldKind.CANVAS
        ),
        kind=FieldKind.CANVAS,
        link="",
        content=legacy_canvas(),
    )

    response = client_for(ctx.user).put(
        ctx.url, corpo(ctx, status="FINALIZED"), format="json"
    )

    assert response.status_code == 200, response.data
    assert response.data["status"] == "FINALIZED"
