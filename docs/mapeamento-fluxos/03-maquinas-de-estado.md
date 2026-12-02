# 03. Máquinas de estado

Enums reais em `apps/*/enums.py` da API. **[IMP]** Rótulos em pt-BR entre parênteses.

## Edição (`EditionStatus`)

```mermaid
stateDiagram-v2
    [*] --> SETUP: POST /api/admin/editions
    SETUP --> SETUP: configurar (cursos, ODS, desafios,<br/>categorias, etapas, critérios, limites)
    SETUP --> [*]: DELETE (sem equipes,<br/>projetos nem resultados)
    SETUP --> PUBLISHED: POST .../publish<br/>(prontidão OK + PDF do edital<br/>+ nenhuma outra publicada)
    PUBLISHED --> CLOSED: POST .../close
    CLOSED --> [*]
```

| Transição | Regra | Erro |
|---|---|---|
| criar | ano/semestre único (RN-ADM-05) | `edition_exists` |
| excluir | só `SETUP` e sem uso | `edition_in_use` |
| publicar | só `SETUP`; pré-condições do RF09 (`GET .../publication-readiness`) | `edition_not_in_setup`, `publication_requirements_not_met` |
| alterar config publicada | limites e etapa travados (só Django admin) | `edition_published`, `team_limits_locked` |
| encerrar | só `PUBLISHED`; irreversível (A5) | `edition_not_published`, `edition_already_closed` |
| escrever em `CLOSED` | sempre bloqueado | `edition_closed` |

## Etapa (`StageKind` e fase calculada)

Tipos: `FORMATION` (formação de equipes, obrigatória, RN-ADM-14), `SUBMISSION` (entrega, pontuada ou não), `FINAL` (apresentação final, nunca pontua).

Fase exibida (`PhaseStatus`, calculada pelas datas): `UPCOMING` → `OPEN` → `FINISHED`.

Campos de entrega (`FieldKind`): `LINK`, `FILE`, `CANVAS`, `SWOT`.

## Equipe (`TeamStatus` + `TeamSituation`)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST /api/teams<br/>(com convites iniciais)
    ACTIVE --> DISBANDED: líder sozinho sai
    ACTIVE --> DISQUALIFIED: Admin desclassifica
    DISQUALIFIED --> ACTIVE: Django admin<br/>"Reverter desclassificação" (A6)
    DISBANDED --> [*]

    state ACTIVE {
        [*] --> sem_situacao: durante a formação
        sem_situacao --> COMPLETE: classify_team_status<br/>(requisitos atendidos)
        sem_situacao --> INCOMPLETE: classify_team_status<br/>(faltou algo)
        INCOMPLETE --> COMPLETE: Django admin<br/>"Reclassificar" (S6)
    }
```

- `REQUIREMENTS_NOT_MET` existe no enum e na revisão 09, mas nunca é gravado ([INC-16](06-inconsistencias.md#inc-16)).
- Equipe `INCOMPLETE` não envia entregas (`team_incomplete`). Equipe `DISQUALIFIED` não envia nem é avaliada (`team_disqualified`).
- Ao desclassificar, o projeto também vira `DISQUALIFIED` (D-05).

## Integrante (`MemberRole`)

`LEADER` ou `MEMBER`, com `active` no vínculo. Ao perder a liderança, o ex-líder continua `MEMBER` ativo (P-24). Existe exatamente um `LEADER` ativo por equipe (RN-ACA-08), exceto no caso de "equipe sem líder", que só surge por intervenção externa ([INC-04](06-inconsistencias.md#inc-04)).

## Convite (`InvitationStatus`)

```mermaid
stateDiagram-v2
    [*] --> PENDING: líder convida<br/>(na criação ou depois)
    PENDING --> ACCEPTED: convidado aceita
    PENDING --> DECLINED: convidado recusa
    PENDING --> CANCELLED: convidado entrou em outra equipe,<br/>equipe lotou, equipe desfeita<br/>ou fim da formação (RN-ACA-37, S9)
    ACCEPTED --> [*]
    DECLINED --> [*]
    CANCELLED --> [*]
```

## Pedido de entrada e pedido de liderança (`RequestStatus`)

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: líder aprova (entrada)<br/>professor do curso aprova (liderança)
    PENDING --> REJECTED: recusa<br/>(liderança exige justificativa)
    PENDING --> CANCELLED: cancelamento automático<br/>(RN-ACA-37) ou fim da formação
    APPROVED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

Pedido de liderança: só com a equipe sem líder ativo **e** com desafio escolhido (`request_leadership.py`). Um pendente por vez (`leadership_request_pending_exists`). **[IMP][REQ]**

## Projeto (`ProjectStatus`)

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: líder escolhe o desafio<br/>(PUT .../project/challenge cria o projeto)
    IN_PROGRESS --> DISQUALIFIED: equipe desclassificada (D-05)
    IN_PROGRESS --> COMPLETED: edição encerrada
    DISQUALIFIED --> IN_PROGRESS: reversão no Django admin
    COMPLETED --> [*]
```

