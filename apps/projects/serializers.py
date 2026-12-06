import json

from django.core.validators import URLValidator
from django.urls import reverse
from rest_framework import serializers

from apps.editions.enums import FieldKind
from apps.editions.models import Category, Challenge, StageSubmissionField
from apps.projects.models import SubmissionVersion
from apps.projects.selectors import (
    get_delivery_status,
    get_details_editable_until,
    get_official_version,
    get_phase_status,
    get_submission_deadline,
    get_team_courses,
)


class StrictSerializer(serializers.Serializer):
    """Corpo de escrita que recusa campo desconhecido com 400 (#349)."""

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = sorted(set(data) - set(self.fields))
            if unknown:
                raise serializers.ValidationError(
                    {field: "Campo não permitido." for field in unknown}
                )
        return super().to_internal_value(data)


class ChallengeSelectionSerializer(StrictSerializer):
    # Desafio inexistente sai como erro de validação; a elegibilidade é do caso de uso.
    challenge_id = serializers.PrimaryKeyRelatedField(
        queryset=Challenge.objects.all(), source="challenge"
    )


class CategorySelectionSerializer(StrictSerializer):
    # Categoria inexistente sai como erro de validação; o resto é do caso de uso.
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category"
    )


class ProjectDetailsSerializer(StrictSerializer):
    title = serializers.CharField(max_length=200)
    summary = serializers.CharField()
    objective = serializers.CharField(required=False, allow_blank=True, default="")
    problem = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    methodology = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    target_audience = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    location = serializers.CharField(
        max_length=200, required=False, allow_blank=True, default=""
    )
    advisor_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    advisor_email = serializers.EmailField(
        max_length=254, required=False, allow_blank=True, default=""
    )
    # O URLField sozinho aceita ftp; o link público é só http e https.
    reference_url = serializers.URLField(
        max_length=1000,
        required=False,
        allow_blank=True,
        default="",
        validators=[URLValidator(schemes=["http", "https"])],
    )
    accept_declaration = serializers.BooleanField(required=False, default=False)


class CourseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class SdgSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.IntegerField()
    title = serializers.CharField()


class ChallengeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    description = serializers.CharField()
    course = CourseSerializer()
    sdg = SdgSerializer()


class CategoryRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class CategoryOptionSerializer(CategoryRefSerializer):
    description = serializers.CharField(allow_blank=True)


class ProjectOptionsSerializer(serializers.Serializer):
    challenges = ChallengeSerializer(many=True)
    categories = CategoryOptionSerializer(many=True)


class ProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    team_id = serializers.IntegerField()
    edition_id = serializers.IntegerField()
    challenge = ChallengeSerializer(allow_null=True)
    category = CategoryRefSerializer(allow_null=True)
    title = serializers.CharField()
    summary = serializers.CharField()
    objective = serializers.CharField()
    problem = serializers.CharField()
    methodology = serializers.CharField()
    target_audience = serializers.CharField()
    location = serializers.CharField()
    advisor_name = serializers.CharField()
    advisor_email = serializers.CharField()
    reference_url = serializers.CharField()
    # Quem marcou fica só no banco (#418).
    declaration_accepted_at = serializers.DateTimeField(allow_null=True)
    details_editable_until = serializers.SerializerMethodField()
    status = serializers.CharField()
    courses = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    def get_details_editable_until(self, project):
        until = get_details_editable_until(project)
        return until and serializers.DateTimeField().to_representation(until)

    def get_courses(self, project):
        return CourseSerializer(get_team_courses(project.team), many=True).data


