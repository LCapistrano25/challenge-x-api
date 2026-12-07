from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.accounts.enums import UserRole
from apps.accounts.rules import (
    ensure_email_domain_role_allowed,
    ensure_role_change_allowed,
    ensure_term_within_course,
    ensure_valid_email_domain_name,
    normalize_email_domain,
)
from apps.core.models import TimeStampedModel


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("O e-mail é obrigatório.")

        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        # is_staff e is_superuser vêm do papel ADMIN (ver User.save).
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", UserRole.ADMIN)

        if extra_fields["role"] != UserRole.ADMIN:
            raise ValueError("Superusuário precisa ter o papel ADMIN.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Usuário do sistema, autenticado por e-mail (RF01, RF18, RF19, RF36, RF41)."""

    # O DBML tem um único "nome", no lugar de first_name/last_name do Django.
    username = None
    first_name = None
    last_name = None

    name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=UserRole)
    email_confirmed = models.BooleanField(default=False)
    # oid da conta Microsoft de aluno e professor (RF18, RF36); nulo para quem
    # entra com senha. O tenant é um só (MICROSOFT_TENANT_ID), então o oid basta.
    microsoft_id = models.CharField(max_length=36, unique=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"

    def save(self, *args, **kwargs):
        # O login compara o e-mail em minúsculas; o admin grava como foi digitado.
        self.email = self.email.lower()
        # Uma fonte só: o papel ADMIN é o que dá acesso ao painel /django-admin.
        self.is_staff = self.is_superuser = self.role == UserRole.ADMIN
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = {
                *kwargs["update_fields"],
                "is_staff",
                "is_superuser",
            }
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.pk:
            ensure_role_change_allowed(self)

    def get_full_name(self):
        return self.name

    def get_short_name(self):
        return self.name


class EmailDomain(TimeStampedModel):
    """Domínio institucional de e-mail que define o perfil no cadastro (RF02)."""

    name = models.CharField(max_length=100, unique=True)
    active = models.BooleanField(default=True)
    role = models.CharField(max_length=20, choices=UserRole)

    class Meta:
        verbose_name = "domínio de e-mail"
        verbose_name_plural = "domínios de e-mail"
        constraints = [
            models.UniqueConstraint(Lower("name"), name="unique_email_domain_name_ci"),
        ]

    def save(self, *args, **kwargs):
        self.name = normalize_email_domain(self.name)
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.name is not None:
            self.name = ensure_valid_email_domain_name(self.name)
        if self.role:
            ensure_email_domain_role_allowed(self.role)

    def __str__(self):
        return f"{self.name} - {self.role}"


# Os perfis estendem o User um para um; sem o usuário não fazem sentido (CASCADE).


class Student(TimeStampedModel):
    """Acadêmico: dados informados no autocadastro (RF19)."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="student",
        limit_choices_to={"role": UserRole.STUDENT},
    )
    registration_number = models.CharField(max_length=30, unique=True)
    course = models.ForeignKey(
        "core.Course", on_delete=models.PROTECT, related_name="students"
    )
    term = models.PositiveSmallIntegerField()
    # Apresentação do aluno; nunca sai em rota pública (item 8, perfil e equipes).
    about = models.TextField("sobre mim", blank=True, max_length=500)

    class Meta:
        verbose_name = "acadêmico"
        verbose_name_plural = "acadêmicos"
        constraints = [
            models.CheckConstraint(condition=Q(term__gte=1), name="student_term_gte_1"),
        ]

    def clean(self):
        # O limite depende de outra tabela, então não cabe numa constraint (RN10).
        if self.course_id and self.term:
            ensure_term_within_course(self.course, self.term)

    def __str__(self):
        return f"{self.user.email} ({self.registration_number})"


class TermsAcceptance(models.Model):
    """Aceite dos Termos de uso e da Política de privacidade (RF19, RF36.1, #418).

    Histórico: ninguém edita nem apaga; versão nova gera registro novo.
    """

    user = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="terms_acceptances"
    )
    version = models.CharField("versão", max_length=20)
    accepted_at = models.DateTimeField("aceito em", auto_now_add=True)

    class Meta:
        verbose_name = "aceite dos termos"
        verbose_name_plural = "aceites dos termos"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "version"],
                name="unique_terms_acceptance_per_user_version",
            ),
        ]

    def __str__(self):
        return f"{self.user.email} - versão {self.version}"


class Teacher(TimeStampedModel):
    """Professor, vinculado a um ou mais cursos (RF10, RF36)."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="teacher",
        limit_choices_to={"role": UserRole.TEACHER},
    )
    courses = models.ManyToManyField(
        "core.Course", through="TeacherCourse", related_name="teachers"
    )

    class Meta:
        verbose_name = "professor"
        verbose_name_plural = "professores"

    def __str__(self):
        return self.user.email


class TeacherCourse(TimeStampedModel):
    """Vínculo professor–curso; define o escopo de avaliação (RF10, RN04)."""

    # O vínculo não existe sem o professor (CASCADE); o curso é protegido.
    teacher = models.ForeignKey(
        Teacher, on_delete=models.CASCADE, related_name="course_links"
    )
    course = models.ForeignKey(
        "core.Course", on_delete=models.PROTECT, related_name="teacher_links"
    )
    active = models.BooleanField(default=True)
    # Com coordenador ativo no curso, só ele decide os pedidos de liderança (RF40).
    is_coordinator = models.BooleanField("coordenador", default=False)

    class Meta:
        verbose_name = "vínculo professor–curso"
        verbose_name_plural = "vínculos professor–curso"
        constraints = [
            models.UniqueConstraint(
                fields=["teacher", "course"], name="unique_course_per_teacher"
            ),
            models.UniqueConstraint(
                fields=["course"],
                condition=models.Q(is_coordinator=True),
                name="unique_coordinator_per_course",
                violation_error_message="O curso já tem coordenador.",
            ),
            models.CheckConstraint(
                condition=models.Q(is_coordinator=False) | models.Q(active=True),
                name="coordinator_link_is_active",
                violation_error_message="Coordenador só em vínculo ativo.",
            ),
        ]

    def __str__(self):
        return f"{self.teacher} - {self.course}"


class ExternalReviewer(TimeStampedModel):
    """Avaliador externo; o vínculo com a edição fica em editions (RF11)."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="external_reviewer",
        limit_choices_to={"role": UserRole.EXTERNAL_REVIEWER},
    )
    institution = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name = "avaliador externo"
        verbose_name_plural = "avaliadores externos"

    def __str__(self):
        return self.user.email
