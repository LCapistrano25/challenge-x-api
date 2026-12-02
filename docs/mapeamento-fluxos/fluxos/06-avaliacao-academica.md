# Fluxo 06: Avaliação acadêmica

| Item | Descrição |
|---|---|
| Objetivo | Professores do curso do desafio avaliam cada entrega pela rubrica; o sistema consolida a nota da etapa |
| Atores | Professor, Administrador (retificação), Sistema (cálculo e nota zero), Acadêmico (consulta) |
| Gatilho | Fim do prazo de entrega da equipe (prazo efetivo) |
| Pré-condições | Etapa `SUBMISSION` pontuada; professor com vínculo ativo no curso do desafio; entrega válida; equipe ativa |
| Pós-condição | Nota da etapa `DEFINITIVE` ao atingir `min_evaluations`; feedback visível para a equipe |
| Requisitos | RF37, RF38, RF32, RF14 (retificação) · RN-PRO-03 a 07, 10 · RN-ADM-19, 25, 26 · RN-ACA-43, 44 |

## Fórmula (D-02, RN-ADM-26) **[DEC][REQ][IMP]**

```mermaid
flowchart LR
    P["Pontos por critério<br/>0..máx (padrão 10)"] --> N1["Nota do professor =<br/>(Σ pontos ÷ Σ máximos)<br/>× valor da etapa"]
    N1 --> N2["Nota da etapa =<br/>média simples das<br/>avaliações FINALIZED"]
    N2 --> S{"nº avaliações ≥<br/>min_evaluations?"}
    S -- sim --> D["DEFINITIVE"]
    S -- não --> PE["PENDING<br/>(valor e feedback ocultos)"]
    D --> F["Nota final do projeto =<br/>Σ etapas pontuadas (0 a 10)"]
```

Exemplo: etapa de 3,0 pontos com 3 critérios de máximo 10; professor dá 8, 7 e 9 → (24 ÷ 30) × 3,0 = **2,40**. Com dois professores (2,40 e 2,10) → nota da etapa **2,25**.

Código: `apps/evaluations/use_cases/recalculate_stage_score.py`.

## Sequência

```mermaid
sequenceDiagram
    autonumber
    actor P as Professor
    participant FE as Front
    participant API as API
    actor L as Equipe

    P->>FE: /professor
    FE->>API: GET /api/teacher/projects?pending_only=true
    API-->>FE: uma linha por projeto × etapa pontuada (cursos com vínculo ativo)
    P->>FE: abre /professor/projetos/:projectId/etapas/:stageId
    FE->>API: GET /api/projects/{pid}/stages/{sid}/evaluation
    API-->>FE: rubrica (critérios, faixas, máximos) + avaliação atual
    FE->>API: GET /api/projects/{pid}/deliverables
    P->>FE: baixa arquivos da versão válida
    FE->>API: GET /api/deliverable-items/{item_id}/file
    P->>FE: salva rascunho
    FE->>API: PUT .../evaluation {status: DRAFT, comment, items}
    API-->>FE: 200 (não recalcula)
    P->>FE: finaliza
    FE->>API: PUT .../evaluation {status: FINALIZED, comment, items}
    API->>API: todos os critérios? após o prazo da equipe?<br/>antes de evaluation_ends_at?
    API->>API: recalcula StageScore
    API-->>FE: 200 (imutável)
    L->>FE: /academico/notas
    FE->>API: GET /api/projects/{pid}/scores
    API-->>FE: nota, média por critério e feedback sem nome do professor (P-44)
```

## Retificação pelo Administrador (RF14)

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front (/admin/equipes/:teamId)
    participant API as API

    FE->>API: GET /api/admin/projects/{pid}/evaluations
    API-->>FE: só avaliações FINALIZED
    ADM->>FE: altera um critério com justificativa
    FE->>API: POST /api/admin/evaluations/{eid}/rectifications {stage_criterion_id, new_points, reason}
    API->>API: recalcula a nota da etapa
    API-->>FE: 201 {stage_score}
    FE->>API: GET /api/admin/evaluations/{eid}/rectifications
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Professor só vê e avalia projetos dos cursos com vínculo ativo | RN-PRO-02, RF36.1 | `403 teacher_not_in_course` |
| Uma avaliação por professor, projeto e etapa | RN-PRO-03 | (edita o rascunho existente) |
| Só etapa `SUBMISSION` pontuada | RF38 | 404 no GET |
| Pontos entre 0 e o máximo do critério | RN-PRO-04 | `400 points_out_of_range` |
| Só entrega válida (versão até o prazo efetivo) de equipe ativa | RF38 r8, #304 | `400 validation_error` |
| `FINALIZED` exige todos os critérios e só depois do prazo de entrega da equipe | RF38 r7, P11 | `400 validation_error` |
| `FINALIZED` até `evaluation_ends_at` | RN-PRO-05, 06, P-19 | `400 validation_error` |
| Finalizada é imutável para o professor | A3, P7, RN-PRO-05 | `400 validation_error` |
| Rascunho não conta; professor desligado: finalizadas continuam valendo | P5 | — |
| Abaixo de `min_evaluations`: status `PENDING`, valor e feedback ocultos | RN-ACA-44, RN-ADM-25 | — |
| Retificação: só finalizada, justificativa, valor diferente, dentro da faixa; vale após o prazo de avaliação; não em edição encerrada | RF14, P-21 | `400 validation_error`, `edition_closed` |
| Avaliação externa não aparece nas notas acadêmicas | RN-ACA-45 | — |

## Painel do professor (`GET /api/teacher/projects`)

- `deliverable_status`: `SUBMITTED` (versão no prazo da equipe), `NOT_SUBMITTED` (sem versão, prazo aberto), `NOT_DELIVERED` (sem versão, prazo vencido).
- `pending_only=true`: só entregas `SUBMITTED` de equipe ativa ainda não finalizadas pelo professor.
- Equipe desclassificada ou desfeita aparece na lista completa, mas não pode ser avaliada.
- Só edição publicada.

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF37 | ✅ | — |
| RF38 | ✅ | Conforme D-02, A3, P-19 |
| RF32 | ✅ | Feedback sem autor (P-44) |
| RF14 (retificação) | ✅ | Não há "reabrir avaliação" (A3); a revisão 09 já retirou esse item |

## Casos atípicos relevantes **[DEC]**

| Caso | Comportamento |
|---|---|
| P4: curso sem professor ativo | Nota fica pendente; admin vincula outro professor |
| P6: `min_evaluations` maior que professores | Impedido na publicação (pendência `teachers`, #304) |
| P9: equipe desclassificada avaliada | Recusado desde #304 |
| P11: nova versão após rascunho | Rascunho continua; finalização só após o prazo, sobre a versão válida |
