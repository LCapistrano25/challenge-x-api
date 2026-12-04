# 01. Visão geral e arquitetura

## Contexto

O Desafio X é uma competição acadêmica por edição (ano/semestre). Alunos formam equipes, escolhem um desafio ligado a um curso e a uma ODS, entregam etapas avaliadas por professores, e os melhores de cada curso vão para uma banca externa que define o pódio por categoria. **[REQ]**

## Visão de sistema

```mermaid
flowchart TB
    subgraph Usuarios["Usuários"]
        PUB["Público<br/>(sem login)"]
        ACA["Acadêmico<br/>(Microsoft)"]
        PRO["Professor<br/>(Microsoft)"]
        AVA["Avaliador Externo<br/>(e-mail e senha)"]
        ADM["Administrador<br/>(e-mail e senha)"]
    end

    subgraph Front["challenge-x-frontend (React 19 + Vite)"]
        ROUTER["React Router 7<br/>guards por papel"]
        QUERY["TanStack Query<br/>hooks por feature"]
        HTTP["shared/lib/http.ts<br/>axios + cookie + CSRF"]
    end

    subgraph API["challenge-x-api (Django 6.1 + DRF)"]
        VIEWS["views (APIView)"]
        UC["use_cases<br/>@transaction.atomic"]
        RULES["rules.py (ensure_*)"]
        SEL["selectors.py (leitura)"]
        ORM["models / ORM"]
        CMD["management commands<br/>classify_team_status<br/>apply_zero_scores"]
        DJADM["Django admin<br/>/django-admin"]
    end

    DB[("PostgreSQL")]
    MS["Microsoft Entra ID<br/>(OAuth code)"]
    FILES[("Armazenamento<br/>de arquivos")]

    PUB & ACA & PRO & AVA & ADM --> ROUTER
    ROUTER --> QUERY --> HTTP -->|"/api/* (sessão + X-CSRFToken)"| VIEWS
    VIEWS --> UC --> RULES
    VIEWS --> SEL
    UC & SEL --> ORM --> DB
    CMD --> ORM
    DJADM --> ORM
    VIEWS -.->|"troca do code"| MS
    UC -.-> FILES
```

## Back-end (`challenge-x-api`)

| Item | Como é |
|---|---|
| Stack | Django 6.1, Django REST Framework, PostgreSQL, gerenciado com `uv`. Deploy com Docker e Caddy (`deploy/`) **[IMP]** |
| Apps | `core`, `accounts`, `editions`, `teams`, `projects`, `evaluations`, `results`, `public`, `notifications`, `support` (em `apps/`) **[IMP]** |
| Autenticação | Sessão por cookie + CSRF (`GET /api/auth/csrf`, cabeçalho `X-CSRFToken`). Sessão expira após 30 min de inatividade (`SESSION_COOKIE_AGE=1800`, renovada a cada requisição) **[IMP]** |
| Login | Aluno e professor: Microsoft (`POST /api/auth/sessions/microsoft`, OAuth `code`). Admin e avaliador: e-mail e senha (`POST /api/auth/sessions/password`). A flag `ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES` (`config/settings/base.py`) libera senha para todos, usada na homologação **[IMP]** |
| Permissões | `IsAuthenticated` por padrão. Papéis por `HasRole`: `IsAdmin`, `IsStudent`, `IsTeacher`, `IsExternalReviewer`, que também exigem perfil completo. `IsStudentAccount` e `IsTeacherAccount` só para concluir o cadastro **[IMP]** |
| Erro padrão | `{"error": {"code", "message", "details"}}` (P-37). Regra violada → `409` com `code` estável (ex.: `formation_closed`) **[IMP][DEC]** |
| Contrato | `docs/api/openapi.yaml` gerado por `gen_openapi.py`; DBML gerado das models; ambos conferidos no CI **[IMP]** |

### Camadas (não há camada Repository)

```mermaid
flowchart LR
    U["urls.py"] --> V["views.py<br/>(sem regra)"]
    V --> S["serializers.py<br/>(entrada/saída)"]
    V --> UC["use_cases/*.py<br/>(uma função por caso,<br/>@transaction.atomic)"]
    UC --> R["rules.py<br/>(ensure_* → exceção<br/>com code)"]
    UC --> M["models / ORM"]
    V --> SEL["selectors.py<br/>(consultas)"]
    SEL --> M
    M --> DB[("PostgreSQL")]
```

### Processos fora das requisições

