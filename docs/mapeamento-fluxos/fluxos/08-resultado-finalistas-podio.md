# Fluxo 08: Resultado, finalistas, pódio e homologação

| Item | Descrição |
|---|---|
| Objetivo | Calcular a nota final, escolher finalistas, apurar o pódio por categoria e homologar |
| Ator | Administrador (tela `/admin/resultado`) |
| Pré-condições | Etapas de entrega avaliadas; edição `PUBLISHED` |
| Pós-condição | Resultado homologado (`approved_at`); pronto para encerrar e ir ao acervo |
| Requisitos | RF15, RF43 (apuração), RF46 · RN-ADM-23, 27, 28 · RN-AVA-09 |

## Ordem real (D-01, P-29, P-30, #230) **[DEC][REQ][IMP]**

```mermaid
flowchart LR
    A["1. Calcular<br/>POST results/calculate<br/>nota final + ranking por curso"] --> B["2. Finalistas<br/>POST finalists<br/>3 por curso ou lista"]
    B --> C["3. Avaliação externa<br/>(fluxo 09)"]
    C --> D["4. Pódio<br/>POST awards/calculate<br/>1º–3º por categoria<br/>na edição inteira"]
    D --> E["5. Homologar<br/>POST results/homologate<br/>(último passo)"]
    A -. "notas mudaram" .-> A
```

## Sequência

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front (/admin/resultado)
    participant API as API
    actor AVA as Avaliadores

    FE->>API: GET /api/admin/editions/{id}/results
    ADM->>FE: Calcular
    FE->>API: POST .../results/calculate
    API->>API: final_score = Σ etapas pontuadas<br/>(todas DEFINITIVE ou ZERO_NO_SUBMISSION)
    API->>API: course_rank com desempate do Art. 24
    API-->>FE: 200 {results, excluded}
    ADM->>FE: Escolher finalistas (automático ou lista)
    FE->>API: POST .../finalists {project_ids?}
    API-->>FE: 200 (course_rank ≤ 3, empate no 3º leva todos)
    Note over ADM,AVA: Formulário final publicado (fluxo 01)<br/>Avaliadores avaliam (fluxo 09)
    ADM->>FE: Calcular pódio
    FE->>API: POST .../awards/calculate
    API->>API: por categoria: média das avaliações EVALUATED,<br/>depois final_score, depois critérios do Art. 24
    API-->>FE: 200 (category_rank, award 1..3)
    ADM->>FE: Homologar
    FE->>API: POST .../results/homologate
    alt nota pendente
        API-->>FE: 409 results_pending_scores
    else notas mudaram desde o cálculo
        API-->>FE: 409 results_outdated
    else pódio não calculado
        API-->>FE: 409 awards_not_calculated
    else ok
        API-->>FE: 200 (approved_at)
        API->>API: notifica (homologação)
    end
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Nota final = soma das etapas de entrega pontuadas; projeto só entra com todas `DEFINITIVE` ou `ZERO_NO_SUBMISSION` | RN-ADM-26, P-30 | — |
| Fora do ranking: desclassificado, sem desafio, nota pendente (lista `excluded`); equipe desfeita não aparece | P-30 | — |
| Desempate: critérios por `tiebreak_order` (padrão "Observância das regras", depois "Clareza e objetividade"); nota do critério em 0–10 por etapa, média dos professores, soma entre etapas; empate total divide a posição | RN-ADM-23, Art. 24 | — |
| Edição sem etapa pontuada | — | `no_scored_stages` |
| Finalistas: 3 primeiros por curso; empate na 3ª leva todos; comissão pode enviar lista | RN-ADM-27, D-01 | `400 validation_error` (lista vazia, repetida ou fora do ranking) |
| Finalista já avaliado externamente não sai da lista | P-29 | `finalist_already_evaluated` |
| Recalcular preserva finalistas ainda classificados | P-30 | — |
| Pódio por categoria **na edição inteira** (até 6 premiados com 2 categorias) | RN-AVA-09, D-01 | — |
| Finalista sem categoria ou sem avaliação externa finalizada fica sem posição | RN-AVA-09 rev. 09 | — |
| Homologar exige cálculo atual, finalistas, pódio e nenhuma nota pendente | #230 | `results_not_calculated`, `no_finalists`, `awards_not_calculated`, `results_outdated`, `results_pending_scores` |
| Homologar duas vezes | — | `results_already_approved` |
| Pontos do aluno na disciplina: não calculados | D-04 | ➖ |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF15 | ✅ | Conforme revisão 09 e D-01 |
| RN-ADM-23 | ✅ | — |
| RN-AVA-09 | ✅ | Homologar com avaliação externa pendente é aceito (DUV-018) |
