from rest_framework import serializers

from apps.accounts.enums import UserRole
from apps.accounts.models import TeacherCourse
from apps.accounts.selectors import get_course_coordinator
from apps.core.models import Course
from apps.projects.serializers import CategoryRefSerializer, ChallengeSerializer
from apps.teams.enums import InvitationStatus, MemberRole, RequestStatus, TeamStatus
from apps.teams.models import (
    Invitation,
    JoinRequest,
    LeadershipRequest,
    MemberNote,
    Team,
    TeamMember,
)
from apps.teams.rules import get_formation_deadline


def _leader(team):
    """Schema TeamLeader do contrato: líder ativo da equipe, ou None."""
    member = (
        team.members.filter(active=True, role=MemberRole.LEADER)
        .select_related("student__user", "student__course")
        .first()
    )
    if member is None:
        return None
    student = member.student
    return {
        "name": student.user.name,
        "course": {"id": student.course_id, "name": student.course.name},
    }


def _wanted_courses(team):
    """Cursos procurados, por nome; usa o prefetch quando a listagem o fez."""
    courses = sorted(team.wanted_courses.all(), key=lambda c: (c.name, c.pk))
    return [{"id": course.pk, "name": course.name} for course in courses]


def project_summary(team):
    """Resumo do projeto para quem procura equipe; nulo antes de escolher o desafio.

    Sem e-mails, entregas, notas nem integrantes (item 4 de perfil e equipes).
    """
    project = getattr(team, "project", None)
    if project is None or project.challenge_id is None:
        return None
    return {
        "title": project.title,
        "summary": project.summary,
        "objective": project.objective,
        "problem": project.problem,
        "methodology": project.methodology,
        "target_audience": project.target_audience,
        "location": project.location,
        "advisor_name": project.advisor_name,
        "reference_url": project.reference_url,
        "challenge": ChallengeSerializer(project.challenge).data,
        "category": (
            CategoryRefSerializer(project.category).data
            if project.category_id
            else None
        ),
    }


class TeamLeaveSerializer(serializers.Serializer):
    # Confirma a saída que deixa a equipe abaixo do mínimo de integrantes.
    confirm = serializers.BooleanField(default=False)


class TeamMemberSerializer(serializers.ModelSerializer):
    student = serializers.SerializerMethodField()

    class Meta:
        model = TeamMember
        fields = ["id", "student", "role", "joined_at"]

    def get_student(self, obj):
        return {
            "user_id": obj.student.user_id,
            "name": obj.student.user.name,
            "course": {
                "id": obj.student.course_id,
                "name": obj.student.course.name,
            },
            "about": obj.student.about,
        }


class MemberNoteCreateSerializer(serializers.Serializer):
    member_id = serializers.IntegerField(min_value=1)
    text = serializers.CharField(
        min_length=1,
        allow_blank=False,
        trim_whitespace=True,
    )


class MemberNoteSerializer(serializers.ModelSerializer):
    member = serializers.SerializerMethodField()
    author = serializers.SerializerMethodField()

    class Meta:
        model = MemberNote
        fields = ["id", "member", "author", "text", "created_at"]

    def get_member(self, obj):
        return {
            "user_id": obj.member.student.user_id,
            "name": obj.member.student.user.name,
        }

    def get_author(self, obj):
        return {
            "user_id": obj.author.user_id,
            "name": obj.author.user.name,
        }


class TeamSerializer(serializers.ModelSerializer):
    """Schema Team do contrato: GET, criação, edição, desclassificação e painel."""

    edition_id = serializers.IntegerField(read_only=True)
    disqualified_by = serializers.IntegerField(
        source="disqualified_by_id",
        read_only=True,
        allow_null=True,
    )
    disqualified_by_name = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()
    wanted_courses = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "edition_id",
            "name",
            "code",
            "status",
            "situation",
            "disqualification_reason",
            "disqualified_at",
            "disqualified_by",
            "disqualified_by_name",
            "formation_extended_until",
            "wanted_courses",
            "members",
            "created_at",
            "updated_at",
        ]

    def get_disqualified_by_name(self, obj):
        """Nome só para o admin; sem `request` no contexto, fica nulo."""
        request = self.context.get("request")
        if request is None or request.user.role != UserRole.ADMIN:
            return None
        return obj.disqualified_by.name if obj.disqualified_by_id else None

    def get_wanted_courses(self, obj):
        return _wanted_courses(obj)

    def get_members(self, obj):
        members = obj.members.filter(active=True).select_related(
            "student__user",
            "student__course",
        )
        return TeamMemberSerializer(members, many=True).data


