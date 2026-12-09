#!/usr/bin/env python3
"""Gera docs/api/openapi.yaml do Projeto X. Edite este script, nunca o YAML."""
from pathlib import Path

import yaml

SC = {}
PATHS = {}
OPIDS = set()

# ---------------------------------------------------------------- helpers
def ref(n): return {"$ref": "#/components/schemas/" + n}
def arr(items, **kw):
    d = {"type": "array", "items": items}; d.update(kw); return d
def nul(s):
    if "$ref" in s or "oneOf" in s:
        return {"oneOf": [s, {"type": "null"}]}
    s = dict(s); s["type"] = [s["type"], "null"]
    if "examples" not in s: s["examples"] = [None]
    return s
def P(t, desc=None, ex=None, **kw):
    d = {"type": t}
    if desc: d["description"] = desc
    d.update(kw)
    if ex is not None: d["examples"] = [ex]
    return d
def INT(desc=None, ex=None, **kw): return P("integer", desc, ex, **kw)
def STR(desc=None, ex=None, **kw): return P("string", desc, ex, **kw)
def TXT(desc=None, ex=None, **kw): return P("string", desc, ex, **kw)
def BOOL(desc=None, ex=None, **kw): return P("boolean", desc, ex, **kw)
def UUID(desc=None, ex="3f6c2a9e-8b1d-4c5e-9a7f-2d1e0b4c6a8f", **kw): return P("string", desc, ex, format="uuid", **kw)
# Id de usuário: inteiro, como User.id no código e usuario.id no DBML.
def USER_ID(desc=None, ex=42, **kw): return INT(desc, ex, minimum=1, **kw)
def DT(desc=None, ex="2026-10-22T16:00:00Z", **kw): return P("string", desc, ex, format="date-time", **kw)
def DEC(desc=None, ex="2.50", **kw): return P("string", desc, ex, format="decimal", pattern=r"^\d{1,3}(\.\d{1,2})?$", **kw)
def EMAIL(desc=None, ex="maria.souza@a.catolica-to.edu.br", **kw): return P("string", desc, ex, format="email", maxLength=254, **kw)
def URL(desc=None, ex="https://storage.projetox.edu.br/arquivos/exemplo.pdf", **kw): return P("string", desc, ex, format="uri", **kw)
def obj(props, required=(), desc=None, strict=False, **kw):
    d = {"type": "object"}
    if desc: d["description"] = desc
    d["properties"] = props
    if required: d["required"] = list(required)
    if strict: d["additionalProperties"] = False
    d.update(kw)
    return d
def enum(name, values, desc):
    SC[name] = {"type": "string", "enum": values, "description": desc}
def paginated(name):
    pn = "Paginated" + name
    SC[pn] = obj({
        "count": INT("Total de registros.", 1),
        "next": nul(URL("URL da próxima página.", None)),
        "previous": nul(URL("URL da página anterior.", None)),
        "results": arr(ref(name)),
    }, ["count", "next", "previous", "results"], f"Página de resultados de {name}.")
    return ref(pn)

def resolve(s):
    while "$ref" in s:
        s = SC[s["$ref"].split("/")[-1]]
    return s
def example(s):
    s = resolve(s)
    if "examples" in s: return s["examples"][0]
    if "const" in s: return s["const"]
    if "allOf" in s:
        out = {}
        for part in s["allOf"]: out.update(example(part))
        return out
    if "oneOf" in s:
        for o in s["oneOf"]:
            if resolve(o).get("type") != "null":
                return example(o)
        return None
    if "enum" in s: return s["enum"][0]
    t = s.get("type")
    if isinstance(t, list): t = [x for x in t if x != "null"][0]
    if t == "object": return {k: example(v) for k, v in s.get("properties", {}).items()}
    if t == "array": return [example(s["items"])]
    if t == "integer": return 1
    if t == "boolean": return True
    if t == "number": return 1
    fmt = s.get("format")
    return {"uuid": "3f6c2a9e-8b1d-4c5e-9a7f-2d1e0b4c6a8f", "date-time": "2026-10-22T16:00:00Z",
            "email": "usuario@a.catolica-to.edu.br", "uri": "https://storage.projetox.edu.br/arquivo.pdf",
            "decimal": "2.50", "binary": None}.get(fmt, "texto")

STD = {"400": "BadRequest", "401": "Unauthorized", "403": "Forbidden", "404": "NotFound", "429": "TooManyRequests"}
ALL = ["STUDENT", "TEACHER", "EXTERNAL_REVIEWER", "ADMIN"]

def op(method, path, opid, tag, summary, rf, roles, desc, *, authz=None, rules=(), params=(),
       body=None, ct="application/json", req_ex=None, ok=None, ok_code="200",
       ok_desc="Operação concluída.", errs=(), conflicts=(), pend=(), public=False, more=None,
       body_alt=None, body_required=True):
    assert opid not in OPIDS, opid
    OPIDS.add(opid)
    lines = [desc, "", "**Requisitos:** " + ", ".join(rf), ""]
    lines.append("**Autenticação:** " + ("pública (não exige sessão)." if public else "obrigatória (sessão por cookie; POST, PUT, PATCH e DELETE exigem o cabeçalho X-CSRFToken)."))
    lines += ["", "**Perfis permitidos:** " + (", ".join(roles) if roles else "qualquer visitante")]
    if authz: lines += ["", "**Autorização adicional:** " + authz]
    if rules: lines += ["", "**Regras de negócio:**"] + ["- " + r for r in rules]
    if pend: lines += ["", "**Pendências relacionadas (api-pendencias.md):** " + ", ".join(pend)]
    HIGH = set()  # pendências de prioridade alta abertas (P-19 e P-21 resolvidas)
    blocking = sorted(set(pend) & HIGH)
    status = "proposed" if blocking else "confirmed"
    if blocking:
        lines = ["**Status: PROPOSTO** — o contrato depende da decisão de " + ", ".join(blocking) + " e pode mudar.", ""] + lines
    o = {"tags": [tag], "operationId": opid, "summary": summary, "description": "\n".join(lines),
         "x-status": status, "x-requirements": list(rf), "x-roles": list(roles)}
    if pend: o["x-pendencias"] = list(pend)
    if public: o["security"] = []
    if params: o["parameters"] = [{"$ref": "#/components/parameters/" + p} for p in params]
    if body is not None:
        media = {"schema": body}
        if ct == "application/json":
            media["example"] = req_ex if req_ex is not None else example(body)
        content = {ct: media}
        # body_alt: outros content-types da mesma operação ({content-type: schema}).
        for alt_ct, alt_schema in (body_alt or {}).items():
            content[alt_ct] = {"schema": alt_schema}
        o["requestBody"] = {"required": body_required, "content": content}
    resp = {}
    if ok is None:
        resp[ok_code] = {"description": ok_desc}
    else:
        resp[ok_code] = {"description": ok_desc, "content": {"application/json": {"schema": ok, "example": example(ok)}}}
    if more: resp.update(more)
    codes = set(errs)
    if body is not None: codes.add("400")
    # Decisão de 26/11/2026: filtro inválido em query = 400; página inexistente = 404.
    query = {p for p in params if PARAMS[p]["in"] == "query"}
    if query - set(PAGE): codes.add("400")
    if "Page" in params: codes.add("404")
    if not public:
        codes.add("401")
        if set(roles) != set(ALL): codes.add("403")
    for c in codes:
        if c in STD: resp[c] = {"$ref": "#/components/responses/" + STD[c]}
    if conflicts:
        # conflicts: (code, message) ou (code, message, details) quando o 409 traz detalhes.
        exs = {code: {"summary": msg, "value": {"error": {"code": code, "message": msg, "details": (det[0] if det else None)}}}
               for code, msg, *det in conflicts}
        resp["409"] = {"description": "Conflito com uma regra de negócio.",
                       "content": {"application/json": {"schema": ref("Error"), "examples": exs}}}
    o["responses"] = dict(sorted(resp.items()))
    PATHS.setdefault(path, {})[method] = o

# ---------------------------------------------------------------- enums (models)
enum("UserRole", ["STUDENT", "TEACHER", "EXTERNAL_REVIEWER", "ADMIN"], "Perfil do usuário (enum UserRole).")
enum("EditionStatus", ["SETUP", "PUBLISHED", "CLOSED"], "Situação da edição (enum EditionStatus).")
enum("TeamStatus", ["ACTIVE", "DISQUALIFIED", "DISBANDED"], "Situação disciplinar da equipe (enum TeamStatus). DISBANDED: o líder saiu sozinho e a equipe foi desfeita.")
enum("TeamSituation", ["COMPLETE", "INCOMPLETE", "REQUIREMENTS_NOT_MET"], "Situação da equipe apurada no encerramento da formação (enum TeamSituation, RF51, P-23).")
enum("MemberRole", ["LEADER", "MEMBER"], "Papel do integrante na equipe (enum MemberRole).")
enum("ProjectTextField", ["title", "summary", "objective", "problem", "methodology", "target_audience", "location", "advisor_name", "advisor_email", "reference_url"], "Texto do projeto que entra no histórico de alterações.")
enum("ProjectStatus", ["IN_PROGRESS", "COMPLETED", "DISQUALIFIED"], "Situação do projeto (enum ProjectStatus).")
enum("StageType", ["FORMATION", "SUBMISSION", "FINAL"], "Tipo da etapa (enum StageKind).")
enum("FieldType", ["LINK", "FILE", "CANVAS", "SWOT", "TEXT"], "Tipo do campo de entrega (enum FieldKind). CANVAS (Business Model Canvas) e SWOT (matriz SWOT) são preenchidos no sistema, com modelo fixo (P-47). TEXT é texto livre digitado no sistema, até 5000 caracteres (#399); formats e max_size_mb não se aplicam.")
enum("InvitationStatus", ["PENDING", "ACCEPTED", "DECLINED", "CANCELLED"], "Situação do convite (enum InvitationStatus).")
enum("RequestStatus", ["PENDING", "APPROVED", "REJECTED", "CANCELLED"], "Situação de solicitação (enum RequestStatus).")
enum("EvaluationStatus", ["DRAFT", "FINALIZED"], "Situação da avaliação do professor (enum EvaluationStatus).")
enum("ResultExclusionReason", ["DISQUALIFIED", "NO_CHALLENGE", "PENDING_SCORE"], "Por que o projeto ficou fora do ranking da edição (calculado, não gravado).")
enum("ScoreStatus", ["PENDING", "DEFINITIVE", "ZERO_NO_SUBMISSION"], "Situação da nota consolidada da etapa (enum ScoreStatus).")
enum("QuestionType", ["SCORE", "CONCEPT", "TEXT"], "Tipo de pergunta do formulário final (enum QuestionKind).")
enum("FinalEvaluationStatus", ["PENDING", "EVALUATED"], "Situação da avaliação final (enum FinalEvaluationStatus).")
enum("SupportTicketStatus", ["OPEN", "IN_PROGRESS", "WAITING_USER", "RESOLVED", "CLOSED"], "Situação do chamado (enum support_ticket_status). WAITING_USER existe, mas os admins não usam: o usuário não tem como responder (P-06, P-08).")
enum("SupportTicketPriority", ["LOW", "MEDIUM", "HIGH", "URGENT"], "Prioridade do chamado (enum support_ticket_priority).")
enum("NotificationType", ["SYSTEM", "TEAM", "PROJECT", "DELIVERABLE", "EVALUATION", "RESULT", "CERTIFICATE"], "Tipo da notificação (enum notification_type).")
# derivados (não persistidos)
enum("DeliverableStatus", ["NOT_SUBMITTED", "SUBMITTED", "NOT_DELIVERED"], "Status derivado da entrega (RF31): Não enviada, Enviada, Não entregue. Não persistido (P-27).")
enum("PhaseStatus", ["UPCOMING", "OPEN", "FINISHED"], "Status derivado da etapa a partir das datas (RF44).")
enum("MyEvaluationStatus", ["NOT_STARTED", "DRAFT", "FINALIZED"], "Situação derivada da avaliação do professor autenticado para o projeto na etapa (RF37).")
enum("PendingActionKind", ["INVITATION_RECEIVED", "JOIN_REQUEST_TO_REVIEW", "PROJECT_DATA_PENDING", "CHALLENGE_RESELECTION_REQUIRED", "DELIVERABLE_PENDING"], "Tipo de pendência que depende de ação do acadêmico (RF20).")
enum("IncompleteRequirement", ["MIN_MEMBERS", "CHALLENGE_NOT_SELECTED", "PROJECT_DATA_MISSING"], "Requisito não atendido na verificação de fim de formação (RF51). Persistência pendente (P-23).")

# ---------------------------------------------------------------- erros
SC["Error"] = obj({
    "error": obj({
        "code": STR("Código estável do erro, em snake_case.", "validation_error"),
        "message": STR("Mensagem legível para o usuário.", "Dados inválidos."),
        "details": nul(obj({}, desc="Detalhes adicionais. Em erros de validação: campo -> lista de mensagens; erro sem campo vai em non_field_errors.", additionalProperties=True)),
    }, ["code", "message", "details"]),
}, ["error"], "Formato padrão de erro (P-37).")

# ---------------------------------------------------------------- refs compactas
SC["CourseSummary"] = obj({"id": INT(ex=1), "name": STR(ex="Engenharia de Software")}, ["id", "name"])
SC["PublicCourse"] = obj({"id": INT(ex=1), "name": STR(ex="Engenharia de Software"),
                          "term_count": INT("Quantidade de períodos do curso: o autocadastro oferece de 1 até este número (RN10, #368).", 8, enum=[8, 10])},
                         ["id", "name", "term_count"])
SC["SdgSummary"] = obj({"id": INT(ex=9), "number": INT(ex=9, minimum=1, maximum=17), "title": STR(ex="Indústria, Inovação e Infraestrutura")}, ["id", "number", "title"])
SC["EditionSummary"] = obj({"id": INT(ex=3), "year": INT(ex=2026), "semester": INT(ex=1, enum=[1, 2]),
                            "name": nul(STR(ex="Desafio X 2026/1")), "status": ref("EditionStatus")},
                           ["id", "year", "semester", "name", "status"])
SC["UserSummary"] = obj({"user_id": USER_ID(), "name": STR(ex="Maria Souza")}, ["user_id", "name"])
SC["TeamRef"] = obj({"id": INT(ex=12), "name": STR(ex="Equipe Aurora"), "code": STR(ex="DXA7K2")}, ["id", "name", "code"])
SC["ProjectRef"] = obj({"id": INT(ex=40), "title": STR(ex="Monitoramento inteligente do consumo de água")}, ["id", "title"])
SC["StageRef"] = obj({"id": INT(ex=7), "name": STR(ex="Entrega Preliminar"), "order": INT(ex=3)}, ["id", "name", "order"])
SC["CriterionRef"] = obj({"id": INT(ex=21), "name": STR(ex="Inovação")}, ["id", "name"])
SC["CategoryRef"] = obj({"id": INT(ex=2), "name": STR(ex="Protótipos e Artefatos")}, ["id", "name"])
SC["ChallengeSummary"] = obj({"id": INT(ex=15), "description": TXT(ex="Propor uma solução para reduzir o desperdício de água nas instalações da universidade."),
                              "course": ref("CourseSummary"), "sdg": ref("SdgSummary")},
                             ["id", "description", "course", "sdg"])

# ---------------------------------------------------------------- auth
def TERMS_VERSION(): return STR("Versão atual dos Termos de uso e da Política de privacidade (#418).", "2", maxLength=20)
def TERMS_PENDING(): return BOOL("true só para aluno ou professor com perfil e sem aceite da versão atual: o frontend pede o aceite (#418).", False)
def ACCEPTED_TERMS(): return STR("Versão dos termos aceita; precisa ser a atual, a terms_version da sessão (#418).", "2", minLength=1, maxLength=20)
SC["MicrosoftSessionRequest"] = obj({"code": STR("Authorization code recebido da Microsoft pelo frontend.", "0.AQ8A3x...")}, ["code"], strict=True)
SC["MicrosoftSessionResponse"] = obj({
    "user_id": USER_ID(), "name": STR(ex="Ana Ribeiro"), "email": EMAIL(ex="ana@a.catolica-to.edu.br"),
    "role": ref("UserRole"),
    "profile_completed": BOOL("Indica se o perfil acadêmico (student) ou docente (teacher) já foi configurado. Proposta (P-42).", False),
    "terms_version": TERMS_VERSION(), "terms_pending": TERMS_PENDING(),
}, ["user_id", "name", "email", "role", "profile_completed", "terms_version", "terms_pending"],
    "Usuário da sessão, como em SessionResponse. A credencial vai no cookie de sessão, não no corpo (#70, P-03).")
SC["PasswordSessionRequest"] = obj({"email": EMAIL(ex="avaliador@instituicao.com"), "password": STR(ex="********", format="password")}, ["email", "password"], strict=True)
SC["SessionResponse"] = obj({"user_id": USER_ID(), "name": STR(ex="Ana Ribeiro"), "email": EMAIL(ex="avaliador@instituicao.com"),
                            "role": ref("UserRole"),
                            "profile_completed": BOOL("Indica se o perfil acadêmico (student) ou docente (teacher) já foi configurado. Sempre true para administrador (#368).", True),
                            "terms_version": TERMS_VERSION(), "terms_pending": TERMS_PENDING()},
                           ["user_id", "name", "email", "role", "profile_completed", "terms_version", "terms_pending"],
                           "Usuário da sessão. A credencial vai no cookie de sessão, não no corpo (#70, P-03).")
SC["StudentProfileCreate"] = obj({
    "course_id": INT("Curso ativo do aluno.", 1),
    "registration_number": STR("Matrícula (única).", "202600123", minLength=1, maxLength=30),
    "term": INT("Período do aluno (1..term_count do curso).", 4, minimum=1),
    "accepted_terms_version": ACCEPTED_TERMS(),
}, ["course_id", "registration_number", "term", "accepted_terms_version"], strict=True)
SC["StudentProfileCreated"] = obj({"student": obj({"user_id": USER_ID()}, ["user_id"])}, ["student"])
SC["TeacherProfileCreate"] = obj({"course_ids": arr(INT(ex=1), description="Cursos aos quais o professor declara vínculo.", uniqueItems=True, minItems=1),
                                   "accepted_terms_version": ACCEPTED_TERMS()}, ["course_ids", "accepted_terms_version"], strict=True)
SC["TermsAcceptanceCreate"] = obj({"accepted_terms_version": ACCEPTED_TERMS()}, ["accepted_terms_version"], strict=True)
SC["TeacherProfileCreated"] = obj({"teacher": obj({"user_id": USER_ID()}, ["user_id"])}, ["teacher"])

