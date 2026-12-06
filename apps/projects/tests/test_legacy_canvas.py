# ruff: noqa: F811 (as fixtures importadas voltam como parâmetros)
"""Entrega antiga, com o canvas de nove blocos, continua avaliável (RF38)."""

import pytest

from apps.editions.enums import FieldKind
from apps.editions.factories import StageSubmissionFieldFactory
from apps.evaluations.tests.test_api import client_for, corpo, ctx  # noqa: F401
from apps.projects.factories import (
    SubmissionFactory,
    SubmissionItemFactory,
    SubmissionVersionFactory,
)
from apps.projects.models import SubmissionVersion
from apps.projects.tests.conftest import legacy_canvas, valid_canvas
from apps.projects.tests.test_api import (  # noqa: F401
    client_for as project_client,
)
from apps.projects.tests.test_api import (  # noqa: F401
    deliverables_url,
    dleader,
    dproject,
    dstage,
    post_version,
)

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


def test_reenvio_com_seis_blocos_mantem_a_versao_antiga_de_nove_legivel(
    dproject, dleader, dstage
):
    field = StageSubmissionFieldFactory(stage=dstage, kind=FieldKind.CANVAS)
    old = SubmissionVersionFactory(
        submission=SubmissionFactory(project=dproject, stage=dstage),
        submitted_by=dleader.student,
    )
    SubmissionItemFactory(
        version=old,
        field=field,
        kind=FieldKind.CANVAS,
        link="",
        content=legacy_canvas(),
    )

    # O formato antigo continua recusado em envio novo; o de seis blocos entra.
    assert (
        post_version(
            dleader,
            dproject,
            dstage,
            {"items": [{"field_id": field.pk, "content": legacy_canvas()}]},
        ).status_code
        == 400
    )
    response = post_version(
        dleader,
        dproject,
        dstage,
        {"items": [{"field_id": field.pk, "content": valid_canvas()}]},
    )

    assert response.status_code == 201, response.data
    listed = project_client(dleader).get(deliverables_url(dproject))
    versions = listed.data[0]["versions"]
    assert len(versions) == 2
    contents = [v["items"][0]["content"] for v in versions]
    assert legacy_canvas() in contents
    assert valid_canvas() in contents
