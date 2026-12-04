# Fluxo 05: Entregas das etapas

| Item | Descrição |
|---|---|
| Objetivo | O Líder envia as versões de cada etapa de entrega e recebe comprovante |
| Atores | Líder, Integrantes (consulta), Administrador (prazos), Sistema (nota zero) |
| Gatilho | Etapa `SUBMISSION` com fase `OPEN` |
| Pré-condições | Equipe `ACTIVE` e `COMPLETE`; projeto completo |
| Pós-condição | Versão numerada com comprovante e código de verificação; vale a última dentro do prazo efetivo |
| Requisitos | RF31, RF14 (prazos) · RN-ACA-13, 17, 24, 25, 27, 28, 31, 32, 35, 42 · RN-ADM-16, 24, 32 |

## Sequência: envio

```mermaid
sequenceDiagram
    autonumber
    actor L as Líder
    participant FE as Front
    participant API as API
    participant ST as Armazenamento privado

    L->>FE: /academico/projeto
    FE->>API: GET /api/projects/{id}/deliverables
    API-->>FE: etapas, campos exigidos, prazos, versões
    L->>FE: /academico/projeto/entrega
    alt só links, Canvas ou SWOT
        FE->>API: POST /api/projects/{id}/stages/{sid}/versions (JSON)
    else com arquivos
        FE->>API: POST .../versions (multipart: items JSON + files[])
    end
    API->>API: equipe ativa e completa? projeto completo?<br/>dentro do prazo efetivo? campos obrigatórios?<br/>formato e tamanho?
    API->>ST: grava arquivos (sem URL pública)
    API->>API: cria versão N + comprovante (código único)
    API-->>FE: 201 {version, receipt}
    API->>API: notificação de entrega
    FE->>FE: /academico/projeto/entrega/confirmacao
    FE->>API: GET /api/deliverable-versions/{vid}/receipt
    L->>FE: baixar arquivo enviado
    FE->>API: GET /api/deliverable-items/{item_id}/file
```

## Prazo efetivo

```mermaid
flowchart TD
    E["Fim da etapa (ends_at)"] --> A{"Admin adiou a etapa<br/>antes de vencer? (A1)"}
    A -- sim --> E2["novo ends_at<br/>(vale para todas)"]
    A -- não --> E
    E2 & E --> P{"Equipe tem prorrogação<br/>nessa etapa? (A2)"}
    P -- sim --> M["Prazo efetivo =<br/>maior entre etapa e prorrogação"]
    P -- não --> N["Prazo efetivo = etapa"]
    M & N --> U["Vale para: envio,<br/>avaliação e nota zero"]
```

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front (/admin/equipes/:teamId, /admin/etapas)
    participant API as API

    Note over ADM,API: Prorrogação de UMA equipe (depois do fim da etapa)
    ADM->>FE: prorrogar prazo da equipe
    FE->>API: POST /api/admin/teams/{team_id}/deadline-extensions {stage_id, ends_at, reason}
    API-->>FE: 201 (uma por equipe e etapa)
    FE->>API: GET /api/admin/teams/{team_id}/deadline-extensions

    Note over ADM,API: Adiamento para TODAS (antes de vencer)
    ADM->>FE: adiar etapa
    FE->>API: POST /api/admin/stages/{stage_id}/deadline-extensions {ends_at, evaluation_ends_at, reason}
    API-->>FE: 201 (pode repetir)
    FE->>API: GET /api/admin/stages/{stage_id}/deadline-extensions
```

## Nota zero por falta de entrega

O comando `apply_zero_scores` grava `ZERO_NO_SUBMISSION` quando o prazo efetivo venceu sem versão. Se depois houver prorrogação, o zero volta a `PENDING` (`apply_zero_for_missing_submission.py`). Sem agendamento versionado ([INC-02](../06-inconsistencias.md#inc-02)). **[IMP][DEC]**

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Só o Líder envia | RN-ACA-09 | `not_team_leader` |
| Antes do início | RN-ACA-31 | `409 stage_not_open` |
| Depois do prazo efetivo | RN-ACA-31 | `409 stage_deadline_closed` |
| Equipe desclassificada | RN-ADM-29 | `team_disqualified` |
| Equipe incompleta | RN-ACA-26 | `team_incomplete` |
| Projeto sem desafio, categoria, título ou resumo | D-06 | `400 validation_error` |
| Todos os campos obrigatórios, sem repetir, cada item com o tipo do campo | RN-ACA-25 | `400 validation_error` |
| Canvas: 9 blocos, até 5000 caracteres. SWOT: 1 a 20 itens por quadrante | P-47 | `400 validation_error` |
| Arquivo: extensão do campo, tamanho do campo e do servidor, conteúdo coerente; executáveis nunca | RN-ACA-24 | `file_format_not_allowed`, `file_too_large` |
| Cada envio cria nova versão; anteriores preservadas | RF31 rev. 09 | — |
| Comprovante: equipe, projeto, etapa, data/hora, versão, código único; integrantes e admin consultam, professor não | RN-ACA-28 rev. 09 | — |
| Prorrogação: uma por equipe e etapa, após o fim da etapa, com justificativa | RF14, A2 | `409 deadline_extension_already_granted` |
| Adiamento: só edição publicada, antes de vencer, só adia, com justificativa | RF14, A1 | `409 edition_not_published`, `409 stage_deadline_closed` |
| Edição encerrada não aceita ajuste | RN-ADM-33 | `edition_closed` |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF31 | 🟡 | Envio completo; **a tela não mostra o prazo prorrogado** e diz "prazo terminou" enquanto a API aceita ([INC-03](../06-inconsistencias.md#inc-03)) |
| RF14 (prazos) | ✅ | Prorrogação e adiamento; prazo vencido só no Django admin |
| RN-ADM-24 / RN-ACA-42 | 🟡 | Depende de `apply_zero_scores` ([INC-02](../06-inconsistencias.md#inc-02)) |