class MessageField(serializers.CharField):
    """Recado opcional de até 300 caracteres; recusa número e booleano (#399)."""

    def __init__(self, **kwargs):
        super().__init__(required=False, allow_blank=True, max_length=300, **kwargs)

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class InvitationCreateSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1, required=False)
    email = serializers.EmailField(required=False)
    message = MessageField()

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown_fields = set(data) - set(self.fields)

            if unknown_fields:
                raise serializers.ValidationError(
                    {field: "Campo não permitido." for field in unknown_fields}
                )

        return super().to_internal_value(data)

    def validate(self, attrs):
        has_student_id = "student_id" in attrs
        has_email = "email" in attrs

        if has_student_id == has_email:
            raise serializers.ValidationError(
                "Informe student_id ou email, nunca os dois."
            )

        return attrs


class TeamCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    invitations = InvitationCreateSerializer(many=True, min_length=1)

    def validate(self, attrs):
        unknown_fields = set(self.initial_data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError(
                {field: "Campo não permitido." for field in unknown_fields}
            )

        return attrs


class InvitationSerializer(serializers.ModelSerializer):
    team = serializers.SerializerMethodField()
    student = serializers.SerializerMethodField()
    leader = serializers.SerializerMethodField()
    expires_at = serializers.SerializerMethodField()

    class Meta:
        model = Invitation
        fields = [
            "id",
            "team",
            "student",
            "status",
            "message",
            "created_at",
            "responded_at",
            "leader",
            "expires_at",
        ]

    def get_leader(self, obj):
        return _leader(obj.team)

    def get_expires_at(self, obj):
        if obj.status != InvitationStatus.PENDING:
            return None
        deadline = get_formation_deadline(obj.team)
        if deadline is None:
            return None
        return serializers.DateTimeField().to_representation(deadline)

    def get_team(self, obj):
        return {
            "id": obj.team.id,
            "name": obj.team.name,
            "code": obj.team.code,
        }

    def get_student(self, obj):
        return {
            "user_id": obj.student.user_id,
            "name": obj.student.user.name,
        }


class InvitationStatusFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=InvitationStatus.choices,
        required=False,
    )


class InvitationResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            InvitationStatus.ACCEPTED,
            InvitationStatus.DECLINED,
        ],
    )


class JoinRequestSerializer(serializers.ModelSerializer):
    team = serializers.SerializerMethodField()
    student = serializers.SerializerMethodField()

    class Meta:
        model = JoinRequest
        fields = [
            "id",
            "team",
            "student",
            "status",
            "message",
            "created_at",
            "responded_at",
        ]

    def get_team(self, obj):
        return {
            "id": obj.team.id,
            "name": obj.team.name,
            "code": obj.team.code,
            "project": project_summary(obj.team),
        }

    def get_student(self, obj):
        return {
            "user_id": obj.student.user_id,
            "name": obj.student.user.name,
            "course": {
                "id": obj.student.course_id,
                "name": obj.student.course.name,
            },
            "about": obj.student.about,
        }


class JoinRequestStatusFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=RequestStatus.choices,
        required=False,
    )


class JoinRequestCreateSerializer(serializers.Serializer):
    message = MessageField()

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown_fields = set(data) - set(self.fields)
            if unknown_fields:
                raise serializers.ValidationError(
                    {field: "Campo não permitido." for field in unknown_fields}
                )
        return super().to_internal_value(data)


class JoinRequestResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            RequestStatus.APPROVED,
            RequestStatus.REJECTED,
        ],
    )


class TeamAvailabilitySerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(
        source="active_members_count",
        read_only=True,
    )
    available_slots = serializers.SerializerMethodField()
    courses = serializers.SerializerMethodField()
    wanted_courses = serializers.SerializerMethodField()
    project = serializers.SerializerMethodField()
    leader = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "code",
            "member_count",
            "available_slots",
            "courses",
            "wanted_courses",
            "project",
            "leader",
        ]

    def get_wanted_courses(self, obj):
        return _wanted_courses(obj)

    def get_project(self, obj):
        return project_summary(obj)

    def get_leader(self, obj):
        return _leader(obj)

    def get_available_slots(self, obj):
        return obj.edition.max_members - obj.active_members_count

    def get_courses(self, obj):
        courses = (
            obj.members.filter(active=True)
            .values_list("student__course_id", "student__course__name")
            .distinct()
            .order_by("student__course__name")
        )

        return [
            {"id": course_id, "name": course_name} for course_id, course_name in courses
        ]


class LeadershipTransferSerializer(serializers.Serializer):
    member_id = serializers.IntegerField()


class LeadershipRequestCreateSerializer(serializers.Serializer):
    justification = serializers.CharField()


class LeadershipRequestDecisionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=("APPROVED", "REJECTED"))
    decision_justification = serializers.CharField()