# ---------------------------------------------------------------- accounts
SC["UserStatusUpdate"] = obj({"active": BOOL("Novo status de acesso (explícito, sem alternância automática).", False)}, ["active"], strict=True)
SC["UserStatus"] = obj({"user_id": USER_ID(), "active": BOOL(ex=False)}, ["user_id", "active"])
SC["StudentAdmin"] = obj({
    "user_id": USER_ID(), "name": STR(ex="Maria Souza"), "email": EMAIL(), "active": BOOL(ex=True),
    "registration_number": STR(ex="202600123"), "course": ref("CourseSummary"), "term": INT(ex=4),
    "created_at": DT(), "updated_at": DT(),
}, ["user_id", "name", "email", "active", "registration_number", "course", "term", "created_at", "updated_at"])
SC["StudentAdminUpdate"] = obj({
    "name": STR(ex="Maria Souza Lima", minLength=1, maxLength=150),
    "registration_number": STR(ex="202600124", minLength=1, maxLength=30),
    "course_id": INT(ex=1), "term": INT(ex=5, minimum=1),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["TeacherCourseLink"] = obj({"course": ref("CourseSummary"), "active": BOOL(ex=True),
                               "is_coordinator": BOOL("Coordenador do curso.", False)}, ["course", "active", "is_coordinator"])
SC["TeacherAdmin"] = obj({
    "user_id": USER_ID(), "name": STR(ex="João Pereira"), "email": EMAIL(ex="joao.pereira@p.catolica-to.edu.br"),
    "active": BOOL(ex=True), "courses": arr(ref("TeacherCourseLink")), "created_at": DT(), "updated_at": DT(),
}, ["user_id", "name", "email", "active", "courses", "created_at", "updated_at"])
SC["TeacherCourseLinkWrite"] = obj({"course_id": INT(ex=1), "active": BOOL(ex=True),
                                    "is_coordinator": BOOL("Coordenador do curso. Omitido mantém a marca atual; true só com active=true.", False)}, ["course_id", "active"], strict=True)
SC["TeacherAdminUpdate"] = obj({
    "name": STR(ex="João Pereira", minLength=1, maxLength=150),
    "courses": arr(ref("TeacherCourseLinkWrite"), description="Vínculos a criar ou atualizar. Vínculos não listados permanecem inalterados (inativação explícita com active=false)."),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["ExternalEvaluatorEditionLink"] = obj({"edition": ref("EditionSummary"), "course": nul(ref("CourseSummary"))}, ["edition", "course"])
SC["ExternalEvaluatorAdmin"] = obj({
    "user_id": USER_ID(), "name": STR(ex="Ana Ribeiro"), "email": EMAIL(ex="avaliador@instituicao.com"),
    "active": BOOL(ex=True), "institution": nul(STR(ex="Instituto Tecnológico do Tocantins")),
    "editions": arr(ref("ExternalEvaluatorEditionLink")), "created_at": DT(), "updated_at": DT(),
}, ["user_id", "name", "email", "active", "institution", "editions", "created_at", "updated_at"])
SC["ExternalEvaluatorAdminUpdate"] = obj({
    "name": STR(ex="Ana Ribeiro", minLength=1, maxLength=150), "institution": nul(STR(ex="Instituto Tecnológico do Tocantins", maxLength=150)),
}, desc="Ao menos um campo deve ser informado. A abrangência por edição é alterada em /api/admin/editions/{edition_id}/evaluators.", strict=True, minProperties=1)
SC["ExternalEvaluatorCreate"] = obj({
    "name": STR(ex="Ana Ribeiro", minLength=1, maxLength=150), "email": EMAIL(ex="avaliador@instituicao.com"),
    "password": STR("Senha inicial; armazenada apenas como hash.", "SenhaInicial#2026", format="password", minLength=1),
    "institution": nul(STR(ex="Instituto Tecnológico do Tocantins", maxLength=150)),
}, ["name", "email", "password"], strict=True)
SC["ExternalEvaluatorCreated"] = obj({"external_evaluator": obj({"user_id": USER_ID(), "email": EMAIL(ex="avaliador@instituicao.com")}, ["user_id", "email"])}, ["external_evaluator"])
SC["EmailDomain"] = obj({
    "id": INT(ex=1), "name": STR(ex="a.catolica-to.edu.br"),
    "role": {"type": "string", "enum": ["STUDENT", "TEACHER"], "example": "STUDENT"},
    "active": BOOL(ex=True),
}, ["id", "name", "role", "active"])
SC["EmailDomainCreate"] = obj({
    "name": STR("Domínio sem @, como em DOMAIN_NAME_PATTERN; gravado em minúsculas.", "a.catolica-to.edu.br", maxLength=100, pattern=r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"),
    "role": {"type": "string", "enum": ["STUDENT", "TEACHER"], "example": "STUDENT"},
    "active": BOOL(ex=True, default=True),
}, ["name", "role"], strict=True)
SC["EmailDomainUpdate"] = obj({
    "name": STR("Domínio sem @, como em DOMAIN_NAME_PATTERN; gravado em minúsculas.", "a.catolica-to.edu.br", maxLength=100, pattern=r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"),
    "role": {"type": "string", "enum": ["STUDENT", "TEACHER"], "example": "TEACHER"},
    "active": BOOL(ex=False),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)

# ---------------------------------------------------------------- core
SC["Course"] = obj({
    "id": INT(ex=1), "name": STR(ex="Engenharia de Software"),
    "term_count": INT(ex=8, enum=[8, 10]), "active": BOOL(ex=True), "created_at": DT(), "updated_at": DT(),
}, ["id", "name", "term_count", "active", "created_at", "updated_at"])
SC["CourseCreate"] = obj({
    "name": STR(ex="Engenharia de Software", minLength=1, maxLength=150),
    "term_count": INT(ex=8, enum=[8, 10]), "active": BOOL(ex=True, default=True),
}, ["name", "term_count"], strict=True)
SC["CourseUpdate"] = obj({
    "name": STR(ex="Engenharia de Software", minLength=1, maxLength=150),
    "term_count": INT(ex=10, enum=[8, 10]), "active": BOOL(ex=False),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["Sdg"] = obj({
    "id": INT(ex=9), "number": INT(ex=9, minimum=1, maximum=17), "title": STR(ex="Indústria, Inovação e Infraestrutura"),
    "description": nul(TXT(ex="Construir infraestruturas resilientes, promover a industrialização inclusiva e sustentável e fomentar a inovação.")),
    "icon": nul(STR(ex="ods-09.svg")), "active": BOOL(ex=True), "created_at": DT(), "updated_at": DT(),
}, ["id", "number", "title", "description", "icon", "active", "created_at", "updated_at"])
SC["SdgCreate"] = obj({
    "number": INT(ex=9, minimum=1, maximum=17), "title": STR(ex="Indústria, Inovação e Infraestrutura", minLength=1, maxLength=200),
    "description": nul(TXT(ex="Construir infraestruturas resilientes, promover a industrialização inclusiva e sustentável e fomentar a inovação.")),
    "icon": nul(STR(ex="ods-09.svg", maxLength=100)), "active": BOOL(ex=True, default=True),
}, ["number", "title"], strict=True)
SC["SdgUpdate"] = obj({
    "title": STR(ex="Indústria, Inovação e Infraestrutura", minLength=1, maxLength=200), "description": nul(TXT(ex="Texto oficial atualizado.")),
    "icon": nul(STR(ex="ods-09.svg", maxLength=100)), "active": BOOL(ex=False),
}, desc="O número da ODS não é editável. Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["PublicSdg"] = obj({"id": INT(ex=9), "number": INT(ex=9), "title": STR(ex="Indústria, Inovação e Infraestrutura"),
                       "description": nul(TXT(ex="Construir infraestruturas resilientes...")), "icon": nul(STR(ex="ods-09.svg"))},
                      ["id", "number", "title", "description", "icon"])

# ---------------------------------------------------------------- editions
SC["Edition"] = obj({
    "id": INT(ex=3), "year": INT(ex=2026), "semester": INT(ex=1, enum=[1, 2]), "name": nul(STR(ex="Desafio X 2026/1")),
    "status": ref("EditionStatus"), "regulation_url": nul(URL("URL do PDF do edital.", "https://storage.projetox.edu.br/editais/2026-1.pdf")),
    "min_members": INT(ex=3, minimum=1), "max_members": INT(ex=5, minimum=1),
    "published_at": nul(DT(ex=None)), "closed_at": nul(DT(ex=None)), "created_at": DT(), "updated_at": DT(),
}, ["id", "year", "semester", "name", "status", "regulation_url", "min_members", "max_members", "published_at", "closed_at", "created_at", "updated_at"])
SC["EditionCreate"] = obj({"year": INT(ex=2026, minimum=2000, maximum=2100), "semester": INT(ex=1, enum=[1, 2]), "name": nul(STR(ex="Desafio X 2026/1", maxLength=100))},
                          ["year", "semester"], strict=True)
SC["EditionUpdate"] = obj({"name": nul(STR(ex="Desafio X 2026/1", maxLength=100)), "min_members": INT(ex=3, minimum=1, maximum=20), "max_members": INT(ex=5, minimum=1, maximum=20)},
                          desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["EditionPublish"] = obj({"notice_file": STR("PDF do edital oficial.", contentMediaType="application/pdf", format="binary")}, ["notice_file"])
PUBLICATION_PENDING = {
    "challenges": "Cadastre um desafio ativo para curso e ODS ativos.",
    "stages": "As etapas pontuadas devem somar 10,00 pontos.",
}
SC["PublicationReadiness"] = obj({
    "ready": BOOL("Verdadeiro quando não há pendência e o edital pode ser publicado.", False),
    "pending": obj({key: STR(f"Mensagem da pendência {key}.", PUBLICATION_PENDING.get(key, "Texto da pendência."))
                    for key in ["published_edition", "courses", "sdgs", "challenges", "categories", "criteria", "team_limits", "stages", "stage_criteria", "teachers"]},
                   desc="Pendência -> mensagem; só as chaves com pendência aparecem. Vazio quando ready é verdadeiro.", strict=True,
                   examples=[PUBLICATION_PENDING]),
}, ["ready", "pending"], "Prontidão da edição para publicação: as mesmas pendências do 409 publication_requirements_not_met.")
SC["EditionClose"] = obj({"confirm": {"type": "boolean", "const": True, "description": "Confirmação explícita do encerramento irreversível (P-45).", "examples": [True]}}, ["confirm"], strict=True)
SC["EditionSdgsUpdate"] = obj({"sdg_ids": arr(INT(ex=9), uniqueItems=True, description="Conjunto completo de ODS habilitadas na edição.")}, ["sdg_ids"], strict=True)
SC["Challenge"] = obj({
    "id": INT(ex=15), "edition_id": INT(ex=3), "course": ref("CourseSummary"), "sdg": ref("SdgSummary"),
    "description": TXT(ex="Propor uma solução para reduzir o desperdício de água nas instalações da universidade."),
    "active": BOOL(ex=True), "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "course", "sdg", "description", "active", "created_at", "updated_at"])
SC["ChallengeCreate"] = obj({
    "course_id": INT(ex=1), "sdg_id": INT(ex=9),
    "description": TXT(ex="Propor uma solução para reduzir o desperdício de água nas instalações da universidade."),
    "active": BOOL(ex=True, default=True),
}, ["course_id", "sdg_id", "description"], strict=True)
SC["ChallengeUpdate"] = obj({
    "course_id": INT(ex=1), "sdg_id": INT(ex=9),
    "description": TXT(ex="Texto revisado do desafio."), "active": BOOL(ex=False),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["Category"] = obj({
    "id": INT(ex=2), "edition_id": INT(ex=3), "name": STR(ex="Protótipos e Artefatos"),
    "description": nul(TXT(ex="Categoria A do Art. 2 do regulamento.")), "active": BOOL(ex=True), "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "name", "description", "active", "created_at", "updated_at"])
SC["CategoryCreate"] = obj({"name": STR(ex="Protótipos e Artefatos", minLength=1, maxLength=150), "description": nul(TXT(ex="Categoria A do Art. 2 do regulamento.")),
                            "active": BOOL(ex=True, default=True)}, ["name"], strict=True)
SC["CategoryUpdate"] = obj({"name": STR(ex="Protótipos e Artefatos", minLength=1, maxLength=150), "description": nul(TXT(ex="Descrição revisada.")), "active": BOOL(ex=False)},
                           desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["Criterion"] = obj({
    "id": INT(ex=21), "edition_id": INT(ex=3), "name": STR(ex="Inovação"),
    "rubric": nul(TXT("Rubrica do critério e das faixas de desempenho.", "Avalia o grau de originalidade da solução...")),
    "tiebreak_order": nul(INT("Ordem no desempate; nulo quando não participa.", 1, minimum=1)),
    "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "name", "rubric", "tiebreak_order", "created_at", "updated_at"])
SC["CriterionCreate"] = obj({"name": STR(ex="Inovação", minLength=1, maxLength=150), "rubric": nul(TXT(ex="Avalia o grau de originalidade da solução...")),
                             "tiebreak_order": nul(INT(ex=1, minimum=1, maximum=32767))}, ["name"], strict=True)
SC["CriterionUpdate"] = obj({"name": STR(ex="Inovação", minLength=1, maxLength=150), "rubric": nul(TXT(ex="Faixas revisadas.")), "tiebreak_order": nul(INT(ex=None, minimum=1, maximum=32767))},
                            desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["TiebreakCriterion"] = obj({"id": INT(ex=21), "name": STR(ex="Inovação"),
                               "tiebreak_order": nul(INT("Posição no desempate; nulo quando não desempata.", 1, minimum=1))},
                              ["id", "name", "tiebreak_order"])
SC["TiebreakChange"] = obj({"changed_by": ref("UserSummary"), "created_at": DT(),
                            "previous": arr(ref("CriterionRef"), description="Ordem anterior, com os nomes da época."),
                            "current": arr(ref("CriterionRef"), description="Ordem nova.")},
                           ["changed_by", "created_at", "previous", "current"])
_TIEBREAK = {"criteria": arr(ref("TiebreakCriterion"), description="Todos os critérios da edição; os que desempatam vêm primeiro, na ordem."),
             "history": arr(ref("TiebreakChange"), description="Da mudança mais recente para a mais antiga.")}
SC["Tiebreak"] = obj(_TIEBREAK, ["criteria", "history"])
SC["TiebreakResult"] = obj(_TIEBREAK | {"ranking_recalculated": BOOL("true quando havia ranking gravado e ele foi recalculado; os finalistas não mudam.", True)},
                           ["criteria", "history", "ranking_recalculated"])
SC["TiebreakWrite"] = obj({"criterion_ids": arr(INT(ex=21, minimum=1), uniqueItems=True, description="Critérios na ordem do desempate; lista vazia limpa.")},
                          ["criterion_ids"], strict=True)
SC["DeliverableField"] = obj({
    "id": INT(ex=31), "kind": ref("FieldType"), "label": STR(ex="Relatório técnico (PDF)"), "required": BOOL(ex=True),
    "formats": nul(STR("Formatos permitidos (somente FILE).", "pdf")), "max_size_mb": nul(INT(ex=10, minimum=1)),
}, ["id", "kind", "label", "required", "formats", "max_size_mb"])
SC["DeliverableFieldWrite"] = obj({
    "id": INT("Informe para atualizar um campo existente; omita para criar.", 31),
    "kind": ref("FieldType"), "label": STR(ex="Relatório técnico (PDF)", maxLength=150), "required": BOOL(ex=True, default=True),
    "formats": nul(STR(ex="pdf", maxLength=200)), "max_size_mb": nul(INT(ex=10, minimum=1)),
}, ["kind"], strict=True)
SC["StageVideo"] = obj({
    "title": STR(ex="Como montar o pitch", minLength=1, maxLength=150),
    "url": URL("Link http ou https.", "https://www.youtube.com/watch?v=exemplo", maxLength=500),
}, ["title", "url"], strict=True)
SC["StageVideosUpdate"] = obj({"videos": arr(ref("StageVideo"), maxItems=10, description="Lista completa; vazia remove todos.")}, ["videos"], strict=True)
SC["Stage"] = obj({
    "id": INT(ex=7), "edition_id": INT(ex=3), "order": INT(ex=3), "name": STR(ex="Entrega Preliminar"), "description": TXT("O que a etapa pede na entrega, para o aluno (#399).", "Vídeo de 2 a 5 minutos mostrando o protótipo."), "kind": ref("StageType"),
    "starts_at": DT(ex="2026-04-01T00:00:00Z"), "ends_at": DT(ex="2026-04-20T23:59:00Z"),
    "evaluation_ends_at": nul(DT("Prazo limite para avaliação dos professores; obrigatório em etapa pontuada (P-19).", "2026-04-27T23:59:00Z")),
    "scored": BOOL(ex=True),
    "max_score": nul(DEC(ex="3.00")), "min_evaluations": INT(ex=2, minimum=1),
    "submission_fields": arr(ref("DeliverableField")),
    "videos": arr(ref("StageVideo"), description="Orientações em vídeo; vazia quando não há."), "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "order", "name", "description", "kind", "starts_at", "ends_at", "evaluation_ends_at", "scored", "max_score", "min_evaluations", "submission_fields", "videos", "created_at", "updated_at"])
SC["StageCreate"] = obj({
    "order": INT(ex=3, minimum=1), "name": STR(ex="Entrega Preliminar", maxLength=100), "description": TXT("Opcional; vazio por padrão. Espaços nas pontas são removidos.", "Vídeo de 2 a 5 minutos mostrando o protótipo.", maxLength=2000), "kind": ref("StageType"),
    "starts_at": DT(ex="2026-04-01T00:00:00Z"), "ends_at": DT(ex="2026-04-20T23:59:00Z"),
    "evaluation_ends_at": nul(DT("Prazo limite para avaliação dos professores; obrigatório e posterior a ends_at quando scored=true.", "2026-04-27T23:59:00Z")),
    "scored": BOOL(ex=True, default=True),
    "max_score": nul(DEC(ex="3.00")), "min_evaluations": INT(ex=2, minimum=1, default=1),
    "submission_fields": arr(ref("DeliverableFieldWrite")),
}, ["order", "name", "kind", "starts_at", "ends_at"], strict=True)
SC["StageUpdate"] = obj({
    "order": INT(ex=3, minimum=1), "name": STR(ex="Entrega Preliminar", maxLength=100), "description": TXT("Opcional; vazio por padrão. Espaços nas pontas são removidos.", "Vídeo de 2 a 5 minutos mostrando o protótipo.", maxLength=2000), "kind": ref("StageType"),
    "starts_at": DT(ex="2026-04-01T00:00:00Z"), "ends_at": DT(ex="2026-04-22T23:59:00Z"),
    "evaluation_ends_at": nul(DT(ex="2026-04-29T23:59:00Z")),
    "scored": BOOL(ex=True),
    "max_score": nul(DEC(ex="3.00")), "min_evaluations": INT(ex=2, minimum=1),
    "submission_fields": arr(ref("DeliverableFieldWrite"), description="Quando informado, substitui o conjunto de campos da etapa."),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)
SC["StageDeadlineExtensionWrite"] = obj({
    "ends_at": DT("Novo fim das entregas; precisa ser depois do atual.", "2026-04-27T23:59:00Z"),
    "evaluation_ends_at": nul(DT("Novo fim da avaliação; só em etapa pontuada e depois do atual. Omitido ou nulo, o atual é mantido.", "2026-05-04T23:59:00Z")),
    "reason": TXT("Justificativa do adiamento (obrigatória, sem ser só espaços).", "Mudança no calendário acadêmico.", minLength=1),
}, ["ends_at", "reason"], strict=True)
SC["StageDeadlineExtension"] = obj({
    "id": INT(ex=2), "stage_id": INT(ex=7),
    "previous_ends_at": DT(ex="2026-04-22T23:59:00Z"), "ends_at": DT(ex="2026-04-27T23:59:00Z"),
    "previous_evaluation_ends_at": nul(DT(ex="2026-04-29T23:59:00Z")), "evaluation_ends_at": nul(DT(ex="2026-05-04T23:59:00Z")),
    "reason": TXT(ex="Mudança no calendário acadêmico."),
    "granted_by": INT("Id do administrador.", 1), "granted_at": DT(ex="2026-04-10T14:30:00Z"),
}, ["id", "stage_id", "previous_ends_at", "ends_at", "previous_evaluation_ends_at", "evaluation_ends_at", "reason", "granted_by", "granted_at"],
    desc="Adiamento gravado; é o histórico da mudança de prazo e não se altera nem se apaga.")
SC["StageCriterion"] = obj({"id": INT(ex=51), "criterion": obj({"id": INT(ex=21), "name": STR(ex="Inovação")}, ["id", "name"]), "max_score": DEC("Pontuação máxima do critério na etapa. Padrão 10 (escala do Quadro 1); funciona como peso, sem somar o valor da etapa (D-02).", "10.00")},
                           ["id", "criterion", "max_score"])
SC["StageCriteriaUpdate"] = obj({"items": arr(obj({"criterion_id": INT(ex=21), "max_score": DEC("Pontuação máxima do critério na etapa. Padrão 10 (escala do Quadro 1); funciona como peso, sem somar o valor da etapa (D-02).", "10.00")}, ["criterion_id", "max_score"], strict=True),
                                              description="Conjunto completo de critérios da etapa.")}, ["items"], strict=True)
SC["FinalQuestion"] = obj({"id": INT(ex=61), "order": INT(ex=1), "prompt": TXT(ex="Clareza e qualidade do pitch"), "kind": ref("QuestionType"),
                           "max_score": nul(DEC(ex="10.00"))}, ["id", "order", "prompt", "kind", "max_score"])
SC["FinalForm"] = obj({"id": INT(ex=4), "edition_id": INT(ex=3), "title": nul(STR(ex="Avaliação da Apresentação Final")), "published": BOOL(ex=False),
                       "questions": arr(ref("FinalQuestion")), "created_at": DT(), "updated_at": DT()},
                      ["id", "edition_id", "title", "published", "questions", "created_at", "updated_at"])
SC["FinalQuestionWrite"] = obj({"order": INT(ex=1, minimum=1, maximum=32767), "prompt": TXT(ex="Clareza e qualidade do pitch", minLength=1), "kind": ref("QuestionType"),
                                "max_score": nul(DEC("Obrigatória e positiva para SCORE; nula para CONCEPT e TEXT.", "10.00"))},
                               ["order", "prompt", "kind"], strict=True)
SC["FinalFormWrite"] = obj({"title": nul(STR(ex="Avaliação da Apresentação Final", maxLength=150)),
                            "questions": arr(ref("FinalQuestionWrite"), minItems=1, description="Conjunto completo de perguntas.")},
                           ["questions"], strict=True)
SC["EditionEvaluator"] = obj({
    "id": INT(ex=5), "edition_id": INT(ex=3),
    "evaluator": obj({"user_id": USER_ID(), "name": STR(ex="Ana Ribeiro"), "email": EMAIL(ex="avaliador@instituicao.com"),
                      "institution": nul(STR(ex="Instituto Tecnológico do Tocantins"))}, ["user_id", "name", "email", "institution"]),
    "course": nul(ref("CourseSummary")), "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "evaluator", "course", "created_at", "updated_at"], desc="course nulo = abrangência em todos os cursos da edição.")
SC["EditionEvaluatorCreate"] = obj({"evaluator_id": USER_ID(), "course_id": nul(INT("Nulo = todos os cursos.", None))}, ["evaluator_id", "course_id"], strict=True)
SC["EditionEvaluatorUpdate"] = obj({"course_id": nul(INT("Nulo = todos os cursos.", 1))}, ["course_id"], strict=True)

# ---------------------------------------------------------------- public
SC["StageSchedule"] = obj({
    "id": INT(ex=7), "order": INT(ex=3), "name": STR(ex="Entrega Preliminar"), "description": TXT("O que a etapa pede na entrega, para o aluno (#399).", "Vídeo de 2 a 5 minutos mostrando o protótipo."), "kind": ref("StageType"),
    "starts_at": DT(ex="2026-04-01T00:00:00Z"), "ends_at": DT(ex="2026-04-20T23:59:00Z"),
    "evaluation_ends_at": nul(DT(ex="2026-04-27T23:59:00Z")),
    "scored": BOOL(ex=True), "max_score": nul(DEC(ex="3.00")), "phase_status": ref("PhaseStatus"),
    "videos": arr(ref("StageVideo"), description="Orientações em vídeo; vazia quando não há."),
}, ["id", "order", "name", "description", "kind", "starts_at", "ends_at", "evaluation_ends_at", "scored", "max_score", "phase_status", "videos"])
SC["PublicChallenge"] = obj({"id": INT(ex=15),
                             "description": TXT(ex="Propor uma solução para reduzir o desperdício de água nas instalações da universidade."),
                             "course": ref("CourseSummary"), "sdg": ref("SdgSummary")}, ["id", "description", "course", "sdg"])
SC["PublicEdition"] = obj({
    "edition": ref("EditionSummary"), "regulation_url": nul(URL(ex="https://storage.projetox.edu.br/editais/2026-1.pdf")),
    "stages": arr(ref("StageSchedule")), "sdgs": arr(ref("PublicSdg")), "challenges": arr(ref("PublicChallenge")),
}, ["edition", "regulation_url", "stages", "sdgs", "challenges"])
SC["PublicEditionListItem"] = obj({"edition": ref("EditionSummary"), "closed_at": nul(DT(ex="2026-07-10T18:00:00Z"))}, ["edition", "closed_at"])
SC["PublicProject"] = obj({
    "id": INT(ex=40), "edition": ref("EditionSummary"), "title": STR(ex="Monitoramento inteligente do consumo de água"),
    "summary": TXT(ex="Sensores de baixo custo e um painel web para identificar vazamentos no campus."),
    "course": ref("CourseSummary"), "sdg": ref("SdgSummary"), "category": nul(ref("CategoryRef")),
    "members": arr(obj({"name": STR(ex="Maria Souza")}, ["name"])),
}, ["id", "edition", "title", "summary", "course", "sdg", "category", "members"],
    desc="Identidade pública do projeto. course é o curso do desafio. Nunca inclui entregas, notas, feedbacks ou observações.")
SC["PublicProjectDetail"] = obj({
    **SC["PublicProject"]["properties"],
    "objective": TXT(ex="Reduzir em 20% o desperdício de água no campus."),
    "problem": TXT(ex="Vazamentos passam semanas sem ser percebidos."),
    "methodology": TXT(ex="Protótipo dos sensores e piloto em um bloco."),
    "target_audience": STR(ex="Alunos e equipe de manutenção"), "location": STR(ex="Campus sede"),
    "advisor_name": STR(ex="Carla Mendes"), "reference_url": STR("Link http ou https; em branco se não informado.", ex="https://example.com/repositorio"),
}, SC["PublicProject"]["required"] + ["objective", "problem", "methodology", "target_audience", "location", "advisor_name", "reference_url"],
    desc="PublicProject com os dados descritivos; campo não preenchido vem em branco. O e-mail da orientação nunca sai em rota pública.")
SC["Winner"] = obj({"award": INT(ex=1, enum=[1, 2, 3]), "course": ref("CourseSummary"), "category": ref("CategoryRef"), "project": ref("PublicProject")},
                   ["award", "course", "category", "project"])

# ---------------------------------------------------------------- teams
SC["TeamProjectSummary"] = obj({"title": STR("Pode vir vazio até o líder cadastrar os dados.", "Monitoramento inteligente do consumo de água"),
                                "summary": TXT(ex="Sensores de baixo custo e um painel web."), "objective": TXT(ex="Reduzir em 20% o desperdício de água."),
                                "problem": TXT(ex="Perda de água por vazamentos não detectados."),
                                "methodology": TXT(ex="Protótipo, testes em campo e análise dos dados."),
                                "target_audience": TXT(ex="Equipe de manutenção do campus."),
                                "location": STR(ex="Campus central"),
                                "advisor_name": STR(ex="Prof. João Lima"),
                                "reference_url": STR(ex="https://exemplo.com/projeto"),
                                "challenge": ref("ChallengeSummary"), "category": nul(ref("CategoryRef"))},
                               ["title", "summary", "objective", "problem", "methodology", "target_audience", "location",
                                "advisor_name", "reference_url", "challenge", "category"],
                               desc="Resumo do projeto para quem procura equipe ou analisa um pedido; campo não preenchido vem \"\". Sem e-mails (inclusive o da orientação), entregas, notas nem integrantes.")
SC["TeamMember"] = obj({"id": INT("Identificador do vínculo (team_member).", 101),
                        "student": obj({"user_id": USER_ID(), "name": STR(ex="Maria Souza"), "course": ref("CourseSummary"),
                                        "about": TXT("Apresentação do aluno (até 500 caracteres); vazia é \"\". Só para a liderança dos pedidos, colegas de equipe, professores do curso do desafio e a administração; nunca em rota pública.", "Gosto de dados e de campo.")}, ["user_id", "name", "course", "about"]),
                        "role": ref("MemberRole"), "joined_at": DT()}, ["id", "student", "role", "joined_at"])
SC["Team"] = obj({
    "id": INT(ex=12), "edition_id": INT(ex=3), "name": STR(ex="Equipe Aurora"), "code": STR("Código de identificação da equipe.", "DXA7K2"),
    "status": ref("TeamStatus"), "situation": nul(ref("TeamSituation")),
    "disqualification_reason": nul(TXT(ex=None)),
    "disqualified_at": nul(DT(ex=None)),
    "disqualified_by": nul(USER_ID("Administrador responsável pela desclassificação (P-22).", None)),
    "disqualified_by_name": nul(STR("Nome do responsável pela desclassificação; preenchido só para ADMIN.", None)),
    "formation_extended_until": nul(DT(ex=None)),
    "wanted_courses": arr(ref("CourseSummary"), description="Cursos que a equipe procura, por nome; só informativo."),
    "members": arr(ref("TeamMember"), description="Somente vínculos ativos."),
    "created_at": DT(), "updated_at": DT(),
}, ["id", "edition_id", "name", "code", "status", "situation", "disqualification_reason", "disqualified_at", "disqualified_by", "disqualified_by_name", "formation_extended_until", "wanted_courses", "members", "created_at", "updated_at"],
    desc="formation_extended_until: fim da janela extra para repor a vaga, concedida uma vez quando uma saída nas últimas 24 horas do prazo deixa a equipe abaixo do mínimo; nulo se não houve.")
SC["TeamLeave"] = obj({"confirm": BOOL("Confirma a saída que deixa a equipe abaixo do mínimo de integrantes. Corpo opcional; sem ele, confirm é false.", False)},
                      description="Corpo opcional.", strict=True)
SC["TeamUpdate"] = obj({"name": STR(ex="Equipe Aurora", maxLength=150, minLength=1),
                        "wanted_course_ids": arr(INT(ex=2, minimum=1), uniqueItems=True, maxItems=50, description="Cursos que a equipe procura (até 50). Omitido mantém os atuais; [] limpa; id repetido conta uma vez; id inexistente é 400 em wanted_course_ids.")},
                       ["name"], strict=True,
                       desc="Nome e cursos procurados são editáveis; integrantes, liderança e projeto têm rotas próprias.")
SC["TeamCreate"] = obj({"name": STR(ex="Equipe Aurora", maxLength=150),
                        "invitations": arr(ref("InvitationCreate"), minItems=1,
                                           description="Alunos a convidar, por student_id ou email. De min_members - 1 a max_members - 1 (nunca menos de 1).")},
                       ["name", "invitations"], strict=True)
SC["TeamLeader"] = obj({"name": STR(ex="Maria Souza"), "course": ref("CourseSummary")}, ["name", "course"],
                       desc="Líder ativo da equipe.")
SC["TeamListing"] = obj({"id": INT(ex=12), "name": STR(ex="Equipe Aurora"), "code": STR(ex="DXA7K2"), "member_count": INT(ex=3),
                         "available_slots": INT(ex=2), "courses": arr(ref("CourseSummary"), description="Cursos dos integrantes ativos."),
                         "wanted_courses": arr(ref("CourseSummary"), description="Cursos que a equipe procura, por nome; só informativo."),
                         "project": nul(ref("TeamProjectSummary")), "leader": nul(ref("TeamLeader"))},
                        ["id", "name", "code", "member_count", "available_slots", "courses", "wanted_courses", "project", "leader"],
                        desc="project é nulo enquanto a equipe não escolheu o desafio. O about dos alunos nunca vem aqui.")
SC["AdminTeamListItem"] = obj({"id": INT(ex=12), "edition_id": INT(ex=3), "name": STR(ex="Equipe Aurora"), "code": STR(ex="DXA7K2"),
                               "status": ref("TeamStatus"), "situation": nul(ref("TeamSituation")), "member_count": INT(ex=4),
                               "project": nul(ref("ProjectRef"))},
                              ["id", "edition_id", "name", "code", "status", "situation", "member_count", "project"])
SC["TeamDisqualify"] = obj({"reason": TXT("Justificativa obrigatória.", "Plágio comprovado na entrega preliminar.", minLength=1)}, ["reason"], strict=True)
SC["InvitableStudent"] = obj(
    {
        "id": USER_ID("Use como student_id no convite.", 42),
        "name": STR(ex="Maria Souza"),
        "course": ref("CourseSummary"),
    },
    ["id", "name", "course"],
    desc="Sem e-mail, matrícula ou período (LGPD).",
)

SC["InvitationCreate"] = {
    "oneOf": [
        obj(
            {"student_id": USER_ID("Aluno cadastrado a ser convidado."), "message": TXT("Recado opcional (#399). Espaços nas pontas são removidos.", "Vem para a equipe!", maxLength=300)},
            ["student_id"],
            strict=True,
        ),
        obj(
            {
                "email": EMAIL(
                    "E-mail de aluno cadastrado, ativo e com e-mail confirmado."
                ),
                "message": TXT("Recado opcional (#399). Espaços nas pontas são removidos.", "Vem para a equipe!", maxLength=300),
            },
            ["email"],
            strict=True,
        ),
    ],
    "description": (
        "Um aluno, por student_id ou por email, nunca os dois "
        "(400 validation_error)."
    ),
}
SC["Invitation"] = obj(
    {
        "id": INT(ex=88),
        "team": ref("TeamRef"),
        "student": obj(
            {
                "user_id": USER_ID(),
                "name": STR(ex="João Lima"),
            },
            ["user_id", "name"],
        ),
        "status": ref("InvitationStatus"),
        "message": TXT("Recado de quem enviou (#399); vazio quando não há.", "Vem para a equipe!"),
        "created_at": DT(),
        "responded_at": nul(DT(ex=None)),
        "leader": nul(ref("TeamLeader")),
        "expires_at": nul(
            DT(
                "Prazo para responder: o mais tarde entre o fim da etapa de "
                "formação e a janela extra da equipe. Só em convite PENDING.",
                "2026-10-30T23:59:00Z",
            )
        ),
    },
    [
        "id",
        "team",
        "student",
        "status",
        "message",
        "created_at",
        "responded_at",
        "leader",
        "expires_at",
    ],
)
SC["InvitationResponse"] = obj({"status": STR(ex="ACCEPTED", enum=["ACCEPTED", "DECLINED"])}, ["status"], strict=True)
SC["JoinRequestTeam"] = obj({"id": INT(ex=12), "name": STR(ex="Equipe Aurora"), "code": STR(ex="DXA7K2"), "project": nul(ref("TeamProjectSummary"))},
                             ["id", "name", "code", "project"])
SC["JoinRequest"] = obj({"id": INT(ex=45), "team": ref("JoinRequestTeam"),
                         "student": obj({"user_id": USER_ID(), "name": STR(ex="Pedro Alves"), "course": ref("CourseSummary"),
                                         "about": TXT("Apresentação do aluno (até 500 caracteres); vazia é \"\". Só para a liderança dos pedidos, colegas de equipe, professores do curso do desafio e a administração; nunca em rota pública.", "Gosto de dados e de campo.")}, ["user_id", "name", "course", "about"]),
                         "status": ref("RequestStatus"), "message": TXT("Recado de quem enviou (#399); vazio quando não há.", "Sou de Direito e quero ajudar."), "created_at": DT(), "responded_at": nul(DT(ex=None))},
                        ["id", "team", "student", "status", "message", "created_at", "responded_at"])
SC["JoinRequestCreate"] = obj({"message": TXT("Recado opcional (#399). Espaços nas pontas são removidos.", "Sou de Direito e quero ajudar.", maxLength=300)}, strict=True,
                              desc="Corpo opcional: sem corpo, o pedido vai sem recado.")
SC["JoinRequestDecision"] = obj({"status": STR(ex="APPROVED", enum=["APPROVED", "REJECTED"])}, ["status"], strict=True)
SC["LeadershipTransfer"] = obj({"member_id": INT("Vínculo (team_member) ativo que receberá a liderança.", 102, minimum=1)}, ["member_id"], strict=True)
SC["LeadershipRequestCreate"] = obj({"justification": TXT(ex="O líder anterior deixou a instituição sem transferir a liderança.", minLength=1)}, ["justification"], strict=True)
SC["LeadershipRequest"] = obj({
    "id": INT(ex=9), "team": ref("TeamRef"), "requester": ref("UserSummary"), "justification": TXT(ex="O líder anterior deixou a instituição sem transferir a liderança."),
    "status": ref("RequestStatus"), "teacher": nul(ref("UserSummary")), "decision_justification": nul(TXT(ex=None)),
    "created_at": DT(), "decided_at": nul(DT(ex=None)),
    "can_decide": BOOL("Quem consulta pode decidir pedidos desta equipe: professor do curso do desafio e, havendo coordenador, só ele. Não considera a situação do pedido; para aluno é sempre false.", True),
    "coordinator_name": nul(STR("Coordenador ativo do curso do desafio; nulo quando não há.", ex="João Pereira")),
}, ["id", "team", "requester", "justification", "status", "teacher", "decision_justification", "created_at", "decided_at", "can_decide", "coordinator_name"])
SC["LeadershipDecision"] = obj({"status": STR(ex="APPROVED", enum=["APPROVED", "REJECTED"]),
                                "decision_justification": TXT(ex="Integrante ativo e com participação regular.", minLength=1)},
                               ["status", "decision_justification"], strict=True)
SC["MemberNoteCreate"] = obj({
    "member_id": INT("Vínculo (team_member) observado.", 103, minimum=1),
    "text": TXT(ex="Não participou das duas últimas reuniões.", minLength=1),
}, ["member_id", "text"], strict=True)
SC["MemberNoteCreated"] = obj({"id": INT(ex=17), "created_at": DT()}, ["id", "created_at"], desc="Não retorna o conteúdo: o líder não pode visualizá-lo (RF33).")
SC["MemberNote"] = obj({
    "id": INT(ex=17),
    "member": ref("UserSummary"),
    "author": ref("UserSummary"),
    "text": TXT(ex="Não participou das duas últimas reuniões."),
    "created_at": DT(),
}, ["id", "member", "author", "text", "created_at"])

# ---------------------------------------------------------------- projects
SC["Project"] = obj({
    "id": INT(ex=40), "team_id": INT(ex=12), "edition_id": INT(ex=3), "challenge": nul(ref("ChallengeSummary")), "category": nul(ref("CategoryRef")),
    "title": STR("Em branco até o líder cadastrar os dados do projeto (RF30).", ex="Monitoramento inteligente do consumo de água"),
    "summary": TXT("Em branco até o líder cadastrar os dados do projeto (RF30).", ex="Sensores de baixo custo e um painel web para identificar vazamentos no campus."),
    "objective": TXT(ex="Reduzir em 20% o desperdício de água no campus."),
    "problem": TXT(ex="Vazamentos passam semanas sem ser percebidos."),
    "methodology": TXT(ex="Protótipo dos sensores e piloto em um bloco."),
    "target_audience": STR(ex="Alunos e equipe de manutenção"), "location": STR(ex="Campus sede"),
    "advisor_name": STR(ex="Carla Mendes"),
    "advisor_email": STR("E-mail da orientação; em branco se não informado.", ex="carla.mendes@catolica-to.edu.br"),
    "reference_url": STR("Link http ou https; em branco se não informado.", ex="https://example.com/repositorio"),
    "declaration_accepted_at": nul(DT("Quando a liderança aceitou a declaração do projeto; nulo enquanto não houver registro (#418).")),
    "details_editable_until": nul(DT("Até quando a liderança pode editar título, resumo, objetivo e dados descritivos; nulo quando fechado. Desafio e categoria seguem o prazo de formação.")),
    "status": ref("ProjectStatus"),
    "courses": arr(ref("CourseSummary"), description="Cursos participantes (derivados dos integrantes ativos)."),
    "created_at": DT(), "updated_at": DT(),
}, ["id", "team_id", "edition_id", "challenge", "category", "title", "summary", "objective", "problem", "methodology",
    "target_audience", "location", "advisor_name", "advisor_email", "reference_url", "declaration_accepted_at", "details_editable_until", "status", "courses",
    "created_at", "updated_at"])
SC["ProjectRevisionChange"] = obj({"field": ref("ProjectTextField"), "previous": TXT("Texto antes da alteração; pode ser vazio.", "Reduzir o desperdício."),
                                  "current": TXT("Texto gravado; pode ser vazio.", "Reduzir em 20% o desperdício.")}, ["field", "previous", "current"])
SC["ProjectRevision"] = obj({"id": INT(ex=5), "edited_by": ref("UserSummary"), "created_at": DT(),
                            "changes": arr(ref("ProjectRevisionChange"), description="Um item por texto alterado.")}, ["id", "edited_by", "created_at", "changes"])
SC["ChallengeSelection"] = obj({"challenge_id": INT(ex=15)}, ["challenge_id"], strict=True)
SC["CategorySelection"] = obj({"category_id": INT(ex=2)}, ["category_id"], strict=True)
SC["ProjectDetailsWrite"] = obj({
    "title": STR(ex="Monitoramento inteligente do consumo de água", maxLength=200, minLength=1),
    "summary": TXT(ex="Sensores de baixo custo e um painel web para identificar vazamentos no campus.", minLength=1),
    "objective": TXT(ex="Reduzir em 20% o desperdício de água no campus."),
    "problem": TXT(ex="Vazamentos passam semanas sem ser percebidos.", maxLength=1000),
    "methodology": TXT(ex="Protótipo dos sensores e piloto em um bloco.", maxLength=1000),
    "target_audience": STR(ex="Alunos e equipe de manutenção", maxLength=200),
    "location": STR(ex="Campus sede", maxLength=200),
    "advisor_name": STR(ex="Carla Mendes", maxLength=150),
    "advisor_email": STR("E-mail válido ou em branco.", ex="carla.mendes@catolica-to.edu.br", maxLength=254),
    "reference_url": STR("Link http ou https, ou em branco.", ex="https://example.com/repositorio", maxLength=1000),
    "accept_declaration": BOOL("Declaração do projeto (#418). Precisa ser true enquanto o projeto não tiver o registro.", True, default=False),
}, ["title", "summary"], strict=True)
SC["ProjectOptions"] = obj({"challenges": arr(ref("PublicChallenge"), description="Desafios ativos dos cursos dos integrantes ativos."),
                            "categories": arr(obj({"id": INT(ex=2), "name": STR(ex="Protótipos e Artefatos"), "description": nul(TXT(ex="Categoria A do Art. 2."))},
                                                  ["id", "name", "description"]), description="Categorias ativas da edição.")},
                           ["challenges", "categories"])
SC["DeliverableItem"] = obj({"id": INT(ex=301), "field_id": nul(INT(ex=31)), "type": ref("FieldType"), "link": nul(URL(ex=None)),
                             "file_url": nul(P("string", "Caminho autenticado de download (GET projectsDownloadDeliverableFile), nunca uma URL pública do armazenamento. Nulo para link.",
                                               "/api/deliverable-items/301/file", format="uri-reference")),
                             "file_name": nul(STR(ex="relatorio.pdf")), "size_bytes": nul(INT(ex=1048576, minimum=1, format="int64")),
                             "content": nul({"oneOf": [ref("CanvasContent"), ref("LegacyCanvasContent"), ref("SwotContent")],
                                             "description": "Conteúdo preenchido no sistema (campo CANVAS ou SWOT). Nulo para link, arquivo e texto (P-47)."}),
                             "text": nul(TXT("Texto do campo TEXT (#399). Nulo nos demais tipos.", None))},
                            ["id", "field_id", "type", "link", "file_url", "file_name", "size_bytes", "content", "text"])
SC["ReceiptSummary"] = obj({"verification_code": STR(ex="3f2b8c1e9a7d4f60b5c2e1d0a9f8b7c6"), "file_url": nul(P("string", "Caminho autenticado do PDF do comprovante; nulo enquanto o PDF não for gerado. Nunca é URL pública.", None, format="uri-reference")),
                            "generated_at": DT()}, ["verification_code", "file_url", "generated_at"])
SC["DeliverableVersion"] = obj({"id": INT(ex=77), "number": INT(ex=2, minimum=1), "submitted_by": ref("UserSummary"), "submitted_at": DT(),
                                "notes": nul(TXT(ex="Correção do relatório.")), "items": arr(ref("DeliverableItem")), "receipt": nul(ref("ReceiptSummary"))},
                               ["id", "number", "submitted_by", "submitted_at", "notes", "items", "receipt"])
SC["StageDeliverable"] = obj({
    "stage": ref("StageSchedule"), "fields": arr(ref("DeliverableField")), "status": ref("DeliverableStatus"),
    "team_ends_at": DT("Prazo de envio da equipe: o fim da etapa ou a prorrogação concedida à equipe, o que for maior (RF14, #368). Use este campo, e não stage.ends_at, para saber se o envio está aberto.", "2026-04-22T23:59:00Z"),
    "official_version_id": nul(INT("Versão vigente no encerramento do prazo (nula enquanto aberto ou sem envio).", None)),
    "versions": arr(ref("DeliverableVersion"), description="Histórico completo, da mais recente para a mais antiga."),
}, ["stage", "fields", "status", "team_ends_at", "official_version_id", "versions"])
_CANVAS_BLOCKS = ["value_propositions", "target_audience", "channels_relationships", "key_activities_resources", "key_partnerships", "costs_sustainability"]
SC["CanvasContent"] = obj({b: STR(ex="Texto do bloco.", minLength=1, maxLength=5000) for b in _CANVAS_BLOCKS}, _CANVAS_BLOCKS, strict=True,
                          desc="Business Model Canvas (campo CANVAS), formato de envio: um texto não vazio por bloco, de até 5000 caracteres, os seis obrigatórios (P-47).")
_LEGACY_CANVAS_BLOCKS = ["customer_segments", "value_propositions", "channels", "customer_relationships", "revenue_streams", "key_resources", "key_activities", "key_partnerships", "cost_structure"]
SC["LegacyCanvasContent"] = obj({b: STR(ex="Texto do bloco.", minLength=1, maxLength=5000) for b in _LEGACY_CANVAS_BLOCKS}, _LEGACY_CANVAS_BLOCKS, strict=True,
                                desc="Canvas de nove blocos das entregas enviadas antes da troca. Só leitura: envio novo com este formato é recusado.")
_SWOT_QUADRANTS = ["strengths", "weaknesses", "opportunities", "threats"]
SC["SwotContent"] = obj({q: arr(STR(ex="Texto do item.", minLength=1, maxLength=5000), minItems=1, maxItems=20) for q in _SWOT_QUADRANTS}, _SWOT_QUADRANTS, strict=True,
                        desc="Matriz SWOT (campo SWOT): de 1 a 20 textos não vazios por quadrante, de até 5000 caracteres cada (P-47).")
SC["DeliverableSubmissionItem"] = obj({"field_id": INT(ex=31), "link": URL(ex="https://github.com/equipe/projeto"),
                                       "file_index": INT("Posição do arquivo em `files[]`. Só vale em multipart.", 0, minimum=0),
                                       "content": {"oneOf": [ref("CanvasContent"), ref("SwotContent")],
                                                   "description": "Conteúdo do campo CANVAS (CanvasContent) ou SWOT (SwotContent)."},
                                       "text": TXT("Texto do campo TEXT (#399): não vazio, até 5000 caracteres, sem espaços nas pontas.", "Nossa ideia é...", maxLength=5000)},
                                      ["field_id"], strict=True,
                                      desc="Informe `link` (campo LINK), `file_index` (campo FILE), `content` (campo CANVAS ou SWOT) ou `text` (campo TEXT), apenas um deles.")
SC["DeliverableSubmission"] = obj({
    "items": arr(ref("DeliverableSubmissionItem"), minItems=1, description="Um item por campo da etapa; campos obrigatórios devem constar. Em JSON vão links, canvas e SWOT."),
    "notes": TXT(ex="Correção do relatório."),
}, ["items"], strict=True, desc="Envio com links, canvas e SWOT, em JSON. Com arquivos (FILE), use multipart/form-data (DeliverableSubmissionMultipart, P-43).")
SC["DeliverableSubmissionMultipart"] = obj({
    "items": STR("Lista de itens em JSON, como em `DeliverableSubmission.items`. Item de arquivo usa `file_index`.",
                 '[{"field_id": 31, "link": "https://github.com/equipe/projeto"}, {"field_id": 32, "file_index": 0}]'),
    "notes": TXT(ex="Correção do relatório."),
    "files[]": arr(P("string", format="binary"), description="Arquivos da entrega; cada item de arquivo aponta para um deles por `file_index`. Sem arquivo sobrando."),
}, ["items"], strict=True, desc="Envio com arquivos (P-43). Aceita também o nome de campo `files`.")
SC["Receipt"] = obj({
    "id": INT(ex=55), "version_id": INT(ex=77), "number": INT(ex=2), "verification_code": STR(ex="3f2b8c1e9a7d4f60b5c2e1d0a9f8b7c6"),
    "file_url": nul(P("string", "Caminho autenticado do PDF do comprovante; nulo enquanto o PDF não for gerado. Nunca é URL pública.", None, format="uri-reference")), "generated_at": DT(),
    "team": ref("TeamRef"), "project": ref("ProjectRef"), "stage": ref("StageRef"), "submitted_at": DT(),
}, ["id", "version_id", "number", "verification_code", "file_url", "generated_at", "team", "project", "stage", "submitted_at"])

SC["DeadlineExtensionWrite"] = obj({
    "stage_id": INT("Etapa a prorrogar; precisa ser da edição do projeto.", 12),
    "ends_at": DT("Novo prazo da equipe; precisa ser depois do fim da etapa.", "2026-11-25T23:59:00Z"),
    "reason": TXT("Justificativa da prorrogação (obrigatória, sem ser só espaços).", "Atestado médico do líder.", minLength=1),
}, ["stage_id", "ends_at", "reason"], strict=True)
SC["DeadlineExtension"] = obj({
    "id": INT(ex=3), "team_id": INT(ex=15), "project_id": INT(ex=9), "stage_id": INT(ex=12),
    "ends_at": DT("Novo prazo da equipe na etapa.", "2026-11-25T23:59:00Z"), "reason": TXT(ex="Atestado médico do líder."),
    "granted_by": INT("Id do administrador.", 1), "granted_at": DT(ex="2026-11-20T14:30:00Z"),
}, ["id", "team_id", "project_id", "stage_id", "ends_at", "reason", "granted_by", "granted_at"],
    desc="Prorrogação gravada; é o histórico do ajuste e não se altera nem se apaga (P-21).")

# ---------------------------------------------------------------- dashboard
SC["ScoreSummary"] = obj({"status": ref("ScoreStatus"), "value": nul(DEC(ex="2.40"))}, ["status", "value"])
SC["DashboardStage"] = obj({"stage": ref("StageSchedule"), "deliverable_status": nul(ref("DeliverableStatus")),
                            "team_ends_at": nul(DT("Prazo de envio da equipe, com a prorrogação (RF14, #368). Nulo sem projeto ou em etapa que não é de entrega.", "2026-04-22T23:59:00Z")),
                            "score": nul(ref("ScoreSummary"))},
                           ["stage", "deliverable_status", "team_ends_at", "score"])
SC["PendingAction"] = obj({"kind": ref("PendingActionKind"), "description": STR(ex="Você recebeu um convite da Equipe Aurora."),
                           "reference_id": nul(INT("Identificador do recurso relacionado (convite, solicitação, etapa).", 88))},
                          ["kind", "description", "reference_id"])
SC["StudentDashboard"] = obj({
    "edition": nul(ref("EditionSummary")),
    "min_members": nul(INT("Mínimo de integrantes por equipe na edição vigente.", 3)),
    "max_members": nul(INT("Máximo de integrantes por equipe na edição vigente.", 5)),
    "team": nul(ref("Team")), "is_leader": BOOL(ex=True),
    "incomplete_requirements": arr(ref("IncompleteRequirement"), description="Vazio quando a equipe não foi marcada como incompleta (P-23)."),
    "project": nul(ref("Project")), "stages": arr(ref("DashboardStage")), "pending_actions": arr(ref("PendingAction")),
}, ["edition", "min_members", "max_members", "team", "is_leader", "incomplete_requirements", "project", "stages", "pending_actions"])

# ---------------------------------------------------------------- evaluations
SC["TeacherProjectRow"] = obj({
    "project": ref("ProjectRef"), "team": ref("TeamRef"), "team_status": ref("TeamStatus"),
    "challenge_course": ref("CourseSummary"), "stage": ref("StageRef"),
    "deliverable_status": ref("DeliverableStatus"), "evaluation_count": INT("Avaliações finalizadas na etapa.", 1),
    "min_evaluations": INT(ex=2), "my_evaluation_status": ref("MyEvaluationStatus"),
}, ["project", "team", "team_status", "challenge_course", "stage", "deliverable_status", "evaluation_count", "min_evaluations", "my_evaluation_status"])
SC["AdminEvaluation"] = obj({
    "id": INT(ex=201), "stage": obj({"id": INT(ex=7), "name": STR(ex="Entrega Preliminar")}, ["id", "name"]),
    "teacher": ref("UserSummary"), "finalized_at": DT(ex="2026-04-25T18:00:00Z"),
    "items": arr(obj({"stage_criterion_id": INT(ex=51), "criterion_name": STR(ex="Inovação"),
                      "points": DEC("Pontos atuais, já com as retificações.", "8.00"), "max_score": DEC(ex="10.00")},
                     ["stage_criterion_id", "criterion_name", "points", "max_score"])),
}, ["id", "stage", "teacher", "finalized_at", "items"], desc="Avaliação finalizada, para o admin retificar a nota.")
SC["EvaluationItem"] = obj({"stage_criterion_id": INT(ex=51), "points": DEC("Nota do critério, de 0 ao max_score do critério (padrão 10).", "8.00"), "comment": nul(TXT(ex="Boa fundamentação."))},
                           ["stage_criterion_id", "points", "comment"])
SC["Evaluation"] = obj({"id": INT(ex=201), "project_id": INT(ex=40), "stage_id": INT(ex=7), "status": ref("EvaluationStatus"),
                        "comment": nul(TXT(ex="Projeto bem estruturado; detalhar custos.")), "items": arr(ref("EvaluationItem")),
                        "total": DEC("Soma dos pontos dos itens.", "2.40"), "created_at": DT(), "finalized_at": nul(DT(ex=None))},
                       ["id", "project_id", "stage_id", "status", "comment", "items", "total", "created_at", "finalized_at"])
SC["EvaluationForm"] = obj({
    "project": ref("ProjectRef"), "stage": obj({"id": INT(ex=7), "name": STR(ex="Entrega Preliminar"), "max_score": DEC(ex="3.00")}, ["id", "name", "max_score"]),
    "criteria": arr(obj({"stage_criterion_id": INT(ex=51), "criterion": obj({"id": INT(ex=21), "name": STR(ex="Inovação"),
                                                                             "rubric": nul(TXT(ex="Avalia o grau de originalidade..."))}, ["id", "name", "rubric"]),
                         "max_score": DEC(ex="10.00")}, ["stage_criterion_id", "criterion", "max_score"])),
    "evaluation": nul(ref("Evaluation")),
}, ["project", "stage", "criteria", "evaluation"])
SC["EvaluationItemWrite"] = obj({"stage_criterion_id": INT(ex=51), "points": DEC("Nota do critério, de 0 ao max_score do critério (padrão 10).", "8.00"), "comment": nul(TXT(ex="Boa fundamentação."))},
                                ["stage_criterion_id", "points"], strict=True)
SC["EvaluationWrite"] = obj({"status": STR("DRAFT salva rascunho; FINALIZED conclui e torna a avaliação imutável.", "FINALIZED", enum=["DRAFT", "FINALIZED"]),
                             "comment": nul(TXT(ex="Projeto bem estruturado; detalhar custos.")),
                             "items": arr(ref("EvaluationItemWrite"), description="Um item por critério da etapa (todos obrigatórios para FINALIZED).")},
                            ["status", "items"], strict=True)
SC["RectificationWrite"] = obj({"stage_criterion_id": INT(ex=51), "new_points": DEC("Novo valor; de 0 até o máximo do critério e diferente do atual.", "1.50"),
                                "reason": TXT("Justificativa técnica ou operacional (obrigatória).", "Erro de digitação do professor.", minLength=1)},
                               ["stage_criterion_id", "new_points", "reason"], strict=True)
SC["Rectification"] = obj({
    "id": INT(ex=9), "evaluation_id": INT(ex=201), "stage_criterion_id": INT(ex=51),
    "previous_points": DEC(ex="1.00"), "new_points": DEC(ex="1.50"), "reason": TXT(ex="Erro de digitação do professor."),
    "rectified_by": INT("Id do administrador.", 1), "rectified_at": DT(ex="2026-11-18T21:30:00Z"),
    "stage_score": obj({"value": nul(DEC(ex="2.40")), "evaluation_count": INT(ex=2)}, ["value", "evaluation_count"],
                       "Nota da etapa já recalculada."),
}, ["id", "evaluation_id", "stage_criterion_id", "previous_points", "new_points", "reason", "rectified_by", "rectified_at", "stage_score"])
SC["StageScoreDetail"] = obj({
    "stage": ref("StageRef"), "max_score": DEC(ex="3.00"), "status": ref("ScoreStatus"),
    "value": nul(DEC("Cada avaliação finalizada vale (soma dos points / soma dos max_score dos critérios) × max_score da etapa; o valor é a média entre elas (D-02). Exibida quando DEFINITIVE. Zero quando ZERO_NO_SUBMISSION.", "2.40")),
    "evaluation_count": INT(ex=2), "min_evaluations": INT(ex=2), "deliverable_status": ref("DeliverableStatus"),
    "criteria": arr(obj({"criterion": ref("CriterionRef"), "max_score": DEC(ex="10.00"), "average": nul(DEC(ex="8.00"))}, ["criterion", "max_score", "average"]),
                    description="Média por critério entre as avaliações finalizadas."),
    "feedback": arr(obj({"comment": nul(TXT(ex="Projeto bem estruturado; detalhar custos.")),
                         "items": arr(obj({"criterion_name": STR(ex="Inovação"), "points": DEC(ex="8.00"), "comment": nul(TXT(ex="Boa fundamentação."))},
                                          ["criterion_name", "points", "comment"]))}, ["comment", "items"]),
                    description="Feedbacks das avaliações finalizadas, sem identificar o professor (P-44)."),
}, ["stage", "max_score", "status", "value", "evaluation_count", "min_evaluations", "deliverable_status", "criteria", "feedback"])
SC["ProjectScores"] = obj({"project": ref("ProjectRef"), "stages": arr(ref("StageScoreDetail"))}, ["project", "stages"])
SC["FinalistRow"] = obj({"project": ref("PublicProject"), "team": ref("TeamRef"), "my_evaluation_status": ref("FinalEvaluationStatus")},
                        ["project", "team", "my_evaluation_status"])
SC["FinalAnswer"] = obj({"question_id": INT(ex=61), "kind": ref("QuestionType"), "value": nul(DEC(ex="8.50")), "text": nul(TXT(ex=None))},
                        ["question_id", "kind", "value", "text"])
SC["FinalEvaluation"] = obj({"id": INT(ex=301), "status": ref("FinalEvaluationStatus"), "comment": nul(TXT(ex="Apresentação objetiva.")),
                             "answers": arr(ref("FinalAnswer")), "finalized_at": nul(DT(ex=None)), "created_at": DT(), "updated_at": DT()},
                            ["id", "status", "comment", "answers", "finalized_at", "created_at", "updated_at"])
SC["FinalEvaluationForm"] = obj({"project": ref("PublicProject"), "form": ref("FinalForm"), "evaluation": nul(ref("FinalEvaluation"))},
                                ["project", "form", "evaluation"])
SC["FinalFeedback"] = obj({"comment": TXT(ex="Projeto consistente e bem apresentado.", minLength=1), "finalized_at": DT(),
                           "reviewer_name": nul(STR("Nome do avaliador externo: só para o ADMIN; sempre nulo para a equipe.", "Ana Ribeiro"))},
                          ["comment", "finalized_at", "reviewer_name"], desc="Parecer final de um avaliador externo (RF43).")
SC["FinalAnswerWrite"] = obj({"question_id": INT(ex=61), "value": nul(DEC("Obrigatório para SCORE (0..max_score).", "8.50")),
                              "text": nul(TXT("Obrigatório para CONCEPT e TEXT.", None))}, ["question_id"], strict=True)
SC["FinalEvaluationWrite"] = obj({"status": STR(ex="EVALUATED", enum=["PENDING", "EVALUATED"]), "comment": nul(TXT("Parecer final: obrigatório para EVALUATED; o rascunho pode ficar sem.", "Apresentação objetiva.")),
                                  "answers": arr(ref("FinalAnswerWrite"))}, ["status", "answers"], strict=True)

# ---------------------------------------------------------------- results
SC["ResultRow"] = obj({"project": ref("ProjectRef"), "team": ref("TeamRef"), "course": ref("CourseSummary"), "category": nul(ref("CategoryRef")),
                      "final_score": DEC("Soma das notas das etapas de entrega pontuadas (0 a 10).", "7.50"),
                      "course_rank": INT("Posição no curso; empate total divide a posição (1, 1, 3).", 1, minimum=1),
                      "finalist": BOOL(ex=True),
                      "category_rank": nul(INT("Posição do finalista na categoria, na edição inteira (D-01); nula até o pódio ser calculado ou sem avaliação externa.", 1, minimum=1)),
                      "award": nul(INT("Colocação premiada (1 a 3) na categoria; nula quando não premiado.", 1, enum=[1, 2, 3]))},
                     ["project", "team", "course", "category", "final_score", "course_rank", "finalist", "category_rank", "award"])
SC["ResultExcluded"] = obj({"project_id": INT(ex=40), "team_id": INT(ex=12), "reason": ref("ResultExclusionReason")}, ["project_id", "team_id", "reason"])
SC["EditionResults"] = obj({"edition_id": INT(ex=3), "approved_at": nul(DT(ex=None)), "results": arr(ref("ResultRow")), "excluded": arr(ref("ResultExcluded"))},
                          ["edition_id", "approved_at", "results", "excluded"],
                          desc="Ranking gravado da edição, por curso, e os projetos que estão fora dele agora.")
SC["FinalistsSelect"] = obj({"project_ids": arr(INT(ex=40, minimum=1), minItems=1, uniqueItems=True,
                                                description="Lista completa de finalistas. Omitida: os 3 primeiros de cada curso (course_rank ≤ 3).")},
                           strict=True, description="Corpo opcional.")

# ---------------------------------------------------------------- support
SC["SupportTicketCreate"] = obj({"title": STR(ex="Correção de matrícula", maxLength=150, minLength=1),
                                 "description": TXT(ex="Minha matrícula foi cadastrada incorretamente.", minLength=1)},
                                ["title", "description"], strict=True)
SC["SupportTicket"] = obj({"id": UUID(ex="b7e1c2d4-5f6a-4b8c-9d0e-1f2a3b4c5d6e"), "title": STR(ex="Correção de matrícula"),
                           "description": TXT(ex="Minha matrícula foi cadastrada incorretamente."), "status": ref("SupportTicketStatus"),
                           "priority": ref("SupportTicketPriority"), "support_response": nul(TXT(ex=None)),
                           "responded_at": nul(DT("Quando a resposta atual foi dada (#399); nulo sem resposta. Só leitura.", None)),
                           "created_at": DT(), "updated_at": DT(), "resolved_at": nul(DT(ex=None))},
                          ["id", "title", "description", "status", "priority", "support_response", "responded_at", "created_at", "updated_at", "resolved_at"])
SC["SupportTicketAdmin"] = {"allOf": [ref("SupportTicket"), obj({
    "requester": obj({"user_id": USER_ID(), "name": STR(ex="Maria Souza"), "email": EMAIL(), "role": ref("UserRole")}, ["user_id", "name", "email", "role"]),
    "assigned_to": nul(ref("UserSummary")),
}, ["requester", "assigned_to"])]}
SC["SupportTicketAdminUpdate"] = obj({
    "status": ref("SupportTicketStatus"), "priority": ref("SupportTicketPriority"),
    "support_response": nul(TXT(ex="A matrícula foi corrigida conforme solicitado.")),
    "assigned_to": nul(USER_ID("Usuário ADMIN responsável (P-10).")),
}, desc="Ao menos um campo deve ser informado.", strict=True, minProperties=1)

# ---------------------------------------------------------------- notifications
SC["Notification"] = obj({"id": UUID(ex="c1d2e3f4-a5b6-4c7d-8e9f-0a1b2c3d4e5f"), "type": ref("NotificationType"),
                          "title": STR(ex="Novo convite de equipe"), "message": TXT(ex="Você foi convidado para a Equipe Aurora."),
                          "link": nul(STR("Destino relacionado (formato pendente, P-14).", "/convites/88")),
                          "read_at": nul(DT(ex=None)), "created_at": DT()},
                         ["id", "type", "title", "message", "link", "read_at", "created_at"])

# ---------------------------------------------------------------- paginated
SC["ProjectEvaluators"] = obj({
    "project_id": INT(ex=40), "title": STR("Vazio quando a equipe ainda não deu título ao projeto.", "Monitoramento inteligente do consumo de água"),
    "team": ref("TeamRef"), "course": ref("CourseSummary"),
    "evaluators": arr(obj({"user_id": USER_ID(), "name": STR(ex="Maria Souza"),
                           "available": BOOL("false com a conta ou o vínculo com o curso inativo.", True)},
                          ["user_id", "name", "available"])),
    "missing": INT("Vagas sem avaliador disponível.", 0, minimum=0),
}, ["project_id", "title", "team", "course", "evaluators", "missing"], desc="Projeto e seus avaliadores atribuídos.")
SC["EvaluatorAssignments"] = obj({
    "needed": INT("Avaliadores por projeto: o maior min_evaluations das etapas pontuadas.", 2, minimum=0),
    "projects": arr(ref("ProjectEvaluators")),
    "teachers": arr(obj({"user_id": USER_ID(), "name": STR(ex="Maria Souza"), "project_count": INT("Projetos da lista atribuídos ao professor.", 3, minimum=0)},
                        ["user_id", "name", "project_count"])),
}, ["needed", "projects", "teachers"])
SC["EvaluatorReplace"] = obj({"teacher_id": USER_ID("user_id do professor substituto.", 43)}, ["teacher_id"])
PStudent = paginated("StudentAdmin"); PTeacher = paginated("TeacherAdmin"); PEval = paginated("ExternalEvaluatorAdmin")
PPublicProject = paginated("PublicProject"); PTeamListing = paginated("TeamListing"); PAdminTeam = paginated("AdminTeamListItem")
PInvitable = paginated("InvitableStudent"); PTeacherRow = paginated("TeacherProjectRow"); PFinalist = paginated("FinalistRow"); PLeader = paginated("LeadershipRequest")
PTicket = paginated("SupportTicket"); PTicketAdmin = paginated("SupportTicketAdmin"); PNotif = paginated("Notification")

# ---------------------------------------------------------------- parameters
def pp(name, schema, desc):
    return {"name": name, "in": "path", "required": True, "description": desc, "schema": schema}
def qp(name, schema, desc):
    return {"name": name, "in": "query", "required": False, "description": desc, "schema": schema}
PARAMS = {
    "UserId": pp("user_id", {"type": "integer", "minimum": 1}, "Identificador do usuário."),
    "DomainId": pp("domain_id", {"type": "integer", "minimum": 1}, "Identificador do domínio de e-mail."),
    "CourseId": pp("course_id", {"type": "integer"}, "Identificador do curso."),
    "SdgId": pp("sdg_id", {"type": "integer"}, "Identificador da ODS."),
    "EditionId": pp("edition_id", {"type": "integer"}, "Identificador da edição."),
    "ChallengeId": pp("challenge_id", {"type": "integer"}, "Identificador do desafio."),
    "CategoryId": pp("category_id", {"type": "integer"}, "Identificador da categoria."),
    "CriterionId": pp("criterion_id", {"type": "integer"}, "Identificador do critério."),
    "StageId": pp("stage_id", {"type": "integer"}, "Identificador da etapa."),
    "EvaluatorId": pp("evaluator_id", {"type": "integer", "minimum": 1}, "Identificador do avaliador externo (user_id)."),
    "TeamId": pp("team_id", {"type": "integer"}, "Identificador da equipe."),
    "InvitationId": pp("invitation_id", {"type": "integer"}, "Identificador do convite."),
    "JoinRequestId": pp("join_request_id", {"type": "integer"}, "Identificador da solicitação de entrada."),
    "LeadershipRequestId": pp("leadership_request_id", {"type": "integer"}, "Identificador da solicitação de liderança."),
    "EvaluationId": pp("evaluation_id", {"type": "integer"}, "Identificador da avaliação."),
    "ProjectId": pp("project_id", {"type": "integer"}, "Identificador do projeto."),
    "ItemId": pp("item_id", {"type": "integer"}, "Identificador do item da entrega."),
    "RegulationToken": pp("token", {"type": "string", "format": "uuid"}, "Identificador do arquivo do edital, gerado na publicação; vem pronto no regulation_url."),
    "VersionId": pp("version_id", {"type": "integer"}, "Identificador da versão da entrega."),
    "TicketId": pp("ticket_id", {"type": "string", "format": "uuid"}, "Identificador do chamado."),
    "NotificationId": pp("notification_id", {"type": "string", "format": "uuid"}, "Identificador da notificação."),
    "Page": qp("page", {"type": "integer", "minimum": 1, "default": 1}, "Número da página (P-38). Página inexistente ou inválida responde 404 not_found."),
    "PageSize": qp("page_size", {"type": "integer", "default": 20}, "Itens por página (P-38). Ausente, inválido ou menor que 1 usa 20; acima de 100 é limitado a 100, sem erro."),
    "SearchPageSize": qp("page_size", {"type": "integer", "default": 20}, "Itens por página (P-38). Ausente, inválido ou menor que 1 usa 20; acima de 20 é limitado a 20, sem erro (busca de pessoas, #399)."),
    "Search": qp("search", {"type": "string"}, "Busca textual."),
    "StudentNameSearch": {"name": "search", "in": "query", "required": True, "description": "Parte do nome do aluno, com pelo menos 3 caracteres.",
                          "schema": {"type": "string", "minLength": 3}},
    "ActiveFilter": qp("active", {"type": "boolean"}, "Filtra pelo status de ativação."),
    "InstitutionalRoleFilter": qp("role", {"type": "string", "enum": ["STUDENT", "TEACHER"]}, "Filtra pelo perfil institucional."),
    "CourseFilter": qp("course_id", {"type": "integer"}, "Filtra por curso."),
    "SdgFilter": qp("sdg_id", {"type": "integer"}, "Filtra por ODS."),
    "EditionFilter": qp("edition_id", {"type": "integer"}, "Filtra por edição."),
    "CategoryFilter": qp("category_id", {"type": "integer"}, "Filtra por categoria."),
    "StageFilter": qp("stage_id", {"type": "integer"}, "Filtra por etapa."),
    "TeamStatusFilter": qp("status", ref("TeamStatus"), "Filtra pela situação da equipe."),
    "RequestStatusFilter": qp("status", ref("RequestStatus"), "Filtra pela situação da solicitação."),
    "InvitationStatusFilter": qp("status", ref("InvitationStatus"), "Filtra pela situação do convite."),
    "TicketStatusFilter": qp("status", ref("SupportTicketStatus"), "Filtra pela situação do chamado."),
    "TicketPriorityFilter": qp("priority", ref("SupportTicketPriority"), "Filtra pela prioridade."),
    "AssignedToFilter": qp("assigned_to", {"type": "integer", "minimum": 1}, "Filtra pelo responsável."),
    "PendingOnly": qp("pending_only", {"type": "boolean", "default": False}, "Somente entregas que aguardam a avaliação do professor autenticado."),
    "UnreadOnly": qp("unread", {"type": "boolean", "default": False}, "Somente notificações não lidas."),
}
PAGE = ["Page", "PageSize"]

# ============================================================== OPERATIONS
EV = "A edição vigente é a edição com status PUBLISHED (P-41)."

# ---------- auth
op("post", "/api/auth/sessions/microsoft", "authCreateMicrosoftSession", "auth", "Autenticar aluno ou professor com a Microsoft",
   ["RF18", "RF36"], [], "Troca o authorization code da Microsoft pela identidade do usuário e cria a sessão (cookie), como o login com senha. A troca do código ocorre no backend, com o client secret do app (plataforma Web no Entra ID). Exige o cabeçalho X-CSRFToken, obtido em GET /api/auth/csrf.",
   public=True, body=ref("MicrosoftSessionRequest"), ok=ref("MicrosoftSessionResponse"), ok_desc="Sessão criada.",
   rules=["Só contas do tenant da instituição são aceitas; código inválido, expirado, já usado ou de outro tenant retorna 401 invalid_credentials.",
          "Domínio @a.catolica-to.edu.br define o perfil STUDENT; @p.catolica-to.edu.br define TEACHER. Outros domínios são rejeitados (403 domain_role_mismatch).",
          "No primeiro acesso, cria o usuário com a identidade Microsoft (oid), sem senha e sem criar student/teacher. Usuário já cadastrado com o mesmo e-mail (ex.: professor criado pelo administrador) é vinculado à identidade.",
          "Se o e-mail já estiver vinculado a outra identidade Microsoft, a autenticação é recusada (409).",
          "Usuários inativos não recebem sessão (403 inactive_account).",
          "profile_completed=false indica que o frontend deve conduzir ao autocadastro (RF19) ou à configuração do professor (RF36.1).",
          "Microsoft indisponível ou login não configurado: 503 external_service_error.",
          "A sessão expira após 30 minutos de inatividade, renovados a cada requisição (P-03)."],
   errs=["401", "403"], conflicts=[("microsoft_identity_mismatch", "O e-mail já está vinculado a outra identidade Microsoft.")],
   pend=["P-02", "P-03", "P-42"])
SC["CsrfToken"] = obj({"csrfToken": STR("Valor para o cabeçalho X-CSRFToken. A resposta também grava o cookie csrftoken.", "pZ1d3x...")}, ["csrfToken"])
op("get", "/api/auth/csrf", "authGetCsrfToken", "auth", "Obter o token CSRF",
   ["RF01"], [], "Devolve o token CSRF e grava o cookie csrftoken. O frontend envia o token no cabeçalho X-CSRFToken em toda escrita, inclusive no login.",
   public=True, ok=ref("CsrfToken"))
op("post", "/api/auth/sessions/password", "authCreatePasswordSession", "auth", "Autenticar administrador ou avaliador externo com e-mail e senha",
   ["RF01", "RF41"], [], "Autentica contas com senha local (ADMIN e EXTERNAL_REVIEWER) e cria a sessão (cookie). Exige o cabeçalho X-CSRFToken, obtido em GET /api/auth/csrf.", public=True,
   body=ref("PasswordSessionRequest"), ok=ref("SessionResponse"), ok_desc="Sessão criada.",
   rules=["Credenciais inválidas, conta inexistente, conta inativa ou conta sem senha (somente Microsoft) retornam o mesmo erro 401 invalid_credentials, sem indicar o campo incorreto.",
          "Somente perfis ADMIN e EXTERNAL_REVIEWER autenticam por senha.",
          "EXTERNAL_REVIEWER só autentica se vinculado à edição vigente, a publicada (P-41); caso contrário, 403 reviewer_not_in_current_edition (RF41).",
          "A sessão expira após 30 minutos de inatividade, renovados a cada requisição (P-03)."],
   errs=["401", "403"], pend=["P-01", "P-03", "P-05"])
op("post", "/api/auth/logout", "authDeleteSession", "auth", "Encerrar a sessão",
   ["RF01", "RF18", "RF36", "RF41"], ALL, "Encerra a sessão do usuário autenticado. Exige o cabeçalho X-CSRFToken.",
   ok_code="204", ok_desc="Sessão encerrada.", pend=["P-03"])
op("get", "/api/auth/me", "authGetCurrentUser", "auth", "Consultar o usuário autenticado",
   ["RF01", "RF18", "RF36", "RF41"], ALL, "Devolve os dados do usuário da sessão atual.",
   ok=ref("SessionResponse"), pend=["P-03"])
op("post", "/api/auth/students", "authCompleteStudentProfile", "auth", "Concluir autocadastro do aluno",
   ["RF19"], ["STUDENT"], "Cria o perfil acadêmico (student) do usuário autenticado pela Microsoft.",
   authz="Somente o próprio usuário autenticado; o user_id vem do token, nunca do corpo.",
   body=ref("StudentProfileCreate"), ok=ref("StudentProfileCreated"), ok_code="201", ok_desc="Perfil criado.",
   rules=["O curso deve existir e estar ativo.", "registration_number é única.", "term deve estar entre 1 e course.term_count.",
          "accepted_terms_version é obrigatória e precisa ser a atual (400 validation_error em accepted_terms_version); o aceite é gravado junto com o perfil (#418).",
          "Operação transacional; não retorna senha nem tokens do provedor."],
   conflicts=[("student_profile_exists", "O perfil de aluno já foi configurado."), ("registration_number_taken", "Matrícula já cadastrada.")],
   pend=["P-02"])
SC["MyProfile"] = obj({"name": STR(ex="Maria Souza"), "email": EMAIL(), "registration_number": STR(ex="20261234"),
                       "course": ref("CourseSummary"), "term": INT(ex=3, minimum=1),
                       "about": TXT("Apresentação do aluno, até 500 caracteres; vazio é \"\". Nunca sai em rota pública, na busca de equipes nem na de alunos para convidar.", "Gosto de dados e de trabalho de campo.", maxLength=500)},
                      ["name", "email", "registration_number", "course", "term", "about"])
SC["MyProfileUpdate"] = obj({"about": TXT("Texto aparado; só espaços ou quebras de linha viram vazio.", "Gosto de dados e de trabalho de campo.", maxLength=500)},
                            ["about"], strict=True, desc="Só about é aceito; qualquer outro campo é 400.")
op("get", "/api/me/profile", "authGetMyProfile", "auth", "Consultar o meu perfil de aluno", ["RF19"], ["STUDENT"],
   "Dados do aluno autenticado: nome, e-mail, matrícula, curso, período e apresentação.", ok=ref("MyProfile"))
op("patch", "/api/me/profile", "authUpdateMyProfile", "auth", "Editar a minha apresentação", ["RF19"], ["STUDENT"],
   "Grava o texto de apresentação do aluno autenticado, a qualquer momento.", body=ref("MyProfileUpdate"), ok=ref("MyProfile"),
   rules=["Só about muda; nome, e-mail, matrícula, curso e período são somente leitura.",
          "O texto é aparado; só espaços ou quebras de linha viram vazio. Mais de 500 caracteres ou valor que não seja texto: 400 validation_error.",
          "A liderança das equipes que o aluno pedir para entrar, os colegas de equipe, professores do curso do desafio e a administração leem este texto."])
op("post", "/api/auth/teachers", "authCompleteTeacherProfile", "auth", "Configurar perfil do professor",
   ["RF36.1"], ["TEACHER"], "Cria o perfil de professor (teacher) e os vínculos teacher_course com os cursos informados.",
   authz="Somente o próprio usuário autenticado.",
   body=ref("TeacherProfileCreate"), ok=ref("TeacherProfileCreated"), ok_code="201", ok_desc="Perfil criado.",
   rules=["Todos os cursos devem existir e estar ativos (400 registration_rejected); não há vínculos duplicados.", "Operação transacional.",
          "accepted_terms_version é obrigatória e precisa ser a atual (400 validation_error em accepted_terms_version); o aceite é gravado junto com o perfil (#418).",
          "A escolha é única, no primeiro acesso: os vínculos já nascem ativos e concedem o escopo de avaliação. Depois disso, só o ADMIN altera os cursos (P-04, #68)."],
   conflicts=[("teacher_profile_exists", "O perfil de professor já foi configurado.")], pend=["P-02"])
op("post", "/api/auth/terms-acceptance", "authAcceptTerms", "auth", "Aceitar os Termos de uso e a Política de privacidade",
   ["RF19", "RF36.1"], ["STUDENT", "TEACHER"], "Grava o aceite da versão atual para quem já tem perfil e está com terms_pending verdadeiro (#418). No primeiro acesso, o aceite vai no próprio cadastro.",
   authz="Somente o próprio usuário autenticado, com perfil de aluno ou de professor.",
   body=ref("TermsAcceptanceCreate"), ok_code="204", ok_desc="Aceite registrado.",
   rules=["A versão precisa ser a atual (400 validation_error em accepted_terms_version): recarregue a página.",
          "Repetir o aceite responde 204 e não cria outro registro."])

# ---------- accounts
op("get", "/api/admin/email-domains", "accountsListEmailDomains", "accounts", "Listar domínios institucionais",
   ["RF02"], ["ADMIN"], "Lista os domínios de e-mail institucionais cadastrados.",
   params=["ActiveFilter", "InstitutionalRoleFilter"], ok=arr(ref("EmailDomain")))
op("post", "/api/admin/email-domains", "accountsCreateEmailDomain", "accounts", "Cadastrar domínio institucional",
   ["RF02"], ["ADMIN"], "Cadastra um domínio de e-mail institucional associado a um perfil (STUDENT ou TEACHER).",
   body=ref("EmailDomainCreate"), ok=ref("EmailDomain"), ok_code="201", ok_desc="Domínio criado.",
   rules=["O nome é normalizado para minúsculas e sem espaços; formato de domínio válido é obrigatório.",
          "Unicidade case-insensitive (409 email_domain_taken).",
          "Apenas STUDENT e TEACHER são aceitos."],
   conflicts=[("email_domain_taken", "Já existe um domínio de e-mail cadastrado com este nome.")])
op("patch", "/api/admin/email-domains/{domain_id}", "accountsUpdateEmailDomain", "accounts", "Atualizar domínio institucional",
   ["RF02"], ["ADMIN"], "Edita nome, perfil ou status de ativação de um domínio institucional.",
   params=["DomainId"], body=ref("EmailDomainUpdate"), ok=ref("EmailDomain"), errs=["404"],
   rules=["Aplica as mesmas regras de normalização, formato e unicidade case-insensitive do cadastro."],
   conflicts=[("email_domain_taken", "Já existe um domínio de e-mail cadastrado com este nome.")])
op("post", "/api/auth/external-evaluators", "accountsCreateExternalEvaluator", "accounts", "Cadastrar avaliador externo",
   ["RF11"], ["ADMIN"], "Cria o usuário (role EXTERNAL_REVIEWER, senha com hash) e o perfil external_reviewer.",
   body=ref("ExternalEvaluatorCreate"), ok=ref("ExternalEvaluatorCreated"), ok_code="201", ok_desc="Avaliador criado.",
   rules=["E-mail sem restrição de domínio e único no sistema.", "Criação atômica de users + external_reviewer.", "A senha nunca é retornada.",
          "O vínculo com a edição é feito em POST /api/admin/editions/{edition_id}/evaluators (P-05)."],
   conflicts=[("email_taken", "E-mail já cadastrado.")], pend=["P-05"])

for kind, plural, sch, upd, ptype, rfname, extra_rules in [
    ("aluno", "students", "StudentAdmin", "StudentAdminUpdate", PStudent, "RF53 — Atualizar cadastro de aluno",
     ["registration_number continua única.", "term entre 1 e term_count do curso informado ou atual.", "Preserva vínculos com equipes, projetos, entregas e avaliações.", "Não troca o curso de aluno em equipe ativa de edição não encerrada (400 em details.course_id, #322); o Django admin continua permitindo, para corrigir cadastro errado."]),
    ("professor", "teachers", "TeacherAdmin", "TeacherAdminUpdate", PTeacher, "RF54 — Atualizar cadastro de professor",
     ["Cursos devem existir; o mesmo course_id repetido na lista responde 400 validation_error.", "Inativar um vínculo (active=false) remove o escopo de avaliação naquele curso, preservando o histórico, e tira a marca de coordenador.",
      "No máximo um coordenador por curso: marcar is_coordinator=true tira a marca de quem a tinha; omitido mantém; true com active=false responde 400 validation_error em courses."]),
    ("avaliador externo", "external-evaluators", "ExternalEvaluatorAdmin", "ExternalEvaluatorAdminUpdate", PEval, "RF55 — Atualizar cadastro de avaliador externo",
     ["Preserva avaliações já realizadas.", "Não existe exclusão física de avaliador; usa-se a desativação."]),
]:
    cap = "".join(w.capitalize() for w in plural.split("-"))
    filters = ["Search", "ActiveFilter"] + (["CourseFilter"] if plural != "external-evaluators" else []) + PAGE
    label = {"students": "alunos", "teachers": "professores", "external-evaluators": "avaliadores externos"}[plural]
    op("get", f"/api/admin/{plural}", f"accountsList{cap}", "accounts", f"Listar {label}",
       [rfname.split(" —")[0]], ["ADMIN"], f"Lista paginada de {label} com filtros. search busca por nome, e-mail" + (" ou matrícula." if plural == "students" else "."),
       params=filters, ok=ptype)
    op("get", f"/api/admin/{plural}/{{user_id}}", f"accountsGet{cap[:-1]}", "accounts", f"Consultar {kind}",
       [rfname.split(" —")[0]], ["ADMIN"], f"Retorna os dados de um {kind}.", params=["UserId"], ok=ref(sch), errs=["404"])
    op("patch", f"/api/admin/{plural}/{{user_id}}", f"accountsUpdate{cap[:-1]}", "accounts", f"Atualizar cadastro de {kind}",
       [rfname.split(" —")[0]], ["ADMIN"], f"{rfname}. Atualiza somente os campos informados, sem criar novo usuário. O e-mail não é editável.",
       params=["UserId"], body=ref(upd), ok=ref(sch), errs=["404"], rules=extra_rules,
       conflicts=[("registration_number_taken", "Matrícula já cadastrada.")] if plural == "students" else ())
    op("patch", f"/api/admin/{plural}/{{user_id}}/status", f"accountsSet{cap[:-1]}Status", "accounts", f"Ativar ou desativar {kind}",
       ["RF56"], ["ADMIN"], "RF56 — Desativar usuário da plataforma. Recebe o status explícito.",
       params=["UserId"], body=ref("UserStatusUpdate"), ok=ref("UserStatus"), errs=["404"],
       rules=["A desativação impede novas autenticações e invalida o acesso de sessões abertas (verificação de active a cada requisição).",
              "Nunca exclui o cadastro nem registros históricos.", "Contas ADMIN não são alteradas por esta rota."])

# ---------- core
op("get", "/api/courses", "coreListCourses", "core", "Listar cursos ativos", ["RF03", "RF19", "RF36.1", "RF45"], [],
   "Lista os cursos ativos para seleção (autocadastro, configuração do professor e filtros públicos).", public=True,
   ok=arr(ref("PublicCourse")))
op("get", "/api/admin/courses", "coreAdminListCourses", "core", "Listar cursos (administração)", ["RF03"], ["ADMIN"],
   "Lista todos os cursos, inclusive inativos.", params=["Search", "ActiveFilter"], ok=arr(ref("Course")))
op("post", "/api/admin/courses", "coreCreateCourse", "core", "Cadastrar curso", ["RF03"], ["ADMIN"], "Cadastra um curso de graduação.",
   body=ref("CourseCreate"), ok=ref("Course"), ok_code="201", ok_desc="Curso criado.",
   rules=["term_count ∈ {8, 10}.", "Nome único."],
   conflicts=[("course_name_taken", "Já existe curso com este nome.")])
op("patch", "/api/admin/courses/{course_id}", "coreUpdateCourse", "core", "Atualizar curso", ["RF03"], ["ADMIN"],
   "Edita dados e status de ativação do curso.", params=["CourseId"], body=ref("CourseUpdate"), ok=ref("Course"), errs=["404"],
   rules=["term_count ∈ {8, 10}. Reduzir term_count abaixo do período de alunos vinculados é recusado (400).",
          "Curso com desafio em edição encerrada não muda de nome (409 course_in_use); active e term_count seguem editáveis. Reenviar o mesmo nome não é alteração (#384)."],
   conflicts=[("course_name_taken", "Já existe curso com este nome."),
              ("course_in_use", "O curso possui vínculos e só pode ser inativado.")])
op("delete", "/api/admin/courses/{course_id}", "coreDeleteCourse", "core", "Excluir curso sem vínculos", ["RF03"], ["ADMIN"],
   "Exclui fisicamente um curso apenas quando não há alunos, professores, desafios ou projetos vinculados em nenhuma edição.",
   params=["CourseId"], ok_code="204", ok_desc="Curso excluído.", errs=["404"],
   conflicts=[("course_in_use", "O curso possui vínculos e só pode ser inativado.")])
op("get", "/api/sdgs", "coreListSdgs", "core", "Listar ODS ativas", ["RF04", "RF45"], [], "Lista o catálogo de ODS ativas.", public=True,
   ok=arr(ref("PublicSdg")))
op("get", "/api/admin/sdgs", "coreAdminListSdgs", "core", "Listar ODS (administração)", ["RF04"], ["ADMIN"], "Lista o catálogo completo de ODS.",
   params=["ActiveFilter"], ok=arr(ref("Sdg")))
op("post", "/api/admin/sdgs", "coreCreateSdg", "core", "Cadastrar ODS", ["RF04"], ["ADMIN"], "Cadastra uma ODS no catálogo.",
   body=ref("SdgCreate"), ok=ref("Sdg"), ok_code="201", ok_desc="ODS criada.", rules=["number entre 1 e 17 e único."],
   conflicts=[("sdg_number_taken", "Já existe ODS com este número.")])
op("patch", "/api/admin/sdgs/{sdg_id}", "coreUpdateSdg", "core", "Atualizar ODS", ["RF04"], ["ADMIN"],
   "Edita título, descrição, ícone e status da ODS.", params=["SdgId"], body=ref("SdgUpdate"), ok=ref("Sdg"), errs=["404"],
   rules=["ODS habilitada em edição encerrada ou vinculada a desafio de edição encerrada não muda título, descrição nem ícone (409 sdg_in_use); active segue editável. Reenviar o mesmo valor não é alteração (#384)."],
   conflicts=[("sdg_in_use", "A ODS está em uso e só pode ser inativada.")])
op("delete", "/api/admin/sdgs/{sdg_id}", "coreDeleteSdg", "core", "Excluir ODS sem uso", ["RF04"], ["ADMIN"],
   "Exclui a ODS somente se não estiver habilitada em edição nem vinculada a desafio.", params=["SdgId"], ok_code="204", ok_desc="ODS excluída.",
   errs=["404"], conflicts=[("sdg_in_use", "A ODS está em uso e só pode ser inativada.")])

# ---------- editions
CLOSED = ("edition_closed", "A edição está encerrada e não pode ser alterada.")
FROZEN = ("edition_published", "A configuração está congelada após a publicação do edital.")
op("get", "/api/admin/editions", "editionsList", "editions", "Listar edições", ["RF47"], ["ADMIN"], "Lista as edições e suas situações.", ok=arr(ref("Edition")))
op("post", "/api/admin/editions", "editionsCreate", "editions", "Cadastrar edição", ["RF47", "RF06", "RF48", "RF49"], ["ADMIN"],
   "Cria a edição com status SETUP e pré-carrega critérios padrão (Quadro 1), categorias padrão (Art. 2) e limites 3–5, todos editáveis.",
   body=ref("EditionCreate"), ok=ref("Edition"), ok_code="201", ok_desc="Edição criada.",
   rules=["(year, semester) único.", "semester ∈ {1, 2}."], conflicts=[("edition_exists", "Já existe edição para este ano e semestre.")], pend=["P-18"])
op("get", "/api/admin/editions/{edition_id}", "editionsGet", "editions", "Consultar edição", ["RF47"], ["ADMIN"], "Retorna a edição.",
   params=["EditionId"], ok=ref("Edition"), errs=["404"])
op("patch", "/api/admin/editions/{edition_id}", "editionsUpdate", "editions", "Atualizar edição e limites de equipe", ["RF47", "RF48"], ["ADMIN"],
   "Atualiza o nome e os limites mínimo e máximo de integrantes.", params=["EditionId"], body=ref("EditionUpdate"), ok=ref("Edition"), errs=["404"],
   rules=["min_members ≥ 1 e ≤ max_members.", "Limites não podem ser alterados após a publicação (RF48).", "Nenhum dado é alterável após o encerramento."],
   conflicts=[FROZEN, CLOSED])
op("delete", "/api/admin/editions/{edition_id}", "editionsDelete", "editions", "Excluir edição em configuração", ["RF47"], ["ADMIN"],
   "Exclui a edição e a configuração dela (ODS, categorias, critérios, desafios, etapas, formulário da final e avaliadores vinculados).",
   params=["EditionId"], ok_code="204", ok_desc="Edição excluída.", errs=["404"],
   rules=["Somente edições em configuração (SETUP).", "Edição com equipes, projetos ou resultados não é excluída."],
   conflicts=[("edition_not_in_setup", "Somente edições em configuração podem ser excluídas."),
              ("edition_in_use", "A edição tem equipes, projetos ou resultados e não pode ser excluída.")], pend=["P-16"])
op("post", "/api/admin/editions/{edition_id}/publish", "editionsPublish", "editions", "Publicar edital da edição", ["RF09"], ["ADMIN"],
   "Valida as parametrizações obrigatórias, armazena o PDF do edital e muda o status para PUBLISHED.",
   params=["EditionId"], body=ref("EditionPublish"), ct="multipart/form-data", ok=ref("Edition"), errs=["404"],
   rules=["Pré-condições: cursos ativos, ODS habilitadas, desafios, categorias, limites, critérios, etapas pontuadas somando 10,00, critérios vinculados às etapas pontuadas e, em cada curso com desafio, professores ativos suficientes para o min_evaluations das etapas (pendência teachers, #304) e nenhuma outra edição publicada (pendência published_edition, #354: encerre a anterior antes de publicar outra).",
          "Após publicar, congela etapas, pontuação, critérios por etapa e limites de equipe."],
   conflicts=[("edition_not_in_setup", "Somente edições em configuração podem ser publicadas."),
              ("publication_requirements_not_met", "Há parametrizações obrigatórias pendentes; ver details.", PUBLICATION_PENDING)], pend=["P-16", "P-43"],
   more={"503": {"description": "Armazenamento de arquivos indisponível.", "content": {"application/json": {"schema": ref("Error"),
         "example": {"error": {"code": "storage_unavailable", "message": "Armazenamento indisponível.", "details": None}}}}}})
op("get", "/api/admin/editions/{edition_id}/publication-readiness", "editionsPublicationReadiness", "editions", "Consultar prontidão para publicar", ["RF09"], ["ADMIN"],
   "Devolve o que falta configurar antes de publicar o edital, sem publicar. Mesmas regras e mesmas chaves do details do 409 de POST .../publish.",
   params=["EditionId"], ok=ref("PublicationReadiness"), errs=["404"],
   rules=["Somente edições em configuração (SETUP)."],
   conflicts=[("edition_not_in_setup", "Somente edições em configuração podem ser publicadas.")])
op("post", "/api/admin/editions/{edition_id}/close", "editionsClose", "editions", "Encerrar edição", ["RF47"], ["ADMIN"],
   "Encerra a edição de forma irreversível.", params=["EditionId"], body=ref("EditionClose"), ok=ref("Edition"), errs=["404"],
   rules=["Bloqueia novas entregas, avaliações e alterações (inclusive do ADMIN), exceto emissão de certificados.", "O acesso dos avaliadores externos expira."],
   conflicts=[("edition_not_published", "Somente edições publicadas podem ser encerradas."), ("edition_already_closed", "A edição já está encerrada.")],
   pend=["P-16", "P-45"])
op("get", "/api/admin/editions/{edition_id}/sdgs", "editionsListSdgs", "editions", "Listar ODS habilitadas na edição", ["RF04"], ["ADMIN"],
   "Lista as ODS habilitadas.", params=["EditionId"], ok=arr(ref("Sdg")), errs=["404"])
op("put", "/api/admin/editions/{edition_id}/sdgs", "editionsSetSdgs", "editions", "Definir ODS habilitadas na edição", ["RF04"], ["ADMIN"],
   "Substitui o conjunto de ODS habilitadas.", params=["EditionId"], body=ref("EditionSdgsUpdate"), ok=arr(ref("Sdg")), errs=["404"],
   rules=["Somente ODS ativas podem ser incluídas; as já habilitadas permanecem mesmo se inativadas no catálogo.", "Uma ODS usada por desafio da edição não pode ser removida."],
   conflicts=[("sdg_in_use", "A ODS está vinculada a desafios da edição."), CLOSED])
op("get", "/api/admin/editions/{edition_id}/challenges", "editionsListChallenges", "editions", "Listar desafios da edição", ["RF05"], ["ADMIN"],
   "Lista os desafios da edição.", params=["EditionId", "CourseFilter", "SdgFilter", "ActiveFilter"], ok=arr(ref("Challenge")), errs=["404"])
op("post", "/api/admin/editions/{edition_id}/challenges", "editionsCreateChallenge", "editions", "Cadastrar desafio", ["RF05"], ["ADMIN"],
   "Cadastra um desafio vinculado a exatamente um curso e uma ODS.", params=["EditionId"], body=ref("ChallengeCreate"), ok=ref("Challenge"),
   ok_code="201", ok_desc="Desafio criado.", errs=["404"],
   rules=["Curso ativo; ODS ativa e habilitada na edição (400 caso contrário).", "Permite vários desafios para o mesmo par curso/ODS.",
          "Em edição publicada, desafio ativo exige professores ativos no curso em número ≥ ao min_evaluations das etapas (400 em details.course_id, #317)."], conflicts=[CLOSED])
op("patch", "/api/admin/challenges/{challenge_id}", "editionsUpdateChallenge", "editions", "Atualizar desafio", ["RF05"], ["ADMIN"],
   "Edita dados e status do desafio.", params=["ChallengeId"], body=ref("ChallengeUpdate"), ok=ref("Challenge"), errs=["404"],
   rules=["Mesmas validações do cadastro.", "A exigência de professores só se aplica ao trocar o curso ou reativar o desafio; editar a descrição não é barrado (#317)."], conflicts=[CLOSED])
op("get", "/api/admin/editions/{edition_id}/categories", "editionsListCategories", "editions", "Listar categorias da edição", ["RF49"], ["ADMIN"],
   "Lista as categorias.", params=["EditionId"], ok=arr(ref("Category")), errs=["404"])
op("post", "/api/admin/editions/{edition_id}/categories", "editionsCreateCategory", "editions", "Cadastrar categoria", ["RF49"], ["ADMIN"],
   "Cadastra categoria da edição.", params=["EditionId"], body=ref("CategoryCreate"), ok=ref("Category"), ok_code="201", ok_desc="Categoria criada.",
   errs=["404"], conflicts=[("category_name_taken", "Já existe categoria com este nome na edição."), CLOSED])
op("patch", "/api/admin/categories/{category_id}", "editionsUpdateCategory", "editions", "Atualizar categoria", ["RF49"], ["ADMIN"],
   "Edita ou desativa a categoria.", params=["CategoryId"], body=ref("CategoryUpdate"), ok=ref("Category"), errs=["404"],
   conflicts=[("category_name_taken", "Já existe categoria com este nome na edição."), CLOSED])
op("delete", "/api/admin/categories/{category_id}", "editionsDeleteCategory", "editions", "Excluir categoria sem uso", ["RF49"], ["ADMIN"],
   "Exclui categoria não utilizada por projetos.", params=["CategoryId"], ok_code="204", ok_desc="Categoria excluída.", errs=["404"],
   conflicts=[("category_in_use", "A categoria é usada por projetos e só pode ser desativada."), CLOSED])
op("get", "/api/admin/editions/{edition_id}/criteria", "editionsListCriteria", "editions", "Listar critérios de avaliação", ["RF06"], ["ADMIN"],
   "Lista critérios e rubricas da edição.", params=["EditionId"], ok=arr(ref("Criterion")), errs=["404"])
op("post", "/api/admin/editions/{edition_id}/criteria", "editionsCreateCriterion", "editions", "Cadastrar critério", ["RF06"], ["ADMIN"],
   "Cadastra critério adicional.", params=["EditionId"], body=ref("CriterionCreate"), ok=ref("Criterion"), ok_code="201", ok_desc="Critério criado.",
   errs=["404"], rules=["Nome único na edição.", "tiebreak_order único na edição quando informado."],
   conflicts=[("criterion_name_taken", "Já existe critério com este nome."), ("tiebreak_order_taken", "Já existe critério nesta posição de desempate."), CLOSED])
op("patch", "/api/admin/criteria/{criterion_id}", "editionsUpdateCriterion", "editions", "Atualizar critério", ["RF06"], ["ADMIN"],
   "Edita nome, descrição/faixas e posição de desempate.", params=["CriterionId"], body=ref("CriterionUpdate"), ok=ref("Criterion"), errs=["404"],
   rules=["Bloqueado enquanto houver avaliações em etapa que use o critério."],
   conflicts=[("criterion_in_use_by_evaluations", "Há avaliações iniciadas em etapa que usa o critério."),
              ("criterion_name_taken", "Já existe critério com este nome."), ("tiebreak_order_taken", "Já existe critério nesta posição de desempate."), CLOSED])
op("delete", "/api/admin/criteria/{criterion_id}", "editionsDeleteCriterion", "editions", "Excluir critério sem vínculo com etapa", ["RF06"], ["ADMIN"],
   "Exclui critério não vinculado a nenhuma etapa.", params=["CriterionId"], ok_code="204", ok_desc="Critério excluído.", errs=["404"],
   conflicts=[("criterion_linked_to_stage", "O critério está vinculado a uma etapa."), CLOSED])
op("get", "/api/admin/editions/{edition_id}/tiebreak", "editionsGetTiebreak", "editions", "Consultar o desempate", ["RF06", "RF15"], ["ADMIN"],
   "Critérios da edição com a ordem de desempate e o histórico das mudanças.", params=["EditionId"], ok=ref("Tiebreak"), errs=["404"])
op("put", "/api/admin/editions/{edition_id}/tiebreak", "editionsSetTiebreak", "editions", "Definir o desempate", ["RF06", "RF15"], ["ADMIN"],
   "Substitui a ordem inteira do desempate.", params=["EditionId"], body=ref("TiebreakWrite"), ok=ref("TiebreakResult"), errs=["404"],
   rules=["Vale com a edição publicada e com avaliações existentes, até a homologação do resultado.",
          "Critério fora da lista fica sem ordem. Id repetido ou de outra edição: 400 validation_error em criterion_ids.",
          "Ranking já calculado (e o pódio, se calculado) é refeito; os finalistas escolhidos não mudam.",
          "Cada mudança grava quem, quando, a ordem anterior e a nova; salvar a mesma ordem não grava nada.",
          "O regulamento (Art. 24) define o Critério 1 e depois o Critério 4."],
   conflicts=[("results_already_approved", "O resultado da edição já foi homologado."), CLOSED])
op("get", "/api/admin/editions/{edition_id}/stages", "editionsListStages", "editions", "Listar etapas da edição", ["RF07"], ["ADMIN"],
   "Lista o cronograma com campos de entrega.", params=["EditionId"], ok=arr(ref("Stage")), errs=["404"])
op("post", "/api/admin/editions/{edition_id}/stages", "editionsCreateStage", "editions", "Cadastrar etapa", ["RF07"], ["ADMIN"],
   "Cadastra etapa e seus campos de entrega.", params=["EditionId"], body=ref("StageCreate"), ok=ref("Stage"), ok_code="201", ok_desc="Etapa criada.",
   errs=["404"],
   rules=["ends_at > starts_at; order única na edição; min_evaluations ≥ 1.", "max_score obrigatório e > 0 quando scored; nulo quando não pontuada.", "evaluation_ends_at obrigatório e posterior a ends_at quando scored (P-19).",
          "A soma de 10,00 pontos é exigida na publicação (RF09), não a cada gravação.", "max_size_mb > 0; formats e max_size_mb apenas para FILE (CANVAS e SWOT não usam).",
          "Etapa FINAL não compõe a nota acadêmica (P-20)."],
   conflicts=[("stage_position_taken", "Já existe etapa nesta posição."), FROZEN, CLOSED], pend=["P-19", "P-20", "P-47"])
op("get", "/api/admin/stages/{stage_id}", "editionsGetStage", "editions", "Consultar etapa", ["RF07"], ["ADMIN"], "Retorna a etapa.",
   params=["StageId"], ok=ref("Stage"), errs=["404"])
op("patch", "/api/admin/stages/{stage_id}", "editionsUpdateStage", "editions", "Atualizar etapa", ["RF07"], ["ADMIN"],
   "Atualiza a etapa e, opcionalmente, substitui seus campos de entrega.", params=["StageId"], body=ref("StageUpdate"), ok=ref("Stage"), errs=["404"],
   rules=["Mesmas validações do cadastro.", "Congelada após a publicação; o prazo é adiado por POST /api/admin/stages/{stage_id}/deadline-extensions e a prorrogação individual é escopo do RF14 (P-21)."],
   conflicts=[("stage_position_taken", "Já existe etapa nesta posição."), FROZEN, CLOSED], pend=["P-21"])
op("put", "/api/admin/stages/{stage_id}/videos", "editionsSetStageVideos", "editions", "Definir os vídeos de orientação da etapa", ["RF07"], ["ADMIN"],
   "Substitui a lista de vídeos de orientação que o aluno vê na etapa.", params=["StageId"], body=ref("StageVideosUpdate"), ok=ref("Stage"), errs=["404"],
   rules=["Vale em edição em configuração ou publicada; encerrada recusa (409 edition_closed).",
          "Até 10 vídeos; título obrigatório (150) e link http ou https (500).",
          "A lista enviada substitui a anterior; [] remove todos. O PATCH da etapa não altera nem aceita videos."],
   conflicts=[CLOSED])
op("get", "/api/admin/stages/{stage_id}/deadline-extensions", "editionsListStageDeadlineExtensions", "editions", "Histórico de adiamentos da etapa", ["RF14", "RF16"], ["ADMIN"],
   "Lista os adiamentos de prazo da etapa, do mais antigo para o mais novo.",
   params=["StageId"], ok=arr(ref("StageDeadlineExtension")), errs=["404"],
   rules=["Etapa sem adiamento devolve lista vazia."])
op("post", "/api/admin/stages/{stage_id}/deadline-extensions", "editionsExtendStageDeadline", "editions", "Adiar o prazo de uma etapa publicada", ["RF07", "RF14"], ["ADMIN"],
   "Adia o prazo da etapa para todas as equipes, antes de ele vencer, e grava o adiamento no histórico.",
   params=["StageId"], body=ref("StageDeadlineExtensionWrite"), ok=ref("StageDeadlineExtension"), ok_code="201", ok_desc="Prazo adiado.", errs=["404"],
   rules=["Só edição publicada (409 edition_not_published; em configuração use o PATCH da etapa).",
          "Só enquanto o fim das entregas atual não venceu (409 stage_deadline_closed).",
          "Só adia: ends_at e evaluation_ends_at precisam ser depois dos atuais (400 validation_error).",
          "O fim da avaliação, novo ou atual, precisa ser depois do novo fim das entregas (400 em details.evaluation_ends_at); etapa não pontuada não recebe evaluation_ends_at.",
          "Justificativa obrigatória. Pode haver mais de um adiamento por etapa.",
          "A equipe que já tem prorrogação na etapa não recebe outra, mesmo que o adiamento a ultrapasse.",
          "O administrador (granted_by) e a data (granted_at) vêm da sessão e do servidor, nunca do corpo."],
   conflicts=[("edition_not_published", "Somente edições publicadas têm o prazo adiado por esta rota."), CLOSED,
              ("stage_deadline_closed", "O prazo da etapa já venceu e não pode ser adiado.")])
op("get", "/api/admin/stages/{stage_id}/criteria", "editionsListStageCriteria", "editions", "Listar critérios da etapa", ["RF08"], ["ADMIN"],
   "Lista a matriz de avaliação da etapa.", params=["StageId"], ok=arr(ref("StageCriterion")), errs=["404"])
op("put", "/api/admin/stages/{stage_id}/criteria", "editionsSetStageCriteria", "editions", "Definir critérios e pontuações da etapa", ["RF08"], ["ADMIN"],
   "Substitui os critérios vinculados à etapa pontuada e suas pontuações máximas.", params=["StageId"], body=ref("StageCriteriaUpdate"),
   ok=arr(ref("StageCriterion")), errs=["404"],
   rules=["Somente etapas pontuadas.", "max_score > 0.", "Cada critério vale 10 por padrão e funciona como peso; a soma dos critérios não precisa igualar o max_score da etapa (D-02).",
          "Critério e etapa da mesma edição."], conflicts=[FROZEN, CLOSED])
op("get", "/api/admin/editions/{edition_id}/final-form", "editionsGetFinalForm", "editions", "Consultar formulário da etapa final", ["RF12"], ["ADMIN"],
   "Retorna o formulário de avaliação dos avaliadores externos.", params=["EditionId"], ok=ref("FinalForm"), errs=["404"])
op("put", "/api/admin/editions/{edition_id}/final-form", "editionsSaveFinalForm", "editions", "Estruturar formulário da etapa final", ["RF12"], ["ADMIN"],
   "Cria ou substitui título e perguntas do formulário único da edição.", params=["EditionId"], body=ref("FinalFormWrite"), ok=ref("FinalForm"), errs=["404"],
   rules=["order única no formulário.", "SCORE exige max_score > 0; CONCEPT e TEXT exigem max_score nulo.", "Proibido alterar formulário publicado que já tenha respostas."],
   conflicts=[("final_form_has_answers", "O formulário já possui respostas."), CLOSED])
op("post", "/api/admin/editions/{edition_id}/final-form/publish", "editionsPublishFinalForm", "editions", "Publicar formulário da etapa final", ["RF12"], ["ADMIN"],
   "Publica o formulário, liberando a etapa final para lançamentos.", params=["EditionId"], ok=ref("FinalForm"), errs=["404"],
   conflicts=[("final_form_empty", "O formulário não possui perguntas."), ("final_form_already_published", "O formulário já está publicado."), CLOSED])

# ---------- evaluations: vínculo de avaliadores (RF11)
op("get", "/api/admin/editions/{edition_id}/evaluators", "evaluationsListEditionEvaluators", "evaluations", "Listar avaliadores externos da edição",
   ["RF11"], ["ADMIN"], "Lista os avaliadores vinculados e suas abrangências.", params=["EditionId"], ok=arr(ref("EditionEvaluator")), errs=["404"])
op("post", "/api/admin/editions/{edition_id}/evaluators", "evaluationsLinkEditionEvaluator", "evaluations", "Vincular avaliador externo à edição",
   ["RF11"], ["ADMIN"], "Vincula um avaliador externo à edição com abrangência em todos os cursos (course_id nulo) ou em um curso.",
   params=["EditionId"], body=ref("EditionEvaluatorCreate"), ok=ref("EditionEvaluator"), ok_code="201", ok_desc="Vínculo criado.", errs=["404"],
   rules=["Uma única abrangência por avaliador em cada edição.", "A permissão expira com o encerramento da edição."],
   conflicts=[("evaluator_already_linked", "O avaliador já está vinculado a esta edição."), CLOSED], pend=["P-05"])
op("patch", "/api/admin/editions/{edition_id}/evaluators/{evaluator_id}", "evaluationsUpdateEditionEvaluator", "evaluations",
   "Alterar abrangência do avaliador na edição", ["RF11", "RF55"], ["ADMIN"], "Altera a abrangência (curso) do avaliador na edição.",
   params=["EditionId", "EvaluatorId"], body=ref("EditionEvaluatorUpdate"), ok=ref("EditionEvaluator"), errs=["404"], conflicts=[CLOSED])

# ---------- public
op("get", "/api/public/editions/current", "publicGetCurrentEdition", "public", "Informações gerais da edição vigente", ["RF44"], [],
   "Cronograma com status de cada fase, edital, ODS habilitadas e desafios da edição vigente.", public=True, ok=ref("PublicEdition"), errs=["404"],
   rules=[EV, "phase_status é derivado das datas da etapa.", "Notícias e canal de dúvidas não estão modelados (P-35)."], pend=["P-35", "P-41"])
op("get", "/api/public/editions", "publicListClosedEditions", "public", "Listar edições encerradas", ["RF35", "RF46"], [],
   "Lista as edições encerradas para consulta do acervo.", public=True, ok=arr(ref("PublicEditionListItem")))
op("get", "/api/public/projects", "publicListProjects", "public", "Vitrine e acervo de projetos", ["RF34", "RF35", "RF45", "RF46"], [],
   "Lista a identidade pública dos projetos da edição informada (padrão: edição vigente).", public=True,
   params=["EditionFilter", "CourseFilter", "SdgFilter", "CategoryFilter", "Search"] + PAGE, ok=PPublicProject,
   rules=["Exclui equipes desclassificadas e desfeitas (#474).", "Nunca retorna entregas, notas, feedbacks ou observações.",
          "Para edições encerradas, retorna apenas projetos considerados públicos (P-28)."], pend=["P-28"])
op("get", "/api/public/projects/{project_id}", "publicGetProject", "public", "Detalhe público do projeto", ["RF34", "RF45"], [],
   "Retorna a identidade pública de um projeto e os dados descritivos dele. O e-mail da orientação nunca sai.",
   public=True, params=["ProjectId"], ok=ref("PublicProjectDetail"), errs=["404"],
   rules=["Projeto de equipe desclassificada ou desfeita retorna 404 (#474)."])
op("get", "/api/public/editions/{edition_id}/regulation/{token}", "publicDownloadRegulation", "public", "Baixar o edital da edição", ["RF09"], [],
   "Devolve o PDF do edital publicado. É o endereço do regulation_url da edição.", public=True, params=["EditionId", "RegulationToken"],
   ok=None, ok_desc="PDF do edital.", errs=["404"],
   more={"200": {"description": "PDF do edital, como anexo (`Content-Disposition: attachment; filename=edital.pdf`, `X-Content-Type-Options: nosniff`).",
                 "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}},
         "503": {"description": "Armazenamento do edital indisponível.",
                 "content": {"application/json": {"schema": ref("Error"),
                 "example": {"error": {"code": "storage_unavailable", "message": "Armazenamento indisponível.", "details": None}}}}}},
   rules=["Somente edições PUBLISHED ou CLOSED; o caminho precisa ser o do regulation_url da edição (404 nos demais casos).",
          "O arquivo fica em armazenamento próprio; a URL não expõe o caminho do disco (P-43)."], pend=["P-43"])
op("get", "/api/public/editions/{edition_id}/winners", "publicListWinners", "public", "Galeria de vencedores da edição", ["RF35", "RF46"], [],
   "Pódio (1º a 3º) por categoria, na edição inteira, de uma edição encerrada e homologada (D-01). Ordenado por categoria e colocação.", public=True, params=["EditionId"], ok=arr(ref("Winner")),
   errs=["404"], rules=["Somente edições CLOSED com resultados homologados."], pend=["P-28", "P-30"])

# ---------- teams
LEADER = "O usuário deve ser o LEADER ativo da equipe."
FORM_CLOSED = ("formation_closed", "O prazo de formação de equipes está encerrado.")
TEAM_FULL = ("team_full", "A equipe atingiu o limite máximo de integrantes.")
IN_TEAM = ("student_already_in_team", "O aluno já participa de uma equipe nesta edição.")
INVITABLE_RATE = "Até 30 buscas por minuto por usuário, somando as duas buscas de alunos para convidar (teamsListInvitableStudents e teamsListMyInvitableStudents); acima disso, 429 throttled até o minuto zerar (#399)."
op("get", "/api/me/dashboard", "teamsGetStudentDashboard", "teams", "Painel do acadêmico", ["RF20", "RF51"], ["STUDENT"],
   "Informações da participação do aluno na edição vigente: equipe, projeto, cronograma, status das entregas, notas e pendências.",
   authz="Somente os dados do próprio aluno.", ok=ref("StudentDashboard"),
   rules=[EV, "incomplete_requirements reflete a verificação de fim de formação (RF51).", "Notas seguem as regras de exibição do RF32."],
   pend=["P-23", "P-27", "P-41"])
op("post", "/api/teams", "teamsCreate", "teams", "Criar equipe", ["RF21"], ["STUDENT"],
   "Cria uma equipe na edição vigente; o criador vira LEADER e o sistema gera o código da equipe.",
   body=ref("TeamCreate"), ok=ref("Team"), ok_code="201", ok_desc="Equipe criada.",
   rules=[EV, "Somente durante o prazo da etapa FORMATION.", "O aluno não pode estar em outra equipe ativa na edição.", "Nome único na edição (equipe desfeita libera o nome).",
          "A equipe não nasce só com o líder: o corpo traz de min_members - 1 a max_members - 1 convites (nunca menos de 1); fora disso, 400 team_invitations_required.",
          "Equipe e convites são criados na mesma transação; um convite recusado por regra (aluno já em equipe, sem cadastro confirmado) desfaz a criação."],
   conflicts=[FORM_CLOSED, IN_TEAM, ("team_name_taken", "Já existe equipe com este nome na edição."), ("no_current_edition", "Não há edição vigente.")],
   pend=["P-41"])
op("get", "/api/teams", "teamsListAvailable", "teams", "Consultar equipes com vagas", ["RF24"], ["STUDENT"],
   "Lista equipes ativas da edição vigente com vagas disponíveis.", params=["Search"] + PAGE, ok=PTeamListing,
   rules=[EV, "search procura parte do nome ou do código da equipe, sem diferenciar maiúsculas.",
          "Equipe sem vaga não aparece, nem na busca pelo código."])
op("get", "/api/teams/{team_id}", "teamsGet", "teams", "Consultar equipe", ["RF13", "RF20"], ["STUDENT", "TEACHER", "ADMIN"],
   "Retorna a equipe com integrantes ativos e situação.", params=["TeamId"], ok=ref("Team"), errs=["404"],
   authz="STUDENT: integrante ativo. TEACHER: vínculo ativo com o curso do desafio do projeto da equipe. ADMIN: qualquer equipe. Sem acesso retorna 404.")
op("patch", "/api/teams/{team_id}", "teamsUpdate", "teams", "Editar o nome e os cursos procurados da equipe", ["RF21"], ["STUDENT"],
   "Altera o nome e os cursos procurados da equipe durante a formação (Art. 15 § 1º: até o prazo, só o líder atualiza a inscrição).",
   params=["TeamId"], body=ref("TeamUpdate"), ok=ref("Team"), errs=["404"], authz=LEADER + " Erro 403: not_team_leader.",
   rules=["Somente durante o prazo da etapa FORMATION.", "Nome único na edição (equipe desfeita libera o nome); de 1 a 150 caracteres, sem espaços nas pontas.",
          "Equipe desclassificada não edita.",
          "wanted_course_ids: omitido mantém os cursos; [] limpa; id repetido conta uma vez; id inexistente é 400 validation_error em wanted_course_ids. Só informativo: não bloqueia pedido de outro curso."],
   conflicts=[FORM_CLOSED, ("team_name_taken", "Já existe equipe com este nome na edição."), ("team_disqualified", "A equipe está desclassificada.")])
op("post", "/api/teams/{team_id}/invitations", "teamsCreateInvitation", "teams", "Enviar convite", ["RF22"], ["STUDENT"],
   "Convida um aluno (por identificador ou e-mail institucional).", params=["TeamId"], body=ref("InvitationCreate"),
   req_ex={"student_id": 42}, ok=ref("Invitation"), ok_code="201", ok_desc="Convite enviado.", errs=["404"],
   authz=LEADER,
   rules=["Somente durante a formação.", "Total de integrantes atual < max_members.", "Convidado não pode estar em outra equipe da edição.",
          "Por e-mail, o aluno precisa estar cadastrado, ativo e com e-mail confirmado; senão, 404.",
          "Não pode haver convite PENDING para o mesmo aluno/e-mail e equipe.", "Gera notificação TEAM ao convidado quando ele já possui usuário (P-13)."],
   conflicts=[FORM_CLOSED, TEAM_FULL, IN_TEAM, ("invitation_pending_exists", "Já existe convite pendente para este aluno.")], pend=["P-13"])
op("get", "/api/teams/{team_id}/invitable-students", "teamsListInvitableStudents", "teams", "Buscar alunos para convidar", ["RF22"], ["STUDENT"],
   "Lista os alunos que a equipe pode convidar, para o popup de convite; o convite vai com o id como student_id.",
   params=["TeamId", "StudentNameSearch", "Page", "SearchPageSize"], ok=PInvitable, errs=["404", "429"], authz=LEADER + " Erro 403: not_team_leader.",
   rules=["search é obrigatório, com pelo menos 3 caracteres, e busca pelo nome (400 validation_error).",
          "Somente durante a formação, como o convite: a etapa FORMATION aberta ou a janela extra da equipe (409 formation_closed).",
          "Só alunos ativos, com e-mail confirmado e sem equipe ativa na edição da equipe (as regras do convite); quem já tem convite pendente desta equipe fica de fora.",
          "Sem restrição por curso. Ordenado por nome. No máximo 20 por página.",
          INVITABLE_RATE],
   conflicts=[FORM_CLOSED], pend=["P-13"])
op("get", "/api/me/invitable-students", "teamsListMyInvitableStudents", "teams", "Buscar alunos para convidar antes de criar a equipe", ["RF22"], ["STUDENT"],
   "Lista os alunos que o aluno autenticado pode convidar ao criar a equipe, para o popup do criar equipe; os convites vão com o id como student_id em TeamCreate.invitations (#399).",
   params=["StudentNameSearch", "Page", "SearchPageSize"], ok=PInvitable, errs=["429"], authz="Aluno sem equipe ativa na edição vigente.",
   rules=["search é obrigatório, com pelo menos 3 caracteres, e busca pelo nome (400 validation_error).",
          "Somente durante o prazo da etapa FORMATION, como o criar equipe (409 formation_closed).",
          "Escopo: a edição vigente (publicada). Mesmas regras de teamsListInvitableStudents: alunos ativos, com e-mail confirmado e sem equipe ativa na edição; o próprio aluno fica de fora.",
          "Sem restrição por curso. Ordenado por nome. No máximo 20 por página.",
          INVITABLE_RATE],
   conflicts=[("no_current_edition", "Não há edição vigente."), FORM_CLOSED, ("student_already_in_team", "Você já participa de uma equipe ativa nesta edição.")])
op("get", "/api/teams/{team_id}/invitations", "teamsListInvitations", "teams", "Listar convites enviados pela equipe", ["RF22"], ["STUDENT"],
   "Lista os convites da equipe.", params=["TeamId", "InvitationStatusFilter"], ok=arr(ref("Invitation")), errs=["404"], authz=LEADER)
op("get", "/api/me/invitations", "teamsListMyInvitations", "teams", "Listar convites recebidos", ["RF23"], ["STUDENT"],
   "Lista os convites recebidos pelo aluno autenticado.", params=["InvitationStatusFilter"], ok=arr(ref("Invitation")),
   authz="Somente convites do próprio aluno.")
op("post", "/api/invitations/{invitation_id}/respond", "teamsRespondInvitation", "teams", "Aceitar ou recusar convite", ["RF23"], ["STUDENT"],
   "Registra a resposta ao convite.", params=["InvitationId"], body=ref("InvitationResponse"), ok=ref("Invitation"), errs=["404"],
   authz="Somente o aluno convidado.",
   rules=["Somente durante a formação e para convites PENDING.", "Ao aceitar, o aluno entra como MEMBER se houver vaga e se não estiver em outra equipe.",
          "Notifica o LEADER (TEAM).", "Convites pendentes são cancelados automaticamente ao fim da formação."],
   conflicts=[FORM_CLOSED, TEAM_FULL, IN_TEAM, ("invitation_not_pending", "O convite não está pendente.")])
op("post", "/api/teams/{team_id}/join-requests", "teamsCreateJoinRequest", "teams", "Solicitar entrada em equipe", ["RF24"], ["STUDENT"],
   "Registra solicitação de entrada.", params=["TeamId"], body=ref("JoinRequestCreate"), body_required=False, ok=ref("JoinRequest"), ok_code="201", ok_desc="Solicitação registrada.", errs=["404"],
   authz="Aluno sem equipe ativa na edição.",
   rules=["Somente durante a formação.", "A equipe deve ter vaga.", "Uma solicitação PENDING por aluno e equipe.", "Notifica o LEADER (TEAM)."],
   conflicts=[FORM_CLOSED, TEAM_FULL, IN_TEAM, ("join_request_pending_exists", "Já existe solicitação pendente para esta equipe.")])
op("get", "/api/me/join-requests", "teamsListMyJoinRequests", "teams", "Listar minhas solicitações de entrada", ["RF24"], ["STUDENT"],
   "Lista as solicitações do aluno autenticado.", params=["RequestStatusFilter"], ok=arr(ref("JoinRequest")), authz="Somente as próprias solicitações.")
op("get", "/api/teams/{team_id}/join-requests", "teamsListJoinRequests", "teams", "Listar solicitações recebidas pela equipe", ["RF25"], ["STUDENT"],
   "Lista as solicitações de entrada da equipe.", params=["TeamId", "RequestStatusFilter"], ok=arr(ref("JoinRequest")), errs=["404"], authz=LEADER)
op("post", "/api/join-requests/{join_request_id}/respond", "teamsRespondJoinRequest", "teams", "Aprovar ou recusar solicitação de entrada", ["RF25"],
   ["STUDENT"], "Registra a decisão do líder.", params=["JoinRequestId"], body=ref("JoinRequestDecision"), ok=ref("JoinRequest"), errs=["404"],
   authz="LEADER ativo da equipe da solicitação.",
   rules=["Somente durante a formação e para solicitações PENDING.", "Na aprovação, o aluno entra como MEMBER se houver vaga.", "Notifica o solicitante (TEAM)."],
   conflicts=[FORM_CLOSED, TEAM_FULL, IN_TEAM, ("join_request_not_pending", "A solicitação não está pendente.")])
op("post", "/api/teams/{team_id}/leave", "teamsLeave", "teams", "Sair da equipe", ["RF26"], ["STUDENT"],
   "Encerra o vínculo do próprio aluno (left_at preenchido, active=false), preservando o histórico.", params=["TeamId"], body=ref("TeamLeave"),
   ok_code="204", ok_desc="Saída registrada.", errs=["404"], authz="Somente o próprio integrante ativo.",
   rules=["Somente durante a formação; depois disso a composição é congelada.", "O LEADER deve transferir a liderança antes (RF27), a não ser que esteja sozinho: aí a saída desfaz a equipe (status DISBANDED) e cancela os convites e as solicitações pendentes, avisando por notificação quem esperava resposta, e o aluno pode entrar em outra equipe.",
          "Se o curso do desafio ficar sem representante, a seleção do desafio deve ser invalidada (P-25).",
          "Se a saída deixa a equipe com algum integrante, mas abaixo do mínimo da edição, a API responde 409 leave_below_minimum até receber confirm true; os demais integrantes são avisados de quantos restaram.",
          "Se a saída ocorre nas últimas 24 horas do prazo de formação e deixa a equipe abaixo do mínimo, a equipe ganha, uma única vez, 48 horas depois do fim do prazo (formation_extended_until) para convidar, receber solicitações e aceitar convites. Durante a janela extra ninguém sai."],
   conflicts=[FORM_CLOSED, ("leader_must_transfer", "Transfira a liderança antes de sair da equipe."),
              ("leave_below_minimum", "A saída deixa a equipe com algum integrante, mas abaixo do mínimo; reenvie com confirm true.")], pend=["P-25"])
op("post", "/api/teams/{team_id}/leadership-transfer", "teamsTransferLeadership", "teams", "Transferir liderança", ["RF27"], ["STUDENT"],
   "Transfere o papel LEADER para outro integrante ativo.", params=["TeamId"], body=ref("LeadershipTransfer"), ok=ref("Team"), errs=["404"],
   authz=LEADER, rules=["O destinatário deve ser integrante ativo da equipe (400 caso contrário).", "Registra a transferência e notifica o novo líder (TEAM)."],
   conflicts=[CLOSED, ("team_disqualified", "A equipe está desclassificada.")])
op("post", "/api/teams/{team_id}/leadership-requests", "teamsCreateLeadershipRequest", "teams", "Solicitar liderança de equipe sem líder", ["RF28"],
   ["STUDENT"], "Registra pedido para assumir a liderança, a ser decidido por professor do curso do desafio.", params=["TeamId"],
   body=ref("LeadershipRequestCreate"), ok=ref("LeadershipRequest"), ok_code="201", ok_desc="Solicitação registrada.", errs=["404"],
   authz="Integrante ativo da equipe.",
   rules=["Somente quando a equipe não possui LEADER ativo.", "No máximo uma solicitação PENDING por equipe.", "Permitida após a formação se a equipe estiver ativa.",
          "A equipe precisa ter desafio escolhido: quem decide é professor do curso do desafio (409 challenge_not_selected, #285).",
          "Notifica quem pode decidir: o coordenador do curso do desafio ou, sem coordenador ativo, os professores do curso."],
   conflicts=[("team_has_leader", "A equipe já possui líder ativo."), ("leadership_request_pending_exists", "Já existe solicitação pendente."),
              ("challenge_not_selected", "A equipe precisa possuir um desafio selecionado para solicitar liderança."), CLOSED],
   pend=["P-24"])
op("get", "/api/teams/{team_id}/leadership-requests", "teamsListLeadershipRequests", "teams", "Listar solicitações de liderança da equipe", ["RF28"],
   ["STUDENT"], "Lista o histórico de solicitações de liderança.", params=["TeamId"], ok=arr(ref("LeadershipRequest")), errs=["404"],
   authz="Integrante ativo da equipe.")
op("get", "/api/teacher/leadership-requests", "teamsListTeacherLeadershipRequests", "teams", "Listar solicitações de liderança dos meus cursos",
   ["RF40"], ["TEACHER"], "Lista solicitações das equipes cujo desafio pertence a cursos com vínculo ativo do professor.",
   params=["RequestStatusFilter"] + PAGE, ok=PLeader, authz="Somente cursos com vínculo ativo em teacher_course.")
op("post", "/api/leadership-requests/{leadership_request_id}/decide", "teamsDecideLeadershipRequest", "teams", "Aprovar ou recusar solicitação de liderança",
   ["RF28", "RF40"], ["TEACHER"], "Registra a decisão do professor; na aprovação o solicitante vira LEADER.",
   params=["LeadershipRequestId"], body=ref("LeadershipDecision"), ok=ref("LeadershipRequest"), errs=["404"],
   authz="Professor com vínculo ativo no curso do desafio do projeto da equipe. Havendo coordenador ativo (vínculo e conta) no curso, só ele (403 not_course_coordinator).",
   rules=["Registra professor, data e hora.", "Recusa mantém a equipe sem líder; nova solicitação pode ser feita depois.", "Notifica o solicitante (TEAM).",
          "Edição encerrada não aceita decisão (409 edition_closed, #466).",
          "Equipe desclassificada ou desfeita (409 team_disqualified) e solicitante que deixou a equipe (409 requester_not_member) não têm pedido decidido (#465)."],
   conflicts=[("leadership_request_not_pending", "A solicitação não está pendente."), ("team_has_leader", "A equipe já possui líder ativo."),
              ("team_disqualified", "A equipe está desclassificada."), ("requester_not_member", "O solicitante não é mais um integrante ativo da equipe."), CLOSED],
   pend=["P-24"])
op("post", "/api/teams/{team_id}/member-notes", "teamsCreateMemberNote", "teams", "Registrar observação sobre integrante", ["RF33"], ["STUDENT"],
   "Registra observação confidencial sobre um integrante.", params=["TeamId"], body=ref("MemberNoteCreate"), ok=ref("MemberNoteCreated"),
   ok_code="201", ok_desc="Observação registrada.", errs=["400", "403", "404"],
   authz="Integrante ativo da equipe, líder ou não (#399). Erro 403: permission_denied.",
   rules=["O integrante observado deve ser ativo na mesma equipe.", "Ninguém registra observação sobre si mesmo (400 validation_error).",
          "O conteúdo não é retornado nem consultável pelos alunos: só professor e admin leem, com o autor (anônimo entre os alunos)."])
op("get", "/api/teams/{team_id}/member-notes", "teamsListMemberNotes", "teams", "Consultar observações sobre integrantes", ["RF39"], ["TEACHER", "ADMIN"],
   "Lista as observações confidenciais registradas pelos integrantes da equipe.", params=["TeamId"], ok=arr(ref("MemberNote")), errs=["404"],
   authz="TEACHER com vínculo ativo no curso do desafio do projeto; ADMIN.")
op("get", "/api/admin/teams", "teamsAdminList", "teams", "Listar equipes (administração)", ["RF13"], ["ADMIN"], "Lista equipes com situação.",
   params=["EditionFilter", "TeamStatusFilter", "Search"] + PAGE, ok=PAdminTeam,
   rules=["search procura parte do nome ou do código da equipe, ou do título do projeto, sem diferenciar maiúsculas."])
op("post", "/api/admin/teams/{team_id}/disqualify", "teamsDisqualify", "teams", "Desclassificar equipe", ["RF13"], ["ADMIN"],
   "Aplica a desclassificação formal com justificativa.", params=["TeamId"], body=ref("TeamDisqualify"), ok=ref("Team"), errs=["404"],
   rules=["A equipe deixa de enviar entregas, fica fora de finalistas, ranking e certificados e some da vitrine pública.",
          "Grava motivo, data (disqualified_at) e responsável (disqualified_by) (P-22).",
          "Notifica os integrantes ativos (TEAM), com o motivo (#399)."],
   conflicts=[("team_already_disqualified", "A equipe já está desclassificada."), CLOSED], pend=["P-22"])

# ---------- projects
op("get", "/api/teams/{team_id}/project/options", "projectsGetOptions", "projects", "Desafios e categorias elegíveis", ["RF29", "RF50"], ["STUDENT"],
   "Lista os desafios ativos dos cursos dos integrantes ativos e as categorias ativas da edição.", params=["TeamId"], ok=ref("ProjectOptions"), errs=["404"],
   authz="Integrante ativo da equipe.")
op("get", "/api/teams/{team_id}/project", "projectsGetTeamProject", "projects", "Consultar projeto da equipe", ["RF30", "RF20"], ["STUDENT", "TEACHER", "ADMIN"],
   "Retorna o projeto da equipe.", params=["TeamId"], ok=ref("Project"), errs=["404"],
   authz="STUDENT: integrante ativo. TEACHER: vínculo ativo com o curso do desafio. ADMIN: qualquer.")
op("put", "/api/teams/{team_id}/project/challenge", "projectsSelectChallenge", "projects", "Escolher o desafio do projeto", ["RF29"], ["STUDENT"],
   "Grava o desafio escolhido pela equipe e cria o projeto se ele ainda não existe. Não altera título, resumo nem categoria.",
   params=["TeamId"], body=ref("ChallengeSelection"), ok=ref("Project"), errs=["404"], authz=LEADER + " Erro 403: not_team_leader.",
   rules=["Somente durante a formação; depois o desafio fica congelado (409 formation_closed).",
          "Desafio ativo da edição e de curso de integrante ativo (400 challenge_not_eligible).",
          "A ODS e o curso do desafio são vinculados automaticamente."],
   conflicts=[FORM_CLOSED])
op("put", "/api/teams/{team_id}/project/category", "projectsSelectCategory", "projects", "Escolher a categoria do projeto", ["RF30", "RF49"], ["STUDENT"],
   "Grava a categoria escolhida pela equipe. Não altera desafio, título, resumo nem objetivo.",
   params=["TeamId"], body=ref("CategorySelection"), ok=ref("Project"), errs=["404"], authz=LEADER + " Erro 403: not_team_leader.",
   rules=["Somente durante a formação; depois a categoria fica congelada (409 formation_closed).",
          "O projeto já existe, criado ao escolher o desafio (409 project_not_found).",
          "Categoria ativa da edição da equipe (400 category_not_available).",
          "Pode trocar de categoria até o fim da formação; não é possível limpá-la."],
   conflicts=[FORM_CLOSED, ("project_not_found", "A equipe ainda não tem projeto. Escolha o desafio primeiro.")])
op("put", "/api/teams/{team_id}/project/details", "projectsSaveProjectDetails", "projects", "Cadastrar ou atualizar os dados do projeto", ["RF30"], ["STUDENT"],
   "Grava título, resumo, objetivo e os dados descritivos do projeto; serve para cadastrar e para atualizar. Exige desafio já escolhido.",
   params=["TeamId"], body=ref("ProjectDetailsWrite"), ok=ref("Project"), errs=["404"], authz=LEADER + " Erro 403: not_team_leader.",
   rules=["Com a formação aberta e, depois dela, até o último prazo de entrega da equipe (com prorrogação), só em edição publicada; antes da formação ou depois desse prazo: 409 project_editing_closed. Desafio e categoria seguem presos à formação.",
          "Equipe desclassificada não edita (409 team_disqualified).",
          "O desafio deve ter sido escolhido antes (409 challenge_not_selected).",
          "Título único na edição, ignorando maiúsculas/minúsculas e espaços extras.",
          "Campo opcional omitido fica em branco.",
          "Enquanto declaration_accepted_at for nulo, exige accept_declaration=true (400 validation_error em accept_declaration, sem gravar nada); grava data, hora e quem marcou.",
          "Com a declaração registrada, accept_declaration é ignorado e o registro não muda, mesmo com outra liderança."],
   conflicts=[("project_editing_closed", "O prazo para editar o projeto está encerrado."), ("team_disqualified", "A equipe está desclassificada."),
              ("challenge_not_selected", "Escolha o desafio antes de cadastrar os dados do projeto."),
              ("project_title_taken", "Já existe projeto com título equivalente nesta edição.")])
op("get", "/api/projects/{project_id}/revisions", "projectsListRevisions", "projects", "Histórico de alterações do projeto", ["RF30"],
   ["STUDENT", "TEACHER", "ADMIN"], "Lista as alterações dos textos do projeto, a mais recente primeiro, sem paginação.",
   params=["ProjectId"], ok=arr(ref("ProjectRevision")), errs=["404"],
   authz="STUDENT: integrante ativo da equipe. TEACHER: vínculo ativo com o curso do desafio. ADMIN: qualquer. Erro 403: project_access_denied.",
   rules=["Cada salvamento que muda algum texto gera um registro; o primeiro cadastro e salvar sem mudança (ou só com espaços nas pontas) não geram.",
          "As alterações não são editadas, apagadas nem aparecem em rota pública."])
op("get", "/api/projects/{project_id}/deliverables", "projectsListDeliverables", "projects", "Consultar entregas do projeto por etapa", ["RF31", "RF38"],
   ["STUDENT", "TEACHER", "ADMIN"], "Retorna, por etapa com campos de entrega, os campos exigidos, o status e o histórico de versões.",
   params=["ProjectId"], ok=arr(ref("StageDeliverable")), errs=["404"],
   authz="STUDENT: integrante ativo da equipe. TEACHER: vínculo ativo com o curso do desafio. ADMIN: qualquer.", pend=["P-27"])
op("post", "/api/projects/{project_id}/stages/{stage_id}/versions", "projectsSubmitDeliverableVersion", "projects", "Enviar ou atualizar entrega da etapa",
   ["RF31"], ["STUDENT"], "Registra nova versão imutável da entrega e gera o comprovante. A confirmação prévia é responsabilidade do frontend.",
   params=["ProjectId", "StageId"], body=ref("DeliverableSubmission"), body_alt={"multipart/form-data": ref("DeliverableSubmissionMultipart")},
   req_ex={"items": [{"field_id": 31, "link": "https://github.com/equipe/projeto"}], "notes": "Correção do relatório."},
   ok=ref("DeliverableVersion"), ok_code="201",
   ok_desc="Versão registrada.", errs=["404"], authz=LEADER,
   more={"503": {"description": "Armazenamento de arquivos indisponível.", "content": {"application/json": {"schema": ref("Error"),
         "example": {"error": {"code": "storage_unavailable", "message": "Armazenamento indisponível.", "details": None}}}}}},
   rules=["Somente dentro do prazo da etapa, incluindo a prorrogação da equipe (409 stage_deadline_closed); antes do início, 409 stage_not_open.",
          "Todos os campos obrigatórios (LINK, FILE, CANVAS, SWOT e TEXT) respondidos, sem repetir, cada item com o tipo do seu campo (400 validation_error).",
          "Texto (campo TEXT, #399): não vazio e de até 5000 caracteres (400 validation_error).",
          "Canvas: um texto não vazio, de até 5000 caracteres, nos seis blocos (o formato antigo, de nove, é recusado). SWOT: de 1 a 20 textos não vazios, de até 5000 caracteres, em cada quadrante. Chave desconhecida ou bloco vazio é 400 validation_error (P-47).",
          "Arquivo: extensão permitida pelos formatos do campo (400 file_format_not_allowed), até o tamanho máximo do campo e do servidor (400 file_too_large), não vazio e com conteúdo que combine com a extensão. Executáveis e scripts nunca entram.",
          "JSON aceita links, canvas, SWOT e texto. Arquivos exigem multipart/form-data: `items` em string JSON, com `file_index` apontando para `files[]`; arquivo sobrando ou índice inexistente é 400.",
          "Os arquivos ficam em armazenamento privado, sem URL pública; o download é por GET /api/deliverable-items/{item_id}/file.",
          "O projeto precisa ter desafio, categoria, título e resumo (400 validation_error; D-06).",
          "Cada envio cria number sequencial; versões anteriores são preservadas.", "Equipe desclassificada ou incompleta não envia (P-23)."],
   conflicts=[("stage_deadline_closed", "O prazo da etapa está encerrado."), ("team_disqualified", "A equipe está desclassificada."),
              ("team_incomplete", "Equipes incompletas não podem realizar entregas."), ("stage_not_open", "A etapa ainda não está aberta."), CLOSED], pend=["P-23", "P-43", "P-47"])
op("get", "/api/deliverable-items/{item_id}/file", "projectsDownloadDeliverableFile", "projects", "Baixar arquivo de um item da entrega", ["RF31"],
   ["STUDENT", "TEACHER", "ADMIN"], "Devolve o arquivo enviado em um item de campo FILE. O armazenamento é privado: este é o único caminho de acesso.",
   params=["ItemId"], ok=None, ok_desc="Conteúdo do arquivo.", errs=["404"],
   more={"200": {"description": "Conteúdo do arquivo, como anexo (`Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`).",
                 "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}},
   authz="STUDENT: integrante ativo da equipe. TEACHER: vínculo ativo com o curso do desafio. ADMIN: qualquer (403 project_access_denied nos demais).",
   rules=["Item inexistente, de link ou com arquivo removido do armazenamento: 404."])
op("get", "/api/deliverable-versions/{version_id}/receipt", "projectsGetReceipt", "projects", "Consultar comprovante de envio", ["RF31"], ["STUDENT", "ADMIN"],
   "Retorna o comprovante digital da versão.", params=["VersionId"], ok=ref("Receipt"), errs=["404"],
   authz="STUDENT: integrante ativo da equipe do projeto. ADMIN: qualquer. TEACHER não consulta.",
   rules=["O comprovante nasce junto com a versão, no envio (RF31); o código de verificação é único e não muda.",
          "Somente leitura: o comprovante e a versão não se alteram depois de criados.",
          "A consulta continua permitida com equipe desclassificada, edição encerrada ou prazo vencido.",
          "file_url é nulo enquanto o PDF do comprovante não for gerado."], pend=["P-43"])

op("get", "/api/admin/teams/{team_id}/deadline-extensions", "projectsListDeadlineExtensions", "projects", "Histórico de prorrogações da equipe", ["RF14", "RF16"], ["ADMIN"],
   "Lista as prorrogações de prazo da equipe, da mais antiga para a mais nova.",
   params=["TeamId"], ok=arr(ref("DeadlineExtension")), errs=["404"],
   rules=["Equipe sem prorrogação, ou sem projeto, devolve lista vazia."])
op("post", "/api/admin/teams/{team_id}/deadline-extensions", "projectsCreateDeadlineExtension", "projects", "Prorrogar o prazo de uma equipe", ["RF14"], ["ADMIN"],
   "Concede à equipe um prazo de entrega maior que o da etapa e grava a prorrogação no histórico, que não pode ser alterado nem excluído.",
   params=["TeamId"], body=ref("DeadlineExtensionWrite"), ok=ref("DeadlineExtension"), ok_code="201", ok_desc="Prorrogação registrada.", errs=["404"],
   rules=["Uma prorrogação por projeto e etapa; a segunda recebe 409 deadline_extension_already_granted.",
          "O novo prazo precisa ser depois do fim da etapa e a etapa, da edição do projeto (400 validation_error).",
          "Justificativa obrigatória.",
          "Vale só para esta equipe; vale o maior entre o prazo da etapa e a prorrogação, para os envios, a avaliação e a nota zero.",
          "Equipe sem projeto, equipe ou etapa inexistente: 404. Edição encerrada não aceita (RN-ADM-33).",
          "O administrador (granted_by) e a data (granted_at) vêm da sessão e do servidor, nunca do corpo."],
   conflicts=[("deadline_extension_already_granted", "A equipe já tem prorrogação de prazo nesta etapa."), CLOSED], pend=["P-46"])

# ---------- evaluations
op("get", "/api/teacher/projects", "evaluationsListTeacherProjects", "evaluations", "Painel de acompanhamento do curso", ["RF37"], ["TEACHER"],
   "Lista os projetos dos cursos com vínculo ativo do professor, com status das entregas e das avaliações.",
   params=["CourseFilter", "StageFilter", "PendingOnly"] + PAGE, ok=PTeacherRow,
   authz="Somente os projetos atribuídos ao professor no sorteio, cujo desafio pertence a curso com vínculo ativo dele.",
   rules=["Antes do sorteio, que acontece depois do fim da formação, a lista vem vazia.",
          "Uma linha por projeto e etapa pontuada de entrega, só de edição publicada.",
          "deliverable_status é derivado (P-27): versão no prazo da equipe = SUBMITTED; sem versão e prazo aberto = NOT_SUBMITTED; sem versão e prazo encerrado = NOT_DELIVERED.",
          "pending_only devolve só entregas SUBMITTED, de equipe ativa, que o professor autenticado ainda não finalizou.",
          "team_status informa a situação da equipe; desclassificada ou desfeita continua na lista completa, mas não pode ser avaliada."],
   pend=["P-27"])
op("get", "/api/projects/{project_id}/stages/{stage_id}/evaluation", "evaluationsGetMyEvaluation", "evaluations", "Formulário e avaliação do professor",
   ["RF38"], ["TEACHER"], "Retorna critérios e pontuações máximas da etapa e a avaliação do professor autenticado, se existir.",
   params=["ProjectId", "StageId"], ok=ref("EvaluationForm"), errs=["404"], authz="Vínculo ativo com o curso do desafio e atribuição ativa no projeto.",
   rules=["Professor sem vínculo com o curso volta 403 teacher_not_in_course; do curso, mas não sorteado para o projeto, 403 teacher_not_assigned.",
          "Etapa sem avaliação do professor (não pontuada ou que não é SUBMISSION) responde 404: não há formulário."])
op("put", "/api/projects/{project_id}/stages/{stage_id}/evaluation", "evaluationsSaveMyEvaluation", "evaluations", "Salvar avaliação da entrega",
   ["RF38"], ["TEACHER"], "Cria ou atualiza a avaliação do professor autenticado (uma por professor, projeto e etapa).",
   params=["ProjectId", "StageId"], body=ref("EvaluationWrite"), ok=ref("Evaluation"), errs=["404"], authz="Vínculo ativo com o curso do desafio e atribuição ativa no projeto.",
   rules=["Somente etapas pontuadas do tipo SUBMISSION.", "0 ≤ points ≤ max_score do critério (400 points_out_of_range).",
          "Só avalia projeto com entrega válida: versão enviada até o prazo da equipe, com a prorrogação se houver.",
          "Só avalia projeto de equipe ativa: desclassificada ou desfeita é recusada (#304).",
          "Um item por critério da etapa, sem repetição; critério de outra etapa é recusado.",
          "FINALIZED exige todos os critérios e torna a avaliação imutável; retificação é escopo do RF14 (P-21).",
          "FINALIZED só depois do prazo de entrega da equipe, para não travar a nota numa versão que ela ainda pode substituir; o rascunho (DRAFT) pode ser salvo antes.",
          "Ao finalizar, recalcula stage_score (média simples; DEFINITIVE quando evaluation_count ≥ min_evaluations). A retificação do admin (RF14) também recalcula.",
          "Quando a nota da etapa passa a DEFINITIVE, notifica os integrantes ativos (EVALUATION), uma vez por etapa (#399).",
          "Respeita o prazo de avaliação (P-19).",
          "Violações de regra (avaliação finalizada, prazo, entrega inválida, equipe não ativa, critério repetido) voltam como 400 validation_error; professor sem vínculo com o curso volta 403 teacher_not_in_course e o não sorteado para o projeto, 403 teacher_not_assigned."],
   conflicts=[CLOSED],
   pend=["P-19", "P-21", "P-33"])
op("get", "/api/admin/projects/{project_id}/evaluations", "evaluationsListProjectEvaluations", "evaluations", "Avaliações finalizadas do projeto",
   ["RF14"], ["ADMIN"], "Lista as avaliações finalizadas do projeto, com os pontos atuais de cada critério, para o admin retificar a nota.",
   params=["ProjectId"], ok=arr(ref("AdminEvaluation")), errs=["404"],
   rules=["Somente avaliações finalizadas, na ordem das etapas; rascunho continua só do professor."])
op("get", "/api/admin/evaluations/{evaluation_id}/rectifications", "evaluationsListRectifications", "evaluations", "Histórico de retificações da avaliação",
   ["RF14", "RF16"], ["ADMIN"], "Lista as retificações gravadas na avaliação, da mais antiga para a mais nova.",
   params=["EvaluationId"], ok=arr(ref("Rectification")), errs=["404"],
   rules=["stage_score é a nota atual da etapa, igual em todos os itens; não é a nota da época do ajuste.",
          "Avaliação sem retificação devolve lista vazia."])
op("post", "/api/admin/evaluations/{evaluation_id}/rectifications", "evaluationsCreateRectification", "evaluations", "Retificar a nota de um critério",
   ["RF14"], ["ADMIN"], "Altera os pontos de um critério de uma avaliação finalizada e grava o ajuste no histórico, que não pode ser alterado nem excluído.",
   params=["EvaluationId"], body=ref("RectificationWrite"), ok=ref("Rectification"), ok_code="201", ok_desc="Retificação registrada.", errs=["404"],
   rules=["Somente avaliação finalizada; o rascunho continua do professor.",
          "Vale mesmo com o prazo de avaliação encerrado.",
          "Justificativa obrigatória; new_points entre 0 e o máximo do critério e diferente do valor atual.",
          "O critério precisa ter sido pontuado na avaliação (400 validation_error).",
          "Edição encerrada não aceita ajuste, nem do administrador (RN-ADM-33).",
          "Recalcula a nota da etapa; a resposta traz o valor novo em stage_score."],
   pend=["P-21"])
op("get", "/api/projects/{project_id}/scores", "evaluationsGetProjectScores", "evaluations", "Notas e feedbacks das etapas", ["RF32"],
   ["STUDENT", "TEACHER", "ADMIN"], "Retorna, por etapa pontuada, nota, status, média por critério e feedbacks dos professores.",
   params=["ProjectId"], ok=ref("ProjectScores"), errs=["404"],
   authz="STUDENT: integrante ativo da equipe. TEACHER: vínculo ativo com o curso do desafio. ADMIN: qualquer.",
   rules=["Nota = média aritmética das avaliações finalizadas.", "Abaixo de min_evaluations, status PENDING; valor, média por critério e feedbacks ficam ocultos.",
          "Sem entrega no prazo da equipe (com a prorrogação), nota zero: status ZERO_NO_SUBMISSION, value 0.00 e deliverable_status NOT_DELIVERED. Um job (apply_zero_scores) grava o zero (RN-ADM-24, P-27).", "Avaliações finais de avaliadores externos não aparecem."],
   pend=["P-27", "P-33", "P-44"])
op("get", "/api/projects/{project_id}/final-feedback", "evaluationsListFinalFeedback", "evaluations", "Pareceres finais do projeto", ["RF32", "RF43"],
   ["STUDENT", "ADMIN"], "Pareceres das avaliações finais já finalizadas, da mais antiga para a mais nova.",
   params=["ProjectId"], ok=arr(ref("FinalFeedback")), errs=["404"],
   authz="STUDENT: integrante ativo da equipe. ADMIN: qualquer.",
   rules=["A equipe recebe a lista vazia até o resultado ser homologado; depois, os pareceres com reviewer_name nulo.",
          "O ADMIN lê a qualquer momento depois de finalizada, com o nome do avaliador.",
          "Rascunho e avaliação antiga sem parecer não aparecem. Nunca é público."])
op("get", "/api/evaluator/finalists", "evaluationsListFinalists", "evaluations", "Painel de projetos finalistas", ["RF42"], ["EXTERNAL_REVIEWER"],
   "Lista os projetos finalistas dentro da abrangência do avaliador, com sua situação de avaliação.",
   params=["CourseFilter", "CategoryFilter"] + PAGE, ok=PFinalist,
   authz="Avaliador vinculado à edição vigente (edition_evaluator) e restrito ao curso da abrangência.",
   rules=["Disponível somente com o formulário final publicado e a edição não encerrada.", "Não exibe notas internas das etapas anteriores."],
   conflicts=[("final_form_not_published", "O formulário da etapa final ainda não foi publicado.")], pend=["P-29", "P-32"])
op("get", "/api/evaluator/finalists/{project_id}/final-evaluation", "evaluationsGetFinalEvaluation", "evaluations", "Formulário e avaliação final do projeto",
   ["RF43"], ["EXTERNAL_REVIEWER"], "Retorna o formulário publicado e a avaliação do avaliador autenticado, se existir.",
   params=["ProjectId"], ok=ref("FinalEvaluationForm"), errs=["404"], authz="Projeto finalista dentro da abrangência do avaliador.",
   conflicts=[("final_form_not_published", "O formulário da etapa final ainda não foi publicado.")])
op("put", "/api/evaluator/finalists/{project_id}/final-evaluation", "evaluationsSaveFinalEvaluation", "evaluations", "Avaliar projeto finalista",
   ["RF43"], ["EXTERNAL_REVIEWER"], "Cria ou atualiza a avaliação final do avaliador autenticado (uma por avaliador e projeto).",
   params=["ProjectId"], body=ref("FinalEvaluationWrite"), ok=ref("FinalEvaluation"), errs=["404"],
   authz="Projeto finalista dentro da abrangência do avaliador.",
   rules=["SCORE exige value entre 0 e max_score; CONCEPT e TEXT exigem text.", "EVALUATED exige resposta para todas as perguntas e o parecer (comment) preenchido, e torna a avaliação imutável.",
          "Notas alimentam apenas a premiação; não alteram a nota acadêmica."],
   conflicts=[("final_form_not_published", "O formulário da etapa final ainda não foi publicado."), ("final_evaluation_already_finalized", "A avaliação final já foi finalizada."), CLOSED], pend=["P-30"])

# ---------- results
op("get", "/api/admin/editions/{edition_id}/results", "resultsRetrieve", "results", "Consultar o resultado da edição", ["RF15"], ["ADMIN"],
   "Retorna o ranking gravado, os finalistas, o pódio e a homologação, sem recalcular.",
   params=["EditionId"], ok=ref("EditionResults"), errs=["404"],
   rules=["Somente leitura; vale em qualquer situação da edição, inclusive homologada e encerrada.",
          "Antes do primeiro cálculo, results vem vazio e approved_at nulo.",
          "excluded reflete quem está fora do ranking no momento da consulta."])
op("post", "/api/admin/editions/{edition_id}/results/calculate", "resultsCalculate", "results", "Calcular nota final e ranking", ["RF15"], ["ADMIN"],
   "Calcula e grava a nota final e a posição no curso de cada projeto da edição. Pode repetir até a homologação.",
   params=["EditionId"], ok=ref("EditionResults"), errs=["404"],
   rules=["Nota final = soma das etapas de entrega pontuadas; o projeto só entra no ranking com todas elas DEFINITIVE ou ZERO_NO_SUBMISSION.",
          "Fora do ranking: equipe ou projeto desclassificado, projeto sem desafio, nota pendente (lista em excluded). Equipe desfeita não aparece.",
          "Desempate (Art. 24): critérios com tiebreak_order, na ordem; nota do critério em escala 0 a 10 por etapa, média dos professores, soma entre etapas.",
          "Recalcular preserva os finalistas ainda classificados; quem sai do ranking perde nota, posição e a marca de finalista.",
          "O sistema não calcula pontos do aluno na disciplina (D-04)."],
   conflicts=[("no_scored_stages", "A edição não tem etapa de entrega pontuada."), ("results_already_approved", "O resultado da edição já foi homologado."), CLOSED],
   pend=["P-46"])
op("post", "/api/admin/editions/{edition_id}/finalists", "resultsSelectFinalists", "results", "Escolher os finalistas", ["RF15", "RF42"], ["ADMIN"],
   "Marca como finalistas exatamente os projetos da lista; sem lista, os 3 primeiros de cada curso (Cap. VIII IV).",
   params=["EditionId"], body=ref("FinalistsSelect"), req_ex={}, ok=ref("EditionResults"), errs=["404"],
   rules=["Sem project_ids, ficam os de course_rank ≤ 3; empate na 3ª posição leva todos os empatados, e a comissão ajusta mandando a lista.",
          "Todo projeto da lista precisa estar no ranking da edição; lista vazia, repetida ou com projeto fora do ranking: 400 validation_error.",
          "Finalista que já recebeu avaliação final não sai da lista."],
   conflicts=[("results_not_calculated", "Calcule os resultados antes."), ("finalist_already_evaluated", "Um finalista retirado já foi avaliado."),
              ("results_already_approved", "O resultado da edição já foi homologado."), CLOSED],
   pend=["P-46"])
op("post", "/api/admin/editions/{edition_id}/awards/calculate", "resultsCalculateAwards", "results", "Calcular o pódio", ["RF49"], ["ADMIN"],
   "Calcula e grava o pódio: 1º a 3º por categoria na edição inteira, entre os finalistas (Art. 26, D-01). Pode repetir até a homologação.",
   params=["EditionId"], ok=ref("EditionResults"), errs=["404"],
   rules=["Ordem: média das avaliações externas EVALUATED (soma das respostas de nota), depois final_score, depois os critérios do Art. 24; empate total divide a posição.",
          "Finalista sem categoria ou sem avaliação externa finalizada fica sem posição (category_rank e award nulos).",
          "Grava category_rank de todos os finalistas com posição e award (1 a 3) nos três primeiros de cada categoria."],
   conflicts=[("results_not_calculated", "Calcule os resultados antes."), ("no_finalists", "Escolha os finalistas antes."),
              ("results_already_approved", "O resultado da edição já foi homologado."), CLOSED],
   pend=["P-30"])
op("post", "/api/admin/editions/{edition_id}/results/homologate", "resultsApprove", "results", "Homologar o resultado", ["RF15"], ["ADMIN"],
   "Grava a homologação em todos os projetos classificados. É o último passo: depois das notas, dos finalistas, da avaliação externa e do pódio. Depois dela o resultado não muda.",
   params=["EditionId"], ok=ref("EditionResults"), errs=["404"],
   rules=["Não recalcula: se as notas mudaram depois do cálculo, recusa com results_outdated.",
          "Recusa enquanto houver projeto com nota de etapa pendente (results_pending_scores), para nenhuma equipe sair do resultado por atraso na avaliação."],
   conflicts=[("results_not_calculated", "Calcule os resultados antes."), ("no_finalists", "Escolha os finalistas antes."),
              ("results_pending_scores", "Há projeto com nota de etapa pendente."), ("awards_not_calculated", "Calcule o pódio antes de homologar."),
              ("results_outdated", "As notas mudaram depois do cálculo; calcule de novo."), ("results_already_approved", "O resultado da edição já foi homologado."), CLOSED],
   pend=["P-46"])

# ---------- support
op("post", "/api/support/tickets", "supportCreateTicket", "support", "Abrir chamado de correção cadastral", ["RF57"], ["STUDENT", "TEACHER"],
   "Abre chamado vinculado ao usuário autenticado; não altera o cadastro.", body=ref("SupportTicketCreate"), ok=ref("SupportTicket"),
   ok_code="201", ok_desc="Chamado aberto.", rules=["Status inicial OPEN; prioridade inicial MEDIUM.", "O solicitante sempre é o usuário do token."],
   pend=["P-06", "P-09", "P-10", "P-11"])
op("get", "/api/support/tickets", "supportListMyTickets", "support", "Listar meus chamados", ["RF57"], ["STUDENT", "TEACHER"],
   "Lista os chamados do usuário autenticado.", params=["TicketStatusFilter"] + PAGE, ok=PTicket, authz="Somente os próprios chamados.")
op("get", "/api/support/tickets/{ticket_id}", "supportGetMyTicket", "support", "Consultar meu chamado", ["RF57"], ["STUDENT", "TEACHER"],
   "Retorna um chamado do usuário autenticado, incluindo a resposta do administrador.", params=["TicketId"], ok=ref("SupportTicket"), errs=["404"],
   authz="Somente o solicitante; chamado de outro usuário retorna 404.")
op("get", "/api/admin/support/tickets", "supportAdminListTickets", "support", "Listar chamados (administração)", ["RF52"], ["ADMIN"],
   "Lista chamados de todos os usuários.", params=["TicketStatusFilter", "TicketPriorityFilter", "AssignedToFilter", "Search"] + PAGE, ok=PTicketAdmin)
op("get", "/api/admin/support/tickets/{ticket_id}", "supportAdminGetTicket", "support", "Consultar chamado (administração)", ["RF52"], ["ADMIN"],
   "Retorna um chamado para análise.", params=["TicketId"], ok=ref("SupportTicketAdmin"), errs=["404"])
op("patch", "/api/admin/support/tickets/{ticket_id}", "supportAdminUpdateTicket", "support", "Atender chamado", ["RF52"], ["ADMIN"],
   "Atualiza status, prioridade, responsável e resposta do chamado.", params=["TicketId"], body=ref("SupportTicketAdminUpdate"),
   ok=ref("SupportTicketAdmin"), errs=["404"],
   rules=["Transições de status pendentes (P-06).", "Encerramento equivalente a recusa exige support_response (P-06/P-07).",
          "A correção cadastral é feita pelas rotas administrativas de usuários.", "Notifica o solicitante (SYSTEM).",
          "responded_at recebe o momento do envio quando support_response muda para outro texto não vazio; volta a nulo quando a resposta é apagada; reenviar a mesma resposta não muda a data (#399)."],
   conflicts=[("invalid_status_transition", "Transição de status não permitida.")], pend=["P-06", "P-07", "P-08", "P-10", "P-12"])

op("get", "/api/admin/editions/{edition_id}/evaluator-assignments", "evaluationsListEvaluatorAssignments", "evaluations", "Avaliadores dos projetos da edição",
   ["RF37"], ["ADMIN"], "Lista os projetos com seus avaliadores sorteados e a carga de cada professor.",
   params=["EditionId"], ok=ref("EvaluatorAssignments"), errs=["404"],
   rules=["Entram os projetos de equipe ativa, com desafio, com a formação encerrada para a equipe ou já com avaliador; edição em configuração devolve projects vazio.",
          "teachers traz os professores disponíveis nos cursos dos desafios ativos e quem já tem projeto; sem paginação.",
          "Edição encerrada também é listada (só leitura); a troca e o sorteio continuam recusados."])
op("post", "/api/admin/projects/{project_id}/evaluators/{user_id}/replace", "evaluationsReplaceEvaluator", "evaluations", "Trocar um avaliador do projeto",
   ["RF37"], ["ADMIN"], "Encerra a atribuição do professor user_id e atribui o substituto.",
   params=["ProjectId", "UserId"], body=ref("EvaluatorReplace"), ok=ref("ProjectEvaluators"), errs=["404"],
   rules=["O substituto precisa ser professor disponível do curso do desafio e ainda não atribuído ao projeto (400 em teacher_id).",
          "Professor user_id sem atribuição ativa no projeto: 404.",
          "Projeto sem desafio, de equipe inativa ou de edição não publicada: 400 em project.",
          "Quem sai deixa de ver e avaliar o projeto, mesmo com rascunho; as avaliações finalizadas continuam na nota."],
   conflicts=[CLOSED])
op("post", "/api/admin/projects/{project_id}/evaluators/draw", "evaluationsDrawProjectEvaluators", "evaluations", "Sortear as vagas de um projeto",
   ["RF37"], ["ADMIN"], "Encerra as atribuições indisponíveis e sorteia professores para as vagas do projeto. Sem corpo.",
   params=["ProjectId"], ok=ref("ProjectEvaluators"), errs=["400", "404"],
   rules=["Escolhe quem tem menos projetos na edição; empate é sorteado. Quem já avaliou o projeto e nunca foi atribuído entra antes.",
          "Sem professor disponível suficiente: 200 com missing maior que zero.",
          "Projeto sem desafio, de equipe inativa, de edição não publicada ou ainda em formação: 400 em project."],
   conflicts=[CLOSED])
# ---------- notifications
op("get", "/api/notifications", "notificationsList", "notifications", "Listar minhas notificações", ["RF22", "RF23", "RF24", "RF25", "RF27", "RF28"], ALL,
   "Lista as notificações do painel do usuário autenticado, das mais recentes para as mais antigas.", params=["UnreadOnly"] + PAGE, ok=PNotif,
   authz="Somente as próprias notificações.", pend=["P-14"])
op("post", "/api/notifications/{notification_id}/read", "notificationsMarkRead", "notifications", "Marcar notificação como lida",
   ["RF22", "RF23", "RF24", "RF25", "RF27", "RF28"], ALL, "Preenche read_at (idempotente).", params=["NotificationId"], ok=ref("Notification"), errs=["404"],
   authz="Somente notificações do próprio usuário; de outro usuário retorna 404.")

# ============================================================== document
def err_example(code, msg, details=None):
    return {"error": {"code": code, "message": msg, "details": details}}
spec = {
    "openapi": "3.1.0",
    "info": {
        "title": "Projeto X (Desafio X) — API",
        "version": "0.1.0",
        "description": "\n".join([
            "API REST da plataforma do Projeto X (Desafio X) da UniCatólica.",
            "",
            "Fonte de dados: models do código (nomes e enums em inglês do guia de implementação). Os perfis são STUDENT, TEACHER, EXTERNAL_REVIEWER e ADMIN (enum UserRole).",
            "",
            "**Autenticação:** alunos e professores entram com a Microsoft; administradores e avaliadores externos, com e-mail e senha. Rotas protegidas usam a sessão criada no login (cookie `sessionid`); POST, PUT, PATCH e DELETE exigem o cabeçalho `X-CSRFToken` com o token de `GET /api/auth/csrf`. Sem sessão, 401 `not_authenticated`.",
            "",
            "**Convenções adotadas:** formato de erro `Error` (P-37) e paginação `page`/`page_size` (P-38). Regra de negócio violada responde 409 com `code` estável.",
            "",
            "**Convenção proposta (pendente de aprovação):** decimais como string (P-39).",
            "",
            "Cada operação informa o status (`x-status`: `confirmed` ou `proposed`), os requisitos (`x-requirements`), os perfis (`x-roles`) e as pendências (`x-pendencias`) registradas em api-pendencias.md. Operações `proposed` dependem de uma pendência de severidade alta.",
        ]),
    },
    "servers": [{"url": "http://localhost:8000", "description": "Ambiente local de desenvolvimento"}],
    "security": [{"sessionAuth": []}],
    "tags": [
        {"name": "auth", "description": "Autenticação, sessões e autocadastro."},
        {"name": "accounts", "description": "Gerenciamento administrativo de usuários e perfis."},
        {"name": "core", "description": "Cursos e ODS."},
        {"name": "editions", "description": "Edições, desafios, categorias, etapas, critérios e formulário final."},
        {"name": "teams", "description": "Equipes, integrantes, convites, solicitações e observações."},
        {"name": "projects", "description": "Projetos, entregas, versões e comprovantes."},
        {"name": "evaluations", "description": "Avaliações acadêmicas, notas e avaliação final."},
        {"name": "results", "description": "Ranking, finalistas, pódio e homologação dos resultados."},
        {"name": "support", "description": "Chamados de correção cadastral."},
        {"name": "notifications", "description": "Notificações do painel."},
        {"name": "public", "description": "Painel público (sem autenticação)."},
    ],
    "paths": dict(sorted(PATHS.items())),
    "components": {
        "securitySchemes": {
            "sessionAuth": {"type": "apiKey", "in": "cookie", "name": "sessionid",
                            "description": "Cookie de sessão do Django, criado pelas rotas de login e encerrado em POST /api/auth/logout. Expira após 30 minutos sem uso (P-03)."},
            "csrfToken": {"type": "apiKey", "in": "header", "name": "X-CSRFToken",
                          "description": "Token de GET /api/auth/csrf, exigido em POST, PUT, PATCH e DELETE (inclusive no login)."},
        },
        "parameters": PARAMS,
        "responses": {
            "BadRequest": {"description": "Requisição inválida: dados inválidos (`validation_error`), JSON malformado (`parse_error`) ou corpo acima de 2,5 MB, o `DATA_UPLOAD_MAX_MEMORY_SIZE` (`request_too_large`).", "content": {"application/json": {"schema": ref("Error"),
                           "examples": {"validation_error": {"value": err_example("validation_error", "Dados inválidos.", {"title": ["Este campo é obrigatório."]})},
                                        "parse_error": {"value": err_example("parse_error", "O corpo contém JSON inválido.")},
                                        "request_too_large": {"value": err_example("request_too_large", "A requisição excede o tamanho permitido.")}}}}},
            "Unauthorized": {"description": "Autenticação ausente, inválida ou expirada.", "content": {"application/json": {"schema": ref("Error"),
                             "example": err_example("not_authenticated", "Credenciais de autenticação inválidas ou ausentes.")}}},
            "Forbidden": {"description": "Usuário autenticado sem permissão para a operação.", "content": {"application/json": {"schema": ref("Error"),
                          "example": err_example("permission_denied", "Você não tem permissão para executar esta operação.")}}},
            "NotFound": {"description": "Recurso inexistente ou inacessível ao usuário.", "content": {"application/json": {"schema": ref("Error"),
                         "example": err_example("not_found", "Recurso não encontrado.")}}},
            "TooManyRequests": {"description": "Limite de requisições excedido. O cabeçalho `Retry-After` traz os segundos até liberar.",
                                "headers": {"Retry-After": {"description": "Segundos até a próxima requisição ser aceita.", "schema": {"type": "integer"}}},
                                "content": {"application/json": {"schema": ref("Error"),
                                "example": err_example("throttled", "Pedido foi suprimido. Espera-se que esteja diponível em 59 segundos.")}}},
        },
        "schemas": SC,
    },
}

class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data): return True
def str_presenter(dumper, data):
    if "\n" in data:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", data)
Dumper.add_representer(str, str_presenter)

# Grava ao lado deste script, de qualquer diretório em que for chamado.
with open(Path(__file__).with_name("openapi.yaml"), "w", encoding="utf-8") as f:
    yaml.dump(spec, f, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=120)
print("operations:", len(OPIDS), "paths:", len(PATHS), "schemas:", len(SC))
