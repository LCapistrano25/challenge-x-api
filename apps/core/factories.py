import factory
from factory.django import DjangoModelFactory

from apps.core.models import Course, Sdg


class CourseFactory(DjangoModelFactory):
    class Meta:
        model = Course

    name = factory.Sequence(lambda n: f"Curso {n}")
    term_count = 8


class SdgFactory(DjangoModelFactory):
    class Meta:
        model = Sdg
        # As 17 ODS já vêm do seed; reaproveita em vez de duplicar.
        django_get_or_create = ("number",)

    number = factory.Sequence(lambda n: n % 17 + 1)
    title = factory.LazyAttribute(lambda o: f"ODS {o.number}")

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        sdg = super()._create(model_class, *args, **kwargs)
        # O get_or_create ignoraria active=False numa ODS que o seed já criou.
        if "active" in kwargs and sdg.active != kwargs["active"]:
            sdg.active = kwargs["active"]
            sdg.save(update_fields=["active", "updated_at"])
        return sdg