| Comando | O que faz | Agendamento |
|---|---|---|
| `classify_team_status` | No fim da formação: classifica a equipe em COMPLETE/INCOMPLETE, cancela convites e pedidos pendentes (S9) | Não versionado ([INC-02](06-inconsistencias.md#inc-02)) |
| `apply_zero_scores` | No fim do prazo de entrega: grava nota zero para projeto sem entrega válida (RN-ADM-24) | Não versionado |
| `seed_users`, `seed_homologacao` | Carga de usuários e massa de homologação | Manual |

### Canal administrativo secundário: Django admin **[DEC]**

Por decisão (A5, A6, A7, P1, P2, P8, S2, S6), algumas correções só existem em `/django-admin`, sem rota na API:

- reverter desclassificação;
- tornar alguém líder da equipe;
- reclassificar a situação da equipe;
- estender prazo já vencido / ajustar etapa de edição publicada;
- editar cadastro de integrantes depois da formação.

## Front-end (`challenge-x-frontend`)

| Item | Como é |
|---|---|
| Stack | React 19, Vite, TypeScript, React Router 7 (rotas lazy), TanStack Query, axios, Radix UI, sonner. Mocks com MSW (`VITE_ENABLE_MOCKS`) **[IMP]** |
| Organização | `src/features/<domínio>/{api,hooks,pages,components,lib,types}` e `src/app/{router,guards,layouts,config}` **[IMP]** |
| Cliente HTTP | `src/shared/lib/http.ts`: `withCredentials`, CSRF e interceptador de 401 **[IMP]** |
| Rotas | `src/app/router/routes.tsx` |
| Menus | `src/app/config/navigation.tsx` |
| Papel | A API devolve `EXTERNAL_REVIEWER`; o front converte para `EXTERNAL_EVALUATOR` (`features/auth/api/auth.api.ts`) **[IMP]** |

### Guards

```mermaid
flowchart TD
    A["Rota protegida"] --> B{"RequireRole<br/>sessão válida?"}
    B -- não --> L["/login ou /admin/login"]
    B -- sim --> C{"papel permitido?"}
    C -- não --> X["/acesso-negado"]
    C -- sim --> D{"cadastro pendente?"}
    D -- sim --> P["/cadastro<br/>(RequireProfilePending)"]
    D -- não --> E{"área do aluno?"}
    E -- sim --> F{"RequireOpenEdition<br/>há edição publicada?"}
    F -- não --> N["aviso de edição fechada"]
    F -- sim --> OK["página"]
    E -- não --> OK
```

O guard "cadastro pendente" depende de `profile_completed`, que **não vem** em `GET /api/auth/me` ([INC-01](06-inconsistencias.md#inc-01)).

### Áreas e telas

| Área | Rotas |
|---|---|
| Pública | `/`, `/projetos`, `/projetos/:projectId`, `/acervo`, `/termos`, `/privacidade` (as duas últimas são placeholder) |
| Autenticação | `/login`, `/admin/login`, `/auth/microsoft/callback`, `/cadastro` |
| Acadêmico | `/academico`, `/academico/equipe`, `/academico/equipe/buscar`, `/academico/projeto/novo`, `/academico/projeto`, `/academico/projeto/entrega`, `/academico/projeto/entrega/confirmacao`, `/academico/avaliacao-membro`, `/academico/notas`, `/academico/duvidas` |
| Professor | `/professor`, `/professor/lideranca`, `/professor/integrantes`, `/professor/projetos/:projectId/etapas/:stageId` |
| Avaliador | `/avaliador`, `/avaliador/projetos/:projectId`, `/avaliador/projetos/:projectId/avaliar`, `/avaliador/avaliacoes` |
| Administrador | `/admin`, `/admin/edicoes`, `/admin/edicoes/:editionId`, `/admin/preparar-edicao`, `/admin/ods-desafios`, `/admin/etapas`, `/admin/etapas/nova`, `/admin/etapas/:stageId`, `/admin/criterios-rubricas`, `/admin/criterios-rubricas/rubricas`, `/admin/criterios-rubricas/pontuacoes`, `/admin/cursos-professores`, `/admin/professores`, `/admin/usuarios`, `/admin/equipes`, `/admin/equipes/:teamId`, `/admin/avaliadores`, `/admin/avaliadores/novo`, `/admin/avaliadores/:linkId`, `/admin/avaliacao-final`, `/admin/resultado`, `/admin/chamados` |

## Integração em números

- 132 operações no contrato; **todas** consumidas pelo front: 128 por chamada direta, 3 por URL recebida na resposta (arquivo de entrega, comprovante e edital) e o CSRF pelo cliente HTTP.
- 1 chamada do front sem rota real: `POST /auth/microsoft/mock`, que só existe com MSW.
- A cópia do OpenAPI no front está desatualizada (109 operações) ([INC-17](06-inconsistencias.md#inc-17)).

Detalhe por operação em [04-integracoes-front-back.md](04-integracoes-front-back.md).
