# Fluxo 07: Gestão de integrantes e liderança

| Item | Descrição |
|---|---|
| Objetivo | Saída de integrantes, troca de líder, pedidos de liderança e observações sigilosas |
| Atores | Líder, Integrante, Professor do curso do desafio, Administrador (Django admin) |
| Requisitos | RF26, RF27, RF28, RF33, RF39, RF40 · RN-ACA-08, 38, 39, 40, 46 · RN-PRO-08, 09 |

## Saída da equipe (RF26)

```mermaid
flowchart TD
    S["Integrante pede para sair<br/>POST /api/teams/{id}/leave"] --> F{"Formação aberta<br/>(ou janela de 48h)?"}
    F -- não --> X1["409 formation_closed"]
    F -- sim --> L{"É o Líder?"}
    L -- "sim, com outros" --> X2["409 leader_must_transfer<br/>(transferir antes)"]
    L -- "sim, sozinho" --> D["Equipe DISBANDED<br/>convites e pedidos cancelados"]
    L -- não --> M{"Fica abaixo<br/>do mínimo?"}
    M -- não --> OK["Sai"]
    M -- sim --> C{"confirm=true?"}
    C -- não --> X3["409 leave_below_minimum<br/>(pede confirmação)"]
    C -- sim --> W{"Últimas 24h<br/>da formação?"}
    W -- não --> OK2["Sai; demais avisados"]
    W -- sim --> J["Sai; equipe ganha +48h<br/>(uma vez, S1)<br/>ninguém sai na janela"]
    OK & OK2 & J --> R{"Curso do desafio ficou<br/>sem representante?"}
    R -- sim --> I["Desafio invalidado (P-25)"]
    R -- não --> FIM["fim"]
```

## Transferência de liderança (RF27)

```mermaid
sequenceDiagram
    autonumber
    actor L as Líder
    participant FE as Front (/academico/equipe)
    participant API as API
    actor N as Novo líder

    L->>FE: escolhe integrante ativo
    FE->>API: POST /api/teams/{id}/leadership-transfer {member_id}
    API->>API: destinatário ativo e não líder?
    alt inválido
        API-->>FE: 400 invalid_new_leader
    else ok
        API-->>FE: 200 (ex-líder vira MEMBER ativo, P-24)
        API-->>N: notificação TEAM
    end
```

## Pedido de liderança (RF28 → RF40)

Só existe quando a equipe **não tem líder ativo**. Pela aplicação essa situação não surge: o líder só sai depois de transferir, e desativar a conta do líder não remove a liderança ([INC-04](../06-inconsistencias.md#inc-04)). Na prática, ela vem de intervenção no Django admin (S2). **[IMP][DEC]**

```mermaid
sequenceDiagram
    autonumber
    actor I as Integrante
    participant FE as Front
    participant API as API
    actor P as Professor do curso do desafio

    I->>FE: /academico/equipe → "Solicitar liderança"
    FE->>API: POST /api/teams/{id}/leadership-requests
    API->>API: sem líder ativo? desafio escolhido?<br/>nenhum pedido pendente?
    alt equipe tem líder
        API-->>FE: 409 team_has_leader
    else sem desafio
        API-->>FE: 409 challenge_not_selected
    else ok
        API-->>FE: 201 PENDING
    end
    P->>FE: /professor/lideranca
    FE->>API: GET /api/teacher/leadership-requests
    P->>FE: aprova ou recusa (justificativa)
    FE->>API: POST /api/leadership-requests/{id}/decide {status, decision_justification}
    API->>API: registra professor, data e hora
    API-->>I: notificação TEAM
```

Pedido parado (professor não responde): admin usa "Tornar líder da equipe" no Django admin; o pedido é encerrado junto (P8, #304). **[DEC]**

## Observações sobre integrantes (RF33 → RF39)

```mermaid
sequenceDiagram
    autonumber
    actor L as Líder
    participant FE as Front
    participant API as API
    actor P as Professor

    L->>FE: /academico/avaliacao-membro
    FE->>API: POST /api/teams/{id}/member-notes {member_id, text}
    API-->>FE: 201 (conteúdo não é devolvido)
    P->>FE: /professor/integrantes
    FE->>API: GET /api/teams/{id}/member-notes
    API-->>FE: observações (só professor do curso ou admin)
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Saída só por ação própria e na formação | RN-ACA-38 | `409 formation_closed` |
| Líder transfere antes de sair, salvo se sozinho (equipe desfeita) | RN-ACA-39, rev. 09 | `leader_must_transfer` |
| Abaixo do mínimo pede confirmação; demais avisados | RF26 r6 | `409 leave_below_minimum` |
| Janela extra de 48h, uma vez, se a saída for nas últimas 24h | RF26 r6, S1 | — |
| Pedido de liderança: sem líder ativo, com desafio, um pendente por vez | RF28, #285 | `team_has_leader`, `challenge_not_selected`, `leadership_request_pending_exists` |
| Decide só professor com vínculo ativo no curso do desafio | RN-PRO-08 | `403` |
| Recusa mantém a equipe sem líder; novo pedido pode ser feito | RF40 | — |
| Observação: integrante da equipe; não é consultável pelo líder nem pelos alunos | RN-ACA-46 | — |
| Leitura das observações: professor do curso ou admin | RN-PRO-09 | `403` |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF26 | ✅ | Com janela de 48h (S1, revisão 09) |
| RF27 | ✅ | — |
| RF28, RF40 | 🟡 | Implementados, mas a pré-condição "equipe sem líder" não é alcançável pela aplicação ([INC-04](../06-inconsistencias.md#inc-04)) — aceito como limitação (DUV-007-1) |
| RF33 | ✅ | Líder não relê o que registrou ([INC-25](../06-inconsistencias.md#inc-25)) |
| RF39 | ✅ | — |
