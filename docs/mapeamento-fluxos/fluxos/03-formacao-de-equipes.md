# Fluxo 03: Formação de equipes

| Item | Descrição |
|---|---|
| Objetivo | Acadêmicos formam equipes dentro dos limites da edição |
| Atores | Acadêmico (futuro Líder), Acadêmico convidado ou solicitante, Sistema |
| Gatilho | Abertura da etapa `FORMATION` da edição `PUBLISHED` |
| Pré-condições | Acadêmico com cadastro completo, sem equipe ativa na edição |
| Pós-condição | Ao fim do prazo, equipe classificada `COMPLETE` ou `INCOMPLETE`; convites e pedidos pendentes cancelados |
| Requisitos | RF20, RF21, RF22, RF23, RF24, RF25, RF26, RF51 · RN-ACA-04 a 07, 10, 11, 12, 14, 16, 26, 37, 38 |

## Visão geral

```mermaid
flowchart TD
    S["Acadêmico sem equipe<br/>/academico"] --> O{"O que fazer?"}
    O -- criar --> C["/academico/equipe<br/>nome + convites iniciais<br/>(mín−1 a máx−1)"]
    O -- procurar --> B["/academico/equipe/buscar<br/>equipes com vaga"]
    O -- esperar --> I["Convite recebido<br/>(notificação)"]
    C --> L["Vira Líder<br/>equipe ACTIVE"]
    B --> P["Pedido de entrada<br/>PENDING"]
    P --> LR{"Líder responde"}
    LR -- aprova --> M["Entra como MEMBER"]
    LR -- recusa --> S
    I --> R{"Responde"}
    R -- aceita --> M
    R -- recusa --> S
    L --> FIM
    M --> FIM["Fim do prazo de formação<br/>classify_team_status"]
    FIM --> K{"mín. integrantes, líder,<br/>desafio, título, resumo,<br/>categoria?"}
    K -- sim --> COMP["COMPLETE<br/>pode entregar"]
    K -- não --> INC["INCOMPLETE<br/>não entrega (S6 corrige)"]
```

## Sequência: criar equipe com convites

```mermaid
sequenceDiagram
    autonumber
    actor L as Acadêmico (futuro Líder)
    participant FE as Front (/academico/equipe)
    participant API as API
    actor C as Convidado

    L->>FE: informa nome e busca colegas pelo nome
    FE->>API: GET /api/teams/{id}/invitable-students?search=abc
    Note right of API: só existe depois da equipe criada,<br/>na criação o front usa id ou e-mail
    FE->>API: POST /api/teams {name, invitations:[...]}
    API->>API: formação aberta? sem equipe? nome único?<br/>convites entre mín−1 e máx−1?
    alt regra violada
        API-->>FE: 400 team_invitations_required / 409 formation_closed ...
    else ok
        API->>API: cria equipe + convites (uma transação)
        API-->>FE: 201 (criador = LEADER)
        API-->>C: notificação TEAM
    end
    C->>FE: /academico (convites recebidos)
    FE->>API: GET /api/me/invitations
    C->>FE: aceitar
    FE->>API: POST /api/invitations/{id}/respond {status: ACCEPTED}
    API->>API: vaga? sem outra equipe?
    API-->>FE: 200 (entra como MEMBER)
    API->>API: cancela outros convites/pedidos do aluno (RN-ACA-37)
    API-->>L: notificação TEAM
```

## Sequência: pedido de entrada

```mermaid
sequenceDiagram
    autonumber
    actor A as Acadêmico
    participant FE as Front
    participant API as API
    actor L as Líder

    A->>FE: /academico/equipe/buscar
    FE->>API: GET /api/teams?search=...
    API-->>FE: só equipes com vaga da edição PUBLISHED
    A->>FE: pedir para entrar
    FE->>API: POST /api/teams/{id}/join-requests
    API-->>L: notificação TEAM
    L->>FE: /academico/equipe
    FE->>API: GET /api/teams/{id}/join-requests
    L->>FE: aprovar
    FE->>API: POST /api/join-requests/{id}/respond {status: APPROVED}
    API-->>FE: 200 (MEMBER se houver vaga)
    API-->>A: notificação TEAM
```

## Sequência: fim do prazo (processo automático)

```mermaid
sequenceDiagram
    autonumber
    participant CRON as Agendador (não versionado)
    participant CMD as classify_team_status
    participant DB as PostgreSQL

    CRON->>CMD: executa após o fim da formação
    loop cada equipe ACTIVE da edição
        CMD->>DB: confere mínimo, líder, desafio,<br/>título, resumo, categoria
        CMD->>DB: situation = COMPLETE ou INCOMPLETE<br/>+ incomplete_requirements
    end
    CMD->>DB: convites e pedidos PENDING → CANCELLED (S9)
    Note over CRON,DB: Sem agendamento no repositório (INC-02).<br/>Se não rodar, nenhuma equipe fica INCOMPLETE<br/>e pendentes ficam PENDING.
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Só durante a etapa `FORMATION` (ou janela extra de 48h) | RN-ACA-11 **[REQ][IMP]** | `409 formation_closed` |
| Uma equipe ativa por aluno na edição | RN-ACA-07 | `student_already_in_team` |
| Nome único na edição (desfeita libera); 1–150 caracteres; líder pode renomear na formação | RF21 rev. 09 | `team_name_taken` |
| Criação exige de mín−1 a máx−1 convites (nunca menos de 1); falha de um convite desfaz tudo | RF21 rev. 09 **[REQ][IMP]** | `400 team_invitations_required` |
| Convite: equipe com vaga; convidado ativo, com e-mail confirmado, sem equipe; sem convite pendente repetido | RF22 | `team_full`, `request_already_pending`, 404 |
| Busca de convidáveis: mínimo 3 caracteres, sem filtro de curso | RF22 rev. 09 | `400 validation_error` |
| Responder convite/pedido: só `PENDING` e na formação | RF23, RF25 | `invitation_not_pending` |
| Um pedido pendente por aluno e equipe | RF24 | `request_already_pending` |
| Equipe sem vaga não aparece na busca | RF24 **[IMP]** | — |
| Cancelamento automático ao entrar em equipe, ao lotar, ao desfazer e no fim da formação | RN-ACA-37, S9 | — |
| Abaixo do mínimo ao fim → `INCOMPLETE`, sem entregas | RN-ACA-26, RF51 | `team_incomplete` |

Saída e janela de 48h estão no [fluxo 07](07-integrantes-e-lideranca.md).

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF20 | ✅ | Só para a edição `PUBLISHED` (decisão DUV-010-1) |
| RF21 | ✅ | Revisão 09 confirma convites obrigatórios |
| RF22, RF23, RF24, RF25 | ✅ | — |
| RF51 | 🟡 | Depende do comando `classify_team_status`, sem agendamento ([INC-02](../06-inconsistencias.md#inc-02)) |

## Inconsistências relacionadas

- [INC-02](../06-inconsistencias.md#inc-02): processos automáticos sem agendamento.
- [INC-15](../06-inconsistencias.md#inc-15): nomes de equipe duplicados por maiúsculas/minúsculas.
- [INC-16](../06-inconsistencias.md#inc-16): `REQUIREMENTS_NOT_MET` sem uso.
