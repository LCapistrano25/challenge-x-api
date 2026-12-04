# Fluxo 09: Avaliação externa

| Item | Descrição |
|---|---|
| Objetivo | Avaliadores externos avaliam os finalistas da sua abrangência pelo formulário da etapa final |
| Atores | Avaliador Externo; Administrador (preparação) |
| Pré-condições | Avaliador ativo, vinculado à edição `PUBLISHED`; formulário final publicado; finalistas escolhidos |
| Pós-condição | Avaliações `EVALUATED` que alimentam só o pódio |
| Requisitos | RF11, RF12, RF41, RF42, RF43 · RN-AVA-01 a 11 · RN-ADM-28 |

## Preparação pelo administrador

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front
    participant API as API

    ADM->>FE: /admin/avaliadores/novo
    FE->>API: POST /api/auth/external-evaluators {name, email, password, institution}
    API-->>FE: 201 {user_id}
    FE->>API: POST /api/admin/editions/{id}/evaluators {evaluator_id, course_id?}
    Note right of API: course_id nulo = todos os cursos
    ADM->>FE: /admin/avaliacao-final
    FE->>API: PUT /api/admin/editions/{id}/final-form (perguntas)
    FE->>API: POST /api/admin/editions/{id}/final-form/publish
```

## Avaliação

```mermaid
sequenceDiagram
    autonumber
    actor AVA as Avaliador
    participant FE as Front
    participant API as API

    AVA->>FE: /login (e-mail e senha)
    FE->>API: POST /api/auth/sessions/password
    API-->>FE: 200 (só se vinculado à edição PUBLISHED)
    AVA->>FE: /avaliador
    FE->>API: GET /api/evaluator/finalists
    API-->>FE: finalistas da abrangência, PENDING/EVALUATED (sem notas internas)
    AVA->>FE: /avaliador/projetos/:projectId
    FE->>API: GET /api/evaluator/finalists/{pid}/final-evaluation
    AVA->>FE: /avaliador/projetos/:projectId/avaliar
    FE->>API: PUT .../final-evaluation {status: PENDING, comment, answers}
    AVA->>FE: concluir
    FE->>API: PUT .../final-evaluation {status: EVALUATED, comment, answers}
    API-->>FE: 200 (imutável)
    AVA->>FE: /avaliador/avaliacoes
```

## Regras

| Regra | Fonte | Erro |
|---|---|---|
| Login só com vínculo à edição `PUBLISHED` | RN-AVA-02, P-41 | `403 reviewer_not_in_current_edition` |
| Uma abrangência por avaliador e edição | RF11 | `evaluator_already_linked` |
| Painel só com formulário publicado e edição não encerrada | RF42 | `final_form_not_published` |
| Só finalistas da abrangência | RN-AVA-03 | `404 not_found` |
| Sem acesso a notas internas | RN-AVA-05 | — |
| Uma avaliação por finalista | RN-AVA-06 | — |
| SCORE: valor entre 0 e o máximo; CONCEPT e TEXT: texto | RF43 | `400 validation_error` |
| `EVALUATED` exige todas as respostas e fica imutável | RN-AVA-07, rev. 09 | `final_evaluation_already_finalized` |
| Não altera a nota acadêmica | RN-AVA-08 | — |
| Formulário: não publica vazio, não republica, não muda com respostas | RF12 | `final_form_empty`, `final_form_already_published`, `final_form_has_answers` |
| Após o encerramento o avaliador não acessa | RN-AVA-11 rev. 09 | `403` no login |

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF11, RF12 | ✅ | — |
| RF41, RF42, RF43 | ✅ | — |
| RN-AVA-10 | 🟡 | O painel indica pendentes, mas nada obriga a concluir antes de homologar (aceito, DUV-018) |
| RN-AVA-11 | 🟡 | Login bloqueado após encerrar; uma sessão já aberta ainda mostra o formulário editável ([INC-09](../06-inconsistencias.md#inc-09)) |
