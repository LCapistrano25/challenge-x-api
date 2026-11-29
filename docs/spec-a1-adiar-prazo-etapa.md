# A1 — Adiar o prazo de uma etapa publicada

Parte da #217. Desenho aprovado em 29/11/2026. Decisão: #333.

## Objetivo

O admin adia pelo painel o prazo de uma etapa para todas as equipes, **antes de o prazo atual vencer**. Hoje a API recusa (`edition_published`) e o ajuste só existe no Django admin.

Fora do objetivo: reabrir prazo vencido, antecipar datas, mudar qualquer outro campo da etapa, notificar equipes, listar o histórico pela API.

## Caminhos considerados

1. **Rota própria (escolhido):** regra clara, justificativa guardada, usável pelo painel. Custa mudança de contrato e uma tabela.
2. Liberar o `PATCH` da etapa publicada só para datas: menos rota, mas a mesma chamada com regras diferentes por status e sem justificativa.
3. Ação no Django admin: sem mudar contrato, mas o painel não faz.

## Rota

`POST /api/admin/stages/{stage_id}/deadline-extensions`, só ADMIN.

Corpo (estrito):

| Campo | Obrigatório | Regra |
|---|---|---|
| `ends_at` | sim | depois do `ends_at` atual |
| `evaluation_ends_at` | não | só em etapa pontuada; depois do atual |
| `reason` | sim | não pode ser só espaços |

Resposta 201: `id`, `stage_id`, `previous_ends_at`, `ends_at`, `previous_evaluation_ends_at`, `evaluation_ends_at`, `reason`, `granted_by`, `granted_at`.

| Situação | Resposta |
|---|---|
| Sem permissão | 401 / 403 |
| Etapa inexistente | 404 |
| Edição em configuração | 409 `edition_not_published` (use o `PATCH`) |
| Edição encerrada | 409 `edition_closed` |
| Prazo atual já vencido | 409 `stage_deadline_closed` |
| Data não adia, `evaluation_ends_at` ficaria antes do fim das entregas, ou etapa não pontuada com `evaluation_ends_at` | 400 `validation_error` |

Pode haver mais de um adiamento por etapa; cada um é uma linha do histórico. Vale para qualquer tipo de etapa (formação, entrega, final).

## Persistência

Model `StageDeadlineExtension` em `editions`: os campos da resposta, `stage` e `granted_by` com `PROTECT`, constraints para `ends_at > previous_ends_at` e justificativa preenchida. Só consulta no Django admin. Escrita em `editions/use_cases/extend_stage_deadline.py`, atômica, travando a etapa.

## Correção junto: prorrogação de equipe

Hoje a prorrogação da equipe substitui o prazo da etapa mesmo quando é mais cedo. Passa a valer **o maior** entre `stage.ends_at` e a prorrogação, em `projects/selectors.py` e `evaluations/selectors.py`.

## Testes

Um por linha da tabela de respostas, um por constraint, sucesso com e sem `evaluation_ends_at`, segundo adiamento, e equipe com prorrogação menor que o novo prazo (envio e avaliação). Respostas conferidas contra o contrato.

## Entrega

Issue de decisão → PR com `gen_openapi.py`, YAML regenerado e `mudancas-frontend.md` → implementação. Atualizar a linha A1 de `casos-atipicos.md`.