O projeto completo (para entregar) exige desafio, categoria, título e resumo (RN-ACA-02, D-06).

## Entrega por etapa (`DeliveryStatus`)

| Status | Quando |
|---|---|
| `NOT_SUBMITTED` | Etapa aberta ou futura, sem versão |
| `SUBMITTED` | Há ao menos uma versão válida; vale a última antes do prazo efetivo |
| `NOT_DELIVERED` | Prazo efetivo venceu sem versão |

Prazo efetivo = maior entre o fim da etapa (com adiamentos gerais, A1) e a prorrogação da equipe (A2). **[DEC]**

## Avaliação do professor (`EvaluationStatus`)

```mermaid
stateDiagram-v2
    [*] --> DRAFT: PUT .../evaluation (rascunho)
    DRAFT --> DRAFT: editar pontos e feedback
    DRAFT --> FINALIZED: PUT .../evaluation com finalização<br/>(todos os critérios pontuados,<br/>após o prazo da equipe,<br/>até evaluation_ends_at)
    FINALIZED --> FINALIZED: Admin retifica critério<br/>(histórico imutável)
    FINALIZED --> [*]
```

O professor não altera avaliação finalizada (A3/P7). Rascunho não conta na média (P5). **[DEC]**

Erros da avaliação: violação de regra (finalizada, prazo, entrega inválida, equipe não ativa, critério repetido) → `400 validation_error`; pontos fora da faixa → `400 points_out_of_range`; professor sem vínculo com o curso → `403 teacher_not_in_course` (descrição da operação `evaluationsSaveMyEvaluation` no OpenAPI). **[IMP]**

## Nota da etapa (`ScoreStatus`)

```mermaid
stateDiagram-v2
    [*] --> PENDING: menos avaliações finalizadas<br/>que o mínimo da etapa
    PENDING --> DEFINITIVE: atingiu min_evaluations
    [*] --> ZERO_NO_SUBMISSION: apply_zero_scores<br/>(sem entrega no prazo)
    ZERO_NO_SUBMISSION --> PENDING: prorrogação da equipe<br/>(o zero não sobrevive)
    DEFINITIVE --> DEFINITIVE: nova avaliação ou retificação<br/>(recalcula a média)
```

Fórmula (D-02, RN-ADM-26): nota do professor = (Σ pontos ÷ Σ máximos dos critérios) × valor da etapa; nota da etapa = média simples dos professores; nota final = soma das etapas pontuadas (0 a 10).

## Resultado do projeto (`ProjectResult`)

Não há enum de status: o estado vem dos campos `final_score`, `course_rank`, `finalist`, `category_rank`, `award` e `approved_at` (`results/models.py`).

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Calculado: results/calculate<br/>(final_score, course_rank)
    Calculado --> Finalista: finalists<br/>(3 por curso ou lista da comissão)
    Calculado --> NaoFinalista: finalists
    Finalista --> Premiado: awards/calculate<br/>(award 1..3 na categoria)
    Finalista --> SemPosicao: sem categoria ou<br/>sem avaliação externa
    Premiado --> Homologado: results/homologate<br/>(approved_at)
    SemPosicao --> Homologado
    NaoFinalista --> Homologado
    Calculado --> Calculado: notas mudaram →<br/>results_outdated, recalcular
```

Motivos de exclusão do ranking (`ResultExclusionReason`): `DISQUALIFIED`, `NO_CHALLENGE`, `PENDING_SCORE`.

## Avaliação externa (`FinalEvaluationStatus`)

`PENDING` (rascunho, editável) → `EVALUATED` (imutável, `final_evaluation_already_finalized`). Exige formulário publicado (`final_form_not_published`) e finalista na abrangência do avaliador.

## Formulário da etapa final

Rascunho (editável por `PUT .../final-form`) → publicado (`POST .../final-form/publish`). Não pode ser publicado vazio (`final_form_empty`) nem republicado (`final_form_already_published`); com respostas, não pode mudar (`final_form_has_answers`). Perguntas: `SCORE`, `CONCEPT`, `TEXT`.

## Chamado (`SupportTicketStatus`)

```mermaid
stateDiagram-v2
    [*] --> OPEN: acadêmico ou professor abre
    OPEN --> IN_PROGRESS: admin analisa
    OPEN --> RESOLVED: admin atende (com resposta)
    OPEN --> CLOSED: admin recusa (com resposta)
    IN_PROGRESS --> RESOLVED
    IN_PROGRESS --> CLOSED
    RESOLVED --> IN_PROGRESS: reabrir
    RESOLVED --> CLOSED
    CLOSED --> [*]
```

`WAITING_USER` existe no contrato e o código aceita transições para ele (`apps/support/rules.py`, `ALLOWED_STATUS_TRANSITIONS`), mas a orientação é não usar (P-08; revisão 09, RF52). Encerrar (`RESOLVED`/`CLOSED`) exige resposta ao solicitante. Transição inválida → `invalid_status_transition`. **[DEC][IMP]**

## Certificados

Models `CertificateTemplate` e `Certificate` existem, sem rota nem tela. Adiado (D-07). ➖
