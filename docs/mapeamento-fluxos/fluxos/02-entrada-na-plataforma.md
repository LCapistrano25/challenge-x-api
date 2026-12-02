# Fluxo 02: Entrada na plataforma

Cobre autenticação de todos os atores, autocadastro do acadêmico, configuração do professor, sessão, chamados cadastrais e notificações.

| Item | Descrição |
|---|---|
| Atores | Acadêmico, Professor, Administrador, Avaliador Externo |
| Requisitos | RF01, RF18, RF19, RF36, RF36.1, RF41, RF52, RF53–RF57 · RN-ADM-01, RN-ADM-02, RN-PRO-01, RN-PRO-02, RN-AVA-01, RN-AVA-02 |

## Quem entra por onde

```mermaid
flowchart TD
    U["Usuário"] --> Q{"Qual papel?"}
    Q -- "Acadêmico ou Professor" --> MS["/login → Microsoft<br/>→ /auth/microsoft/callback"]
    Q -- "Avaliador Externo" --> PW["/login<br/>e-mail e senha"]
    Q -- "Administrador" --> PWA["/admin/login<br/>e-mail e senha"]
    MS --> D{"domínio do e-mail<br/>(RF02)"}
    D -- "domínio de aluno" --> PC1{"perfil completo?"}
    D -- "domínio de professor" --> PC2{"perfil completo?"}
    D -- "outro" --> R403["403 domain_role_mismatch"]
    PC1 -- não --> CAD["/cadastro<br/>matrícula, curso, período"]
    PC1 -- sim --> HA["/academico"]
    PC2 -- não --> CADP["/cadastro<br/>cursos em que leciona"]
    PC2 -- sim --> HP["/professor"]
    CAD --> HA
    CADP --> HP
    PW --> V{"vinculado à edição<br/>PUBLISHED?"}
    V -- sim --> HV["/avaliador"]
    V -- não --> R403b["403 reviewer_not_in_current_edition"]
    PWA --> HADM["/admin"]
```

## Sequência: acadêmico no primeiro acesso

```mermaid
sequenceDiagram
    autonumber
    actor ACA as Acadêmico
    participant FE as Front
    participant MS as Microsoft
    participant API as API

    ACA->>FE: /login → "Entrar com Microsoft"
    FE->>MS: redireciona (OAuth)
    MS-->>FE: /auth/microsoft/callback?code=...
    FE->>API: GET /api/auth/csrf
    FE->>API: POST /api/auth/sessions/microsoft {code}
    API->>MS: troca code por identidade (tenant da instituição)
    API->>API: papel pelo domínio (EmailDomain ativo)
    API-->>FE: 200 {user, profile_completed:false} + cookie de sessão
    FE->>FE: RequireProfilePending → /cadastro
    FE->>API: GET /api/courses
    ACA->>FE: matrícula, curso, período
    FE->>API: POST /api/auth/students
    API-->>FE: 201
    FE->>FE: /academico
    Note over FE,API: Se recarregar antes de concluir:<br/>GET /api/auth/me não traz profile_completed<br/>→ entra nas áreas e recebe 403 (INC-01)
```

## Sequência: professor no primeiro acesso

```mermaid
sequenceDiagram
    autonumber
    actor PRO as Professor
    participant FE as Front
    participant API as API

    PRO->>FE: login Microsoft (igual ao acadêmico)
    FE->>API: POST /api/auth/sessions/microsoft {code}
    API-->>FE: 200 {role: TEACHER, profile_completed:false}
    FE->>FE: /cadastro (cursos)
    FE->>API: GET /api/courses
    PRO->>FE: escolhe os cursos em que leciona
    FE->>API: POST /api/auth/teachers {course_ids}
    API-->>FE: 201 (vínculos já ativos, escolha única)
    FE->>FE: /professor
    Note over PRO,API: Para mudar os cursos depois:<br/>só o Admin (PATCH /api/admin/teachers/{id})<br/>ou chamado (RF57, sem tela para professor)
```

## Sequência: avaliador e administrador

```mermaid
sequenceDiagram
    autonumber
    actor U as Avaliador / Admin
    participant FE as Front
    participant API as API

    U->>FE: /login (avaliador) ou /admin/login (admin)
    FE->>API: GET /api/auth/csrf
    FE->>API: POST /api/auth/sessions/password {email, password}
    alt credenciais inválidas, conta inativa ou sem senha
        API-->>FE: 401 invalid_credentials (mensagem única)
    else avaliador sem vínculo com a edição PUBLISHED
        API-->>FE: 403 reviewer_not_in_current_edition
    else ok
        API-->>FE: 200 + cookie
        FE->>API: GET /api/auth/me
        FE->>FE: /avaliador ou /admin
    end
```

