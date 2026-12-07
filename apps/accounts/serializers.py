from rest_framework import serializers

from apps.accounts.rules import MICROSOFT_ROLES

# Formato e unicidade do nome ficam em rules.py, chamadas pelos casos de uso.
INSTITUTIONAL_ROLE_CHOICES = sorted(MICROSOFT_ROLES)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().lower()


class MicrosoftLoginSerializer(serializers.Serializer):
    code = serializers.CharField()


class TermsAcceptanceSerializer(serializers.Serializer):
    # A versão atual é conferida em rules.py, chamada pelo caso de uso.
    accepted_terms_version = serializers.CharField(max_length=20)


class StudentProfileSerializer(TermsAcceptanceSerializer):
    registration_number = serializers.CharField(max_length=30)
    course_id = serializers.IntegerField()
    term = serializers.IntegerField(min_value=1)


class TeacherProfileSerializer(TermsAcceptanceSerializer):
    course_ids = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False
    )

    def validate_course_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Curso repetido.")
        return value


class ExternalReviewSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    # Opcional e anulável no contrato; o model guarda vazio.
    institution = serializers.CharField(
        max_length=150, required=False, allow_blank=True, allow_null=True
    )

    def validate_email(self, value):
        return value.strip().lower()

    def validate_institution(self, value):
        return value or ""


class EmailDomainFilterSerializer(serializers.Serializer):
    active = serializers.BooleanField(required=False, allow_null=True, default=None)
    role = serializers.ChoiceField(
        choices=INSTITUTIONAL_ROLE_CHOICES, required=False, allow_blank=True
    )


class EmailDomainCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    role = serializers.ChoiceField(choices=INSTITUTIONAL_ROLE_CHOICES)
    active = serializers.BooleanField(default=True)


class AtLeastOneFieldSerializer(serializers.Serializer):
    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Informe ao menos um campo para atualizar."
            )
        return attrs


class StrictAtLeastOneFieldSerializer(AtLeastOneFieldSerializer):
    """Corpo estrito do contrato: campo desconhecido dá 400, não é ignorado."""

    def validate(self, attrs):
        extra = set(self.initial_data) - set(self.fields)
        if extra:
            raise serializers.ValidationError(
                {field: "Campo não permitido." for field in sorted(extra)}
            )
        return super().validate(attrs)


class AdminUserFilterSerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True)
    active = serializers.BooleanField(required=False, allow_null=True, default=None)
    course_id = serializers.IntegerField(required=False)


class StudentAdminUpdateSerializer(StrictAtLeastOneFieldSerializer):
    name = serializers.CharField(max_length=150, required=False)
    registration_number = serializers.CharField(max_length=30, required=False)
    course_id = serializers.IntegerField(required=False)
    term = serializers.IntegerField(min_value=1, required=False)


class TeacherCourseLinkWriteSerializer(serializers.Serializer):
    course_id = serializers.IntegerField()
    active = serializers.BooleanField()
    # Omitido mantém a marca atual.
    is_coordinator = serializers.BooleanField(required=False)


class TeacherAdminUpdateSerializer(StrictAtLeastOneFieldSerializer):
    name = serializers.CharField(max_length=150, required=False)
    courses = TeacherCourseLinkWriteSerializer(many=True, required=False)

    def validate_courses(self, value):
        ids = [link["course_id"] for link in value]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Curso repetido.")
        if any(link.get("is_coordinator") and not link["active"] for link in value):
            raise serializers.ValidationError("Coordenador só em vínculo ativo.")
        return value


class ExternalEvaluatorAdminUpdateSerializer(StrictAtLeastOneFieldSerializer):
    name = serializers.CharField(max_length=150, required=False)
    # Anulável no contrato; o model guarda vazio.
    institution = serializers.CharField(
        max_length=150, required=False, allow_blank=True, allow_null=True
    )

    def validate_institution(self, value):
        return value or ""


class EmailDomainUpdateSerializer(AtLeastOneFieldSerializer):
    name = serializers.CharField(max_length=100, required=False)
    role = serializers.ChoiceField(choices=INSTITUTIONAL_ROLE_CHOICES, required=False)
    active = serializers.BooleanField(required=False)


class UserStatusUpdateSerializer(serializers.Serializer):
    active = serializers.BooleanField()


class StrictTextField(serializers.CharField):
    """Texto de verdade: número, lista e nulo dão 400 em vez de virar texto."""

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class MyProfileUpdateSerializer(StrictAtLeastOneFieldSerializer):
    about = StrictTextField(max_length=500, allow_blank=True)


class MyProfileSerializer(serializers.Serializer):
    name = serializers.CharField(source="user.name")
    email = serializers.EmailField(source="user.email")
    registration_number = serializers.CharField()
    course = serializers.SerializerMethodField()
    term = serializers.IntegerField()
    about = serializers.CharField()

    def get_course(self, student):
        return {"id": student.course_id, "name": student.course.name}
