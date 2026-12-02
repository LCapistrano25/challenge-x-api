# Fluxo 01: Preparação da edição

| Item | Descrição |
|---|---|
| Objetivo | Configurar uma edição do zero e publicar o edital |
| Ator | Administrador |
| Gatilho | Novo semestre letivo |
| Pré-condições | Admin autenticado em `/admin/login`; domínios, cursos e ODS cadastrados no catálogo global |
| Pós-condição | Edição `PUBLISHED`, configuração congelada, edital público em PDF |
| Requisitos | RF02, RF03, RF04, RF05, RF06, RF07, RF08, RF09, RF11, RF12, RF47, RF48, RF49 · RN-ADM-02, 05 a 22 |

## Visão geral

```mermaid
flowchart TD
    A["Catálogo global<br/>domínios · cursos · ODS<br/>(RF02 RF03 RF04)"] --> B["Criar edição<br/>ano/semestre → SETUP<br/>(RF47)"]
    B --> C["Limites da equipe<br/>min/max (RF48)"]
    B --> D["ODS habilitadas<br/>na edição (RF04)"]
    D --> E["Desafios<br/>curso + ODS (RF05)"]
    B --> F["Categorias (RF49)"]
    B --> G["Critérios e rubricas<br/>+ ordem de desempate (RF06)"]
    B --> H["Etapas<br/>FORMATION · SUBMISSION · FINAL<br/>(RF07)"]
    G & H --> I["Critérios por etapa<br/>peso 10 (RF08)"]
    C & E & F & I --> J{"Prontidão para publicar<br/>GET publication-readiness"}
    J -- pendências --> B
    J -- ok --> K["Publicar com PDF do edital<br/>→ PUBLISHED (RF09)"]
    K --> L["Avaliadores externos<br/>e formulário final<br/>(RF11 RF12)"]
```