## Regras

| Regra | Fonte |
|---|---|
| Só contas do tenant da instituição; `code` inválido/expirado/reutilizado → `401 invalid_credentials` | OpenAPI `authCreateMicrosoftSession` **[IMP]** |
| Papel pelo domínio ativo cadastrado (RF02); domínio sem papel de aluno/professor → `403 domain_role_mismatch` | `accounts/rules.py` (`ensure_microsoft_domain`) **[IMP]** |
| 1º acesso cria o usuário sem senha e sem perfil; e-mail ligado a outra identidade Microsoft → `409 microsoft_identity_mismatch` | **[IMP]** |
| Conta inativa → `403 inactive_account`; desativação derruba sessões abertas (checagem a cada requisição) | **[IMP]** |
| Senha só para `ADMIN` e `EXTERNAL_REVIEWER`, exceto com `ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES` ligada | **[IMP]** ([INC-20](../06-inconsistencias.md#inc-20)) |
| Autocadastro: curso ativo, matrícula única (`registration_number_taken`), período 1..`term_count`, perfil único (`student_profile_exists`) | RF19 **[REQ][IMP]** |
| Professor: cursos existentes e ativos (`registration_rejected`); escolha única (`teacher_profile_exists`); vínculo ativo na hora | RF36.1, P-04 **[DEC][IMP]** |
| Sessão expira em 30 min de inatividade | P-03 **[IMP]** |
| Recuperação de senha: não existe | Fora do escopo (DUV-024) ➖ |

## Chamados de correção cadastral (RF57 → RF52)

```mermaid
sequenceDiagram
    autonumber
    actor ACA as Acadêmico
    participant FE as Front
    participant API as API
    actor ADM as Administrador

    ACA->>FE: /academico/duvidas
    FE->>API: POST /api/support/tickets
    API-->>FE: 201 (OPEN, prioridade MEDIUM)
    ADM->>FE: /admin/chamados
    FE->>API: GET /api/admin/support/tickets
    ADM->>FE: corrige o cadastro em /admin/usuarios
    FE->>API: PATCH /api/admin/students/{id}
    ADM->>FE: responde e encerra
    FE->>API: PATCH /api/admin/support/tickets/{id} {status: RESOLVED, support_response}
    API->>API: notifica o solicitante (SYSTEM)
    ACA->>FE: sino de notificações
    FE->>API: GET /api/notifications
```

- O professor pode abrir chamado pela API (RF57 vale para "Acadêmico e Professor"), mas **não há tela** ([INC-10](../06-inconsistencias.md#inc-10)).
- Cadastros administrativos: `PATCH /api/admin/{students,teachers,external-evaluators}/{id}` (RF53–RF55) e `.../status` (RF56). E-mail não editável; não troca curso de aluno em equipe ativa de edição não encerrada (#322).

## Notificações

`GET /api/notifications` e `POST /api/notifications/{id}/read`, consumidas por `features/notifications`. Canal só no painel; e-mail real a definir (D-09). **[DEC]**

Eventos que geram notificação **[IMP]**: convite recebido; pedido de entrada recebido; resposta a convite e a pedido; saída de integrante (abaixo do mínimo); equipe desfeita; transferência e decisão de liderança; envio de entrega; homologação do resultado; resposta a chamado. A desclassificação **não** notifica ([INC-24](../06-inconsistencias.md#inc-24)).

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF01 | ✅ | — |
| RF18 | ✅ | — |
| RF19 | 🟡 | Funciona; `/me` sem `profile_completed` ([INC-01](../06-inconsistencias.md#inc-01)); período até 10 mesmo para curso de 8 ([INC-14](../06-inconsistencias.md#inc-14)) |
| RF36, RF36.1 | ✅ | Conforme P-04 |
| RF41 | ✅ | Bloqueio pós-encerramento conforme RN-AVA-11 |
| RF52 | ✅ | — |
| RF53, RF54, RF55, RF56 | ✅ | — |
| RF57 | 🟡 | Acadêmico ✅; professor só pela API ([INC-10](../06-inconsistencias.md#inc-10)) |
