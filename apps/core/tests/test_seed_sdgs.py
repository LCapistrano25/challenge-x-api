from importlib import import_module

import pytest
from django.apps import apps

from apps.core.models import Sdg

pytestmark = pytest.mark.django_db


def seed():
    import_module("apps.core.migrations.0005_seed_remaining_sdgs").seed(apps, None)


def test_banco_nasce_com_as_17_ods():
    assert list(Sdg.objects.values_list("number", flat=True)) == list(range(1, 18))
    assert not Sdg.objects.filter(description="").exists()


def test_seed_nao_sobrescreve_ods_editada_nem_apaga():
    Sdg.objects.filter(number=4).update(title="Editada", description="", active=False)
    Sdg.objects.filter(number=5).delete()

    seed()

    editada = Sdg.objects.get(number=4)
    assert (editada.title, editada.description, editada.active) == (
        "Editada",
        "",
        False,
    )
    assert Sdg.objects.get(number=5).title == "Igualdade de Gênero"
    assert Sdg.objects.count() == 17