class DeliverableItemWriteSerializer(serializers.Serializer):
    # Campo inexistente sai como erro de validação; o resto é da regra do caso de uso.
    field_id = serializers.PrimaryKeyRelatedField(
        queryset=StageSubmissionField.objects.all(), source="field"
    )
    link = serializers.URLField(max_length=1000, required=False)
    # Posição do arquivo em files[] (multipart, P-43).
    file_index = serializers.IntegerField(min_value=0, required=False)
    # Canvas ou SWOT preenchido no sistema; o formato é checado em rules.py.
    content = serializers.JSONField(required=False)
    # Texto do campo TEXT (#399); vazio e tamanho são checados em rules.py.
    text = serializers.JSONField(required=False)

    def validate_text(self, value):
        if not isinstance(value, str):
            raise serializers.ValidationError("Informe o texto.")
        return value.strip()

    def validate(self, attrs):
        keys = ("link", "file_index", "content", "text")
        if sum(key in attrs for key in keys) != 1:
            raise serializers.ValidationError(
                "Informe link, file_index, content ou text no item, apenas um deles."
            )
        return attrs


class DeliverableSubmissionSerializer(serializers.Serializer):
    """Corpo do envio: JSON só com links, ou multipart com `items` em string JSON.

    Os arquivos vêm do contexto (`context["files"]`, a lista de `files[]`); cada
    `file_index` é trocado pelo arquivo, e o resultado já tem o formato do caso de
    uso: {"field", "link"} ou {"field", "file"}.
    """

    items = DeliverableItemWriteSerializer(many=True, allow_empty=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def to_internal_value(self, data):
        raw_items = data.get("items") if hasattr(data, "get") else None
        if isinstance(raw_items, str):
            try:
                parsed = json.loads(raw_items)
            except ValueError:
                raise serializers.ValidationError(
                    {"items": ["O campo items não é um JSON válido."]}
                ) from None
            # Dicionário comum: o QueryDict do multipart confunde o serializer aninhado.
            data = {"items": parsed}
            if "notes" in self.initial_data:
                data["notes"] = self.initial_data["notes"]
        return super().to_internal_value(data)

    def validate(self, attrs):
        files = self.context.get("files", [])
        used = set()
        items = []
        for raw in attrs["items"]:
            if "content" in raw:
                items.append({"field": raw["field"], "content": raw["content"]})
                continue
            if "text" in raw:
                items.append({"field": raw["field"], "text": raw["text"]})
                continue
            if "file_index" not in raw:
                items.append({"field": raw["field"], "link": raw["link"]})
                continue
            index = raw["file_index"]
            if index >= len(files):
                raise serializers.ValidationError(
                    {"items": f"Não há arquivo na posição {index} de files[]."}
                )
            if index in used:
                raise serializers.ValidationError(
                    {"items": "O mesmo arquivo foi usado em mais de um item."}
                )
            used.add(index)
            items.append({"field": raw["field"], "file": files[index]})
        if len(used) != len(files):
            raise serializers.ValidationError(
                {"files": "Há arquivo enviado sem item correspondente."}
            )
        attrs["items"] = items
        return attrs


class UserSummarySerializer(serializers.Serializer):
    user_id = serializers.IntegerField(source="pk")
    name = serializers.CharField()


class ProjectRevisionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    edited_by = UserSummarySerializer(source="edited_by.user")
    created_at = serializers.DateTimeField()
    changes = serializers.JSONField()


class DeliverableItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    field_id = serializers.IntegerField(allow_null=True)
    type = serializers.CharField(source="kind")
    link = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    size_bytes = serializers.IntegerField(allow_null=True)
    content = serializers.SerializerMethodField()
    text = serializers.SerializerMethodField()

    # O texto do campo TEXT fica no mesmo JSON do canvas, mas sai em `text` (#399).
    def get_content(self, item):
        return None if item.kind == FieldKind.TEXT else item.content

    def get_text(self, item):
        return item.content if item.kind == FieldKind.TEXT else None

    # Campo vazio no banco vira nulo no contrato.
    def get_link(self, item):
        return item.link or None

    def get_file_url(self, item):
        # Caminho autenticado da API; a chave do armazenamento nunca sai daqui.
        if item.kind != FieldKind.FILE:
            return None
        return reverse("deliverable-item-file", args=[item.pk])

    def get_file_name(self, item):
        return item.file_name or None


class ReceiptSerializer(serializers.Serializer):
    verification_code = serializers.CharField()
    file_url = serializers.SerializerMethodField()
    generated_at = serializers.DateTimeField()

    def get_file_url(self, receipt):
        return receipt.file_url or None


class TeamRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    code = serializers.CharField()


class ProjectRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()


class StageRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    order = serializers.IntegerField()


class ReceiptDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    version_id = serializers.IntegerField()
    number = serializers.IntegerField(source="version.number")
    verification_code = serializers.CharField()
    file_url = serializers.SerializerMethodField()
    generated_at = serializers.DateTimeField()
    team = TeamRefSerializer(source="version.submission.project.team")
    project = ProjectRefSerializer(source="version.submission.project")
    stage = StageRefSerializer(source="version.submission.stage")
    submitted_at = serializers.DateTimeField(source="version.submitted_at")

    # Campo vazio no banco vira nulo no contrato; o PDF ainda não é gerado.
    def get_file_url(self, receipt):
        return receipt.file_url or None


class DeliverableVersionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.IntegerField()
    submitted_by = UserSummarySerializer(source="submitted_by.user")
    submitted_at = serializers.DateTimeField()
    notes = serializers.SerializerMethodField()
    items = DeliverableItemSerializer(many=True)
    receipt = ReceiptSerializer(allow_null=True)

    def get_notes(self, version):
        return version.notes or None


class DeliverableFieldSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.CharField()
    label = serializers.CharField()
    required = serializers.BooleanField()
    formats = serializers.SerializerMethodField()
    max_size_mb = serializers.IntegerField(allow_null=True)

    def get_formats(self, field):
        return field.formats or None


class StageScheduleSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    order = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    kind = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    evaluation_ends_at = serializers.DateTimeField(allow_null=True)
    scored = serializers.BooleanField()
    max_score = serializers.DecimalField(
        max_digits=4, decimal_places=2, allow_null=True
    )
    phase_status = serializers.SerializerMethodField()
    videos = serializers.JSONField()

    def get_phase_status(self, stage):
        return get_phase_status(stage)


class StageDeliverableSerializer(serializers.Serializer):
    """Entrega de uma etapa; o contexto traz o projeto (`self.context["project"]`)."""

    stage = StageScheduleSerializer(source="*")
    fields = DeliverableFieldSerializer(source="submission_fields", many=True)
    status = serializers.SerializerMethodField()
    team_ends_at = serializers.SerializerMethodField()
    official_version_id = serializers.SerializerMethodField()
    versions = serializers.SerializerMethodField()

    def get_status(self, stage):
        return get_delivery_status(self.context["project"], stage)

    def get_team_ends_at(self, stage):
        deadline = get_submission_deadline(self.context["project"], stage)
        return serializers.DateTimeField().to_representation(deadline)

    def get_official_version_id(self, stage):
        version = get_official_version(self.context["project"], stage)
        return version.pk if version else None

    def get_versions(self, stage):
        versions = (
            SubmissionVersion.objects.filter(
                submission__project=self.context["project"], submission__stage=stage
            )
            .select_related("submitted_by__user", "receipt")
            .prefetch_related("items")
            .order_by("-number")
        )
        return DeliverableVersionSerializer(versions, many=True).data


class DeadlineExtensionWriteSerializer(serializers.Serializer):
    stage_id = serializers.IntegerField()
    ends_at = serializers.DateTimeField()
    reason = serializers.CharField()


class DeadlineExtensionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    team_id = serializers.IntegerField(source="project.team_id")
    project_id = serializers.IntegerField()
    stage_id = serializers.IntegerField()
    ends_at = serializers.DateTimeField()
    reason = serializers.CharField()
    granted_by = serializers.IntegerField(source="granted_by_id")
    granted_at = serializers.DateTimeField()