class LeadershipRequestSerializer(serializers.ModelSerializer):
    """Precisa de `context={"request": request}`: can_decide é de quem consulta."""

    can_decide = serializers.SerializerMethodField()
    coordinator_name = serializers.SerializerMethodField()
    team = serializers.SerializerMethodField()
    requester = serializers.SerializerMethodField()
    teacher = serializers.SerializerMethodField()

    class Meta:
        model = LeadershipRequest
        fields = [
            "id",
            "team",
            "requester",
            "justification",
            "status",
            "teacher",
            "decision_justification",
            "created_at",
            "decided_at",
            "can_decide",
            "coordinator_name",
        ]

    def _course_id(self, obj):
        project = getattr(obj.team, "project", None)
        if project is None or project.challenge_id is None:
            return None
        return project.challenge.course_id

    def _coordinator(self, course_id):
        # Uma consulta por curso, não por pedido: o contexto vale para a lista toda.
        cache = self.context.setdefault("coordinators", {})
        if course_id not in cache:
            cache[course_id] = get_course_coordinator(course_id)
        return cache[course_id]

    def _viewer_courses(self):
        if "viewer_courses" not in self.context:
            self.context["viewer_courses"] = set(
                TeacherCourse.objects.filter(
                    teacher_id=self.context["request"].user.pk, active=True
                ).values_list("course_id", flat=True)
            )
        return self.context["viewer_courses"]

    def get_can_decide(self, obj):
        """Quem consulta pode decidir pedidos desta equipe; não olha a situação."""
        course_id = self._course_id(obj)
        if course_id not in self._viewer_courses():
            return False
        coordinator = self._coordinator(course_id)
        return coordinator is None or coordinator.pk == self.context["request"].user.pk

    def get_coordinator_name(self, obj):
        course_id = self._course_id(obj)
        coordinator = course_id and self._coordinator(course_id)
        return coordinator.user.name if coordinator else None

    def get_team(self, obj):
        return {
            "id": obj.team.id,
            "name": obj.team.name,
            "code": obj.team.code,
        }

    def get_requester(self, obj):
        return {
            "user_id": obj.requester.user_id,
            "name": obj.requester.user.name,
        }

    def get_teacher(self, obj):
        if obj.teacher is None:
            return None

        return {
            "user_id": obj.teacher.user_id,
            "name": obj.teacher.user.name,
        }


class DisqualifyTeamSerializer(serializers.Serializer):
    reason = serializers.CharField(
        min_length=1,
        allow_blank=False,
        trim_whitespace=True,
    )


class AdminTeamListQuerySerializer(serializers.Serializer):
    edition_id = serializers.IntegerField(required=False, min_value=1)
    status = serializers.ChoiceField(
        choices=TeamStatus.choices,
        required=False,
    )
    search = serializers.CharField(required=False, allow_blank=True)


class ProjectRefSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)


class AdminTeamListItemSerializer(serializers.ModelSerializer):
    edition_id = serializers.IntegerField(read_only=True)
    member_count = serializers.IntegerField(read_only=True)
    project = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "edition_id",
            "name",
            "code",
            "status",
            "situation",
            "member_count",
            "project",
        ]

    def get_project(self, obj):
        project = getattr(obj, "project", None)

        if project is None:
            return None

        return ProjectRefSerializer(project).data


class InvitableStudentQuerySerializer(serializers.Serializer):
    search = serializers.CharField(min_length=3, trim_whitespace=True)


class InvitableStudentSerializer(serializers.Serializer):
    """Aluno para o popup de convite: sem e-mail, matrícula ou período (LGPD)."""

    id = serializers.IntegerField(source="pk")
    name = serializers.CharField(source="user.name")
    course = serializers.SerializerMethodField()

    def get_course(self, obj):
        return {"id": obj.course_id, "name": obj.course.name}


class StrictPrimaryKeyField(serializers.PrimaryKeyRelatedField):
    """Só inteiro de verdade: 16.5, 16.0 e "16" dão 400 em vez de virar 16."""

    def to_internal_value(self, data):
        if not isinstance(data, int) or isinstance(data, bool):
            self.fail("incorrect_type", data_type=type(data).__name__)
        return super().to_internal_value(data)


class TeamUpdateSerializer(serializers.Serializer):
    """Nome e cursos procurados são editáveis; outros campos são recusados."""

    name = serializers.CharField(max_length=150, trim_whitespace=True)
    wanted_course_ids = StrictPrimaryKeyField(
        many=True,
        required=False,
        source="wanted_courses",
        queryset=Course.objects.all(),
    )

    def to_internal_value(self, data):
        # Antes de resolver os ids: o campo faz uma consulta por item.
        ids = data.get("wanted_course_ids") if hasattr(data, "get") else None
        if isinstance(ids, list) and len(ids) > 50:
            raise serializers.ValidationError(
                {"wanted_course_ids": "Informe no máximo 50 cursos."}
            )
        return super().to_internal_value(data)

    def validate(self, attrs):
        extra = set(self.initial_data) - set(self.fields)
        if extra:
            raise serializers.ValidationError(
                {field: "Campo não permitido." for field in sorted(extra)}
            )
        return attrs
