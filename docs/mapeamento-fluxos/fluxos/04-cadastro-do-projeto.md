# Fluxo 04: Cadastro do projeto

| Item | Descrição |
|---|---|
| Objetivo | O Líder escolhe o desafio (com ODS e curso herdados), a categoria e os dados do projeto |
| Ator | Líder da equipe |
| Gatilho | Equipe criada, prazo de formação aberto |
| Pré-condições | Equipe `ACTIVE`; ao menos um integrante ativo do curso do desafio |
| Pós-condição | Projeto `IN_PROGRESS` completo (desafio, categoria, título, resumo, objetivo), congelado no fim da formação |
| Requisitos | RF29, RF30, RF50 · RN-ACA-01, 02, 03, 09, 15, 16, 35, 41 |

Tudo acontece **dentro do prazo de formação**: depois dele, desafio, categoria e dados ficam congelados (`409 formation_closed`). **[REQ][IMP]**

## Ordem obrigatória

```mermaid
flowchart LR
    A["1. Desafio<br/>PUT .../project/challenge<br/>(cria o projeto)"] --> B["2. Categoria<br/>PUT .../project/category"]
    A --> C["3. Dados<br/>PUT .../project/details<br/>título · resumo · objetivo"]
    B & C --> D["Projeto completo<br/>(pré-requisito para entregar)"]
```

## Sequência

```mermaid
sequenceDiagram
    autonumber
    actor L as Líder
    participant FE as Front
    participant API as API

    L->>FE: /academico/projeto/novo
    FE->>API: GET /api/teams/{team_id}/project/options
    API-->>FE: desafios elegíveis (cursos dos integrantes ativos) + categorias ativas
    L->>FE: escolhe o desafio
    FE->>API: PUT /api/teams/{team_id}/project/challenge {challenge_id}
    API->>API: formação aberta? desafio ativo e de curso de integrante?
    API-->>FE: 200 (projeto IN_PROGRESS, ODS e curso vinculados)
    L->>FE: escolhe a categoria
    FE->>API: PUT /api/teams/{team_id}/project/category {category_id}
    L->>FE: título, resumo, objetivo
    FE->>API: PUT /api/teams/{team_id}/project/details
    API->>API: título único na edição (sem diferenciar maiúsculas e espaços)
    API-->>FE: 200
    FE->>FE: /academico/projeto
    FE->>API: GET /api/teams/{team_id}/project
```

## Invalidação do desafio

Se o último integrante do curso do desafio sai, a seleção é invalidada e o projeto fica sem desafio até o Líder escolher outro (P-25). Se isso acontecer nas últimas 24h, a equipe ganha a janela de 48h, na qual também pode escolher desafio, categoria e dados (S1). **[DEC][IMP]**

```mermaid
sequenceDiagram
    autonumber
    actor I as Único integrante do curso do desafio
    participant API as API
    actor L as Líder

    I->>API: POST /api/teams/{id}/leave {confirm:true}
    API->>API: curso do desafio sem representante → desafio removido
    alt saída nas últimas 24h e equipe abaixo do mínimo
        API->>API: formation_extended_until = fim + 48h (uma vez)
    end
    API-->>L: notificação TEAM
    L->>API: PUT .../project/challenge (novo desafio elegível)
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Só o Líder altera o projeto | RN-ACA-09 | `not_team_leader` |
| Só na formação (ou janela de 48h) | RN-ACA-15, 16 | `409 formation_closed` |
| Desafio ativo da edição e de curso de integrante ativo | RN-ACA-41 | `400 challenge_not_eligible` |
| ODS e curso vêm do desafio (uma ODS por desafio) | D-03 | — |
| Categoria exige projeto já criado | RF50 | `409 project_not_found` |
| Categoria ativa da edição; pode trocar, não pode limpar | RF50, D-06 | `400 category_not_available` |
| Dados exigem desafio escolhido | RF30 | `409 challenge_not_selected` |
| Título único na edição, ignorando maiúsculas e espaços extras | RN-ACA-03 | `project_title_taken` |
| Projeto completo = desafio + categoria + título + resumo | RN-ACA-02, D-06 | (bloqueia entrega) |
| Acesso ao projeto só para a própria equipe (e admin) | RN-ACA-33 | `project_access_denied` |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF29 | ✅ | ODS e curso herdados automaticamente (revisão 09) |
| RF30 | ✅ | Inclui "objetivo" (revisão 09) |
| RF50 | ✅ | Categoria obrigatória (D-06) |