## Diagrama de sequência

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front (/admin/*)
    participant API as API
    participant DB as PostgreSQL

    ADM->>FE: /admin/cursos-professores (Cursos e domínios)
    FE->>API: POST /api/admin/email-domains
    FE->>API: POST /api/admin/courses (term_count 8 ou 10)
    ADM->>FE: /admin/ods-desafios
    FE->>API: POST /api/admin/sdgs (número 1–17)

    ADM->>FE: /admin/edicoes → nova edição
    FE->>API: POST /api/admin/editions {year, semester}
    API->>DB: Edition(status=SETUP)
    API-->>FE: 201
    Note over API,DB: Não há pré-carga de critérios<br/>e categorias (INC-05)

    FE->>API: PATCH /api/admin/editions/{id} (min/max integrantes)
    FE->>API: PUT /api/admin/editions/{id}/sdgs
    FE->>API: POST /api/admin/editions/{id}/challenges
    FE->>API: POST /api/admin/editions/{id}/categories
    ADM->>FE: /admin/criterios-rubricas
    FE->>API: POST /api/admin/editions/{id}/criteria
    ADM->>FE: /admin/etapas/nova
    FE->>API: POST /api/admin/editions/{id}/stages
    ADM->>FE: /admin/criterios-rubricas/pontuacoes
    FE->>API: PUT /api/admin/stages/{stage_id}/criteria

    ADM->>FE: /admin/preparar-edicao
    FE->>API: GET /api/admin/editions/{id}/publication-readiness
    API-->>FE: lista de pendências
    alt sem pendências
        ADM->>FE: anexa PDF e publica
        FE->>API: POST /api/admin/editions/{id}/publish (multipart)
        API->>DB: status=PUBLISHED, regulation_url
        API-->>FE: 200
    else pendências
        API-->>FE: 409 publication_requirements_not_met
    end
```

## Passo a passo

| # | Passo | Tela | Endpoint | Regras principais |
|---|---|---|---|---|
| 1 | Cadastrar domínio institucional | `/admin/cursos-professores` | `POST /api/admin/email-domains` | Normaliza para minúsculas; único (`email_domain_taken`); perfil só `STUDENT` ou `TEACHER`. O domínio define o papel no login Microsoft (`accounts/rules.py`) |
| 2 | Cadastrar curso | `/admin/cursos-professores` | `POST /api/admin/courses` | Nome único (`course_name_taken`); `term_count` ∈ {8, 10}; curso em uso só inativa (`course_in_use`) |
| 3 | Cadastrar ODS | `/admin/ods-desafios` | `POST /api/admin/sdgs` | Número 1–17, único (`sdg_number_taken`); em uso só inativa (`sdg_in_use`) |
| 4 | Criar edição | `/admin/edicoes` | `POST /api/admin/editions` | (ano, semestre) único (`edition_exists`); semestre 1 ou 2; nasce `SETUP` |
| 5 | Limites | `/admin/edicoes/:editionId` | `PATCH /api/admin/editions/{id}` | 1 ≤ mín ≤ máx; padrão 3–5 [REQ]; travados após publicar (`team_limits_locked`) |
| 6 | Habilitar ODS | `/admin/ods-desafios` | `PUT /api/admin/editions/{id}/sdgs` | Só ODS ativas; ODS usada por desafio não sai |
| 7 | Desafios | `/admin/ods-desafios` | `POST /api/admin/editions/{id}/challenges` | Curso ativo; ODS ativa e habilitada; uma ODS por desafio (D-03); em edição publicada exige professores ≥ `min_evaluations` (#317) |
| 8 | Categorias | `/admin/edicoes/:editionId` | `POST /api/admin/editions/{id}/categories` | Nome único na edição (`category_name_taken`); usada só desativa (`category_in_use`) |
| 9 | Critérios | `/admin/criterios-rubricas` | `POST /api/admin/editions/{id}/criteria` | Nome único; `tiebreak_order` único (`tiebreak_order_taken`). Padrão Art. 24: critério 1 depois critério 4 |
| 10 | Etapas | `/admin/etapas/nova` | `POST /api/admin/editions/{id}/stages` | `ends_at > starts_at`; ordem única; pontuada exige `max_score` e `evaluation_ends_at > ends_at`; `FINAL` não pontua; campos LINK/FILE/CANVAS/SWOT; formatos e tamanho só para FILE |
| 11 | Critérios por etapa | `/admin/criterios-rubricas/pontuacoes` | `PUT /api/admin/stages/{id}/criteria` | Só etapa pontuada; máximo > 0, padrão 10, funciona como peso (D-02); soma não precisa igualar a etapa |
| 12 | Conferir prontidão | `/admin/preparar-edicao` | `GET .../publication-readiness` | Só `SETUP` |
| 13 | Publicar | `/admin/preparar-edicao` | `POST .../publish` | Ver pré-condições abaixo; congela etapas, critérios por etapa e limites |
| 14 | Avaliadores externos | `/admin/avaliadores/novo` | `POST /api/auth/external-evaluators` → `POST .../evaluators` | E-mail único, sem restrição de domínio; uma abrangência por avaliador e edição (`evaluator_already_linked`) |
| 15 | Formulário final | `/admin/avaliacao-final` | `PUT` e `POST .../final-form/publish` | Perguntas SCORE (máx > 0), CONCEPT, TEXT; não publica vazio |

### Pré-condições para publicar (RF09, revisão 09)

Cursos ativos · ODS habilitadas · desafios · categorias · limites · critérios · etapas pontuadas somando **10,00** · critérios vinculados a cada etapa pontuada · em cada curso com desafio, professores ativos ≥ `min_evaluations` · nenhuma outra edição publicada.

Pendências conferidas por `publication_pending` (`apps/editions/rules.py`): `published_edition`, `courses`, `sdgs`, `challenges`, `categories`, `criteria`, `team_limits`, `stages`, `stage_criteria`, `teachers`. **[IMP]**

A etapa `FORMATION` é obrigatória pela RN-ADM-14, mas **não está** entre as pendências: o código só impede duas etapas de formação (`ensure_formation_stage_is_unique`). Uma edição pode ser publicada sem formação ([INC-13](../06-inconsistencias.md#inc-13)).

## Exceções

| Situação | Resposta |
|---|---|
| Ano/semestre repetido | `409 edition_exists` |
| Editar configuração após publicar | `409 edition_published` |
| Alterar limites após publicar | `409 team_limits_locked` |
| Publicar com pendência | `409 publication_requirements_not_met` |
| Publicar edição que não está em `SETUP` | `409 edition_not_in_setup` |
| Excluir edição com uso | `409 edition_in_use` |
| Excluir critério ligado a etapa | `409 criterion_linked_to_stage` |
| Alterar critério com avaliações iniciadas | `409 criterion_in_use_by_evaluations` |
| Armazenamento do PDF indisponível | `503 storage_unavailable` |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF02 | ✅ | Revisão 09 restaurou o requisito |
| RF03, RF04, RF05 | ✅ | RF04 tem extra: ODS habilitadas por edição |
| RF06 | 🟡 | CRUD completo; **sem pré-carga** dos 7 critérios ([INC-05](../06-inconsistencias.md#inc-05)) |
| RF07, RF08 | ✅ | Conforme D-02 (peso 10, nota proporcional) |
| RF09 | ✅ | Prontidão + PDF + uma publicada por vez |
| RF11, RF12 | ✅ | — |
| RF47 | ✅ | Inclui exclusão em `SETUP` (regra 5 da revisão 09) |
| RF48 | ✅ | — |
| RF49 | 🟡 | CRUD completo; **sem pré-carga** das 2 categorias ([INC-05](../06-inconsistencias.md#inc-05)) |

## Ajustes após publicar

- Etapa publicada: só adiamento de prazo (`POST /api/admin/stages/{id}/deadline-extensions`, ver [fluxo 05](05-entregas.md)). Outras mudanças só no Django admin. **[DEC]**
- Desafio novo em edição publicada exige professores suficientes no curso. **[IMP]**
