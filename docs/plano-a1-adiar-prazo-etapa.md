# A1 — Adiar o prazo de uma etapa publicada: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O admin adia pelo painel o prazo de uma etapa publicada, antes de ele vencer, para todas as equipes.

**Architecture:** Rota nova em `editions`, com caso de uso atômico que grava o histórico em `StageDeadlineExtension` e atualiza as datas da etapa. Os dois selectors de prazo passam a usar o maior entre o prazo da etapa e a prorrogação da equipe.

**Tech Stack:** Django 6.1, DRF, PostgreSQL, pytest, uv.

**Spec:** `docs/spec-a1-adiar-prazo-etapa.md` (decisão: #333)

## Global Constraints

- Contrato primeiro: editar `docs/api/gen_openapi.py`, nunca o YAML. DBML só por `gen_dbml.py`.
- Código em inglês; `verbose_name`, mensagens, docstrings e commits em português.
- Commits `tipo(app): descrição`, terminando em `Refs #333`, **sem** `Co-Authored-By`.
- FK com `PROTECT`, `related_name` explícito, constraints no `Meta` com nome em inglês.
- Escrita em `use_cases/`, argumentos nomeados, `@transaction.atomic`; view sem regra.
- Um teste por constraint e por regra. Sem push nem PR sem pedido do dono.

## Review Focus

- Etapa de edição publicada **ainda não iniciada**: o adiamento é aceito.
- Datas exatamente iguais às atuais: 400, não conta como adiamento (task 2).
- `ends_at` novo igual ou depois do `evaluation_ends_at` atual sem informar o novo: 400 com a chave `evaluation_ends_at` (task 2).
- Prazo que venceu entre abrir a tela e enviar: 409 `stage_deadline_closed` (task 2).
- Equipe com prorrogação menor que o novo prazo: envia e é tratada pelo prazo novo (task 3).

---

### Task 1: Contrato

**Files:**
- Modify: `docs/api/gen_openapi.py` (schemas perto de `SC["StageUpdate"]`; operação depois de `editionsUpdateStage`)
- Modify: `docs/api/openapi.yaml` (gerado)
- Modify: `docs/api/mudancas-frontend.md` (seção nova `## 12. Adiar o prazo de uma etapa publicada (#333)`, antes do "Checklist rápido")

**Interfaces:**
- Produces: schemas `StageDeadlineExtensionWrite` e `StageDeadlineExtension`; operação `editionsExtendStageDeadline`.

- [ ] **Step 1: Schemas**
  - `StageDeadlineExtensionWrite` (`strict=True`, obrigatórios `ends_at`, `reason`): `ends_at` `DT`, `evaluation_ends_at` `nul(DT)`, `reason` `TXT(minLength=1)`.
  - `StageDeadlineExtension` (todos obrigatórios): `id`, `stage_id`, `previous_ends_at` `DT`, `ends_at` `DT`, `previous_evaluation_ends_at` `nul(DT)`, `evaluation_ends_at` `nul(DT)`, `reason`, `granted_by` `INT`, `granted_at` `DT`.
- [ ] **Step 2: Operação** `op("post", "/api/admin/stages/{stage_id}/deadline-extensions", "editionsExtendStageDeadline", "editions", "Adiar o prazo de uma etapa publicada", ["RF07", "RF14"], ["ADMIN"], ...)` com `params=["StageId"]`, `ok_code="201"`, `errs=["404"]`, `conflicts=[("edition_not_published", "Somente edições publicadas têm o prazo adiado por esta rota."), CLOSED, ("stage_deadline_closed", "O prazo da etapa já venceu e não pode ser adiado.")]`, sem `pend`. Regras: as da tabela da spec. Na regra do `editionsUpdateStage`, citar a rota nova ao lado do RF14.
- [ ] **Step 3: Regra da prorrogação de equipe** — em `projectsCreateDeadlineExtension`, trocar "os envios e a nota zero passam a usar o novo prazo" por "vale o maior entre o prazo da etapa e a prorrogação".
- [ ] **Step 4: Gerar e validar**

```powershell
uv run python docs/api/gen_openapi.py
uv run --with jsonschema python docs/api/validate_openapi.py docs/api/openapi.yaml
```

Esperado: sem erro; `git diff` do YAML só com a rota, os schemas e as duas regras.

- [ ] **Step 5: Commit** `docs(editions): contrato do adiamento de prazo de etapa publicada`

---

### Task 2: Model, caso de uso e rota

**Files:**
- Modify: `apps/editions/models/stage.py`, `apps/editions/models/__init__.py`, `apps/editions/rules.py`, `apps/editions/exceptions.py`, `apps/editions/serializers.py`, `apps/editions/views.py`, `apps/editions/urls.py`, `apps/editions/admin.py`, `apps/editions/factories.py`, `docs/modelagem/desafio-x.dbml` (gerado)
- Create: `apps/editions/use_cases/extend_stage_deadline.py`, `apps/editions/migrations/0005_*.py`
- Test: `apps/editions/tests/test_extend_stage_deadline.py`

**Interfaces:**
- Consumes: schemas da task 1.
- Produces:
  - `StageDeadlineExtension` (`stage` FK `related_name="stage_extensions"`, `previous_ends_at`, `ends_at`, `previous_evaluation_ends_at` e `evaluation_ends_at` nulos, `reason`, `granted_by` FK User `related_name="granted_stage_extensions"` limitado a ADMIN, `granted_at` default `timezone.now`).
  - Constraints: `stage_extension_postpones_end` (`ends_at > previous_ends_at`), `stage_extension_has_reason` (`reason` diferente de vazio).
  - `StageDeadlinePassed(EditionError)`, `code = "stage_deadline_closed"`.
  - `ensure_stage_deadline_can_be_extended(stage, *, ends_at, evaluation_ends_at) -> None`.
  - `extend_stage_deadline(*, actor, stage, ends_at, reason, evaluation_ends_at=None) -> StageDeadlineExtension`.

- [ ] **Step 1: Testes que falham** (fixture: `StageFactory(edition__status=EditionStatus.PUBLISHED)`; `later = stage.ends_at + timedelta(days=2)`; chamadas pela API em `/api/admin/stages/{id}/deadline-extensions`)

| Teste | Preparo | Esperado |
|---|---|---|
| `test_adia_e_guarda_historico` | corpo `ends_at=later`, `reason="Calendário"` | 201; `mismatches(data, schema("StageDeadlineExtension")) == []`; etapa com `ends_at == later`; `previous_ends_at` é o antigo; `evaluation_ends_at` inalterado; `granted_by` é o admin |
| `test_adia_tambem_o_fim_da_avaliacao` | `later` depois do `evaluation_ends_at` atual, com novo `evaluation_ends_at = later + 5 dias` | 201; etapa com as duas datas |
| `test_segundo_adiamento_acumula_historico` | duas chamadas | 2 registros; o `previous_ends_at` do segundo é o `ends_at` do primeiro |
| `test_etapa_ainda_nao_iniciada` | `starts_at` no futuro | 201 |
| `test_formacao_sem_avaliacao` | trait `formation=True` | 201; `evaluation_ends_at` nulo |
| `test_data_que_nao_adia` | `ends_at` igual ao atual; depois, um dia antes | 400, `details.ends_at` |
| `test_avaliacao_ficaria_antes_das_entregas` | `ends_at = evaluation_ends_at` atual, sem novo | 400, `details.evaluation_ends_at` |
| `test_avaliacao_que_nao_adia` | novo `evaluation_ends_at` igual ao atual | 400, `details.evaluation_ends_at` |
| `test_avaliacao_em_etapa_nao_pontuada` | formação com `evaluation_ends_at` | 400, `details.evaluation_ends_at` |
| `test_justificativa_em_branco` | `reason="   "` | 400, `details.reason` |
| `test_campo_extra_recusado` | corpo com `starts_at` | 400, `details.starts_at` |
| `test_prazo_vencido` | `starts_at` e `ends_at` no passado | 409 `stage_deadline_closed` |
| `test_edicao_em_configuracao` | `EditionStatus.SETUP` | 409 `edition_not_published` |
| `test_edicao_encerrada` | `EditionStatus.CLOSED` | 409 `edition_closed` |
| `test_so_admin` | professor; sem sessão | 403; 401 |
| `test_etapa_inexistente` | id 999999 | 404 |
| `test_constraints_do_historico` | `create` com `ends_at <= previous_ends_at`; outro com `reason=""` | `IntegrityError` com o nome da constraint |

Em todo caso de recusa, conferir que `ends_at` da etapa não mudou e que não há registro.

- [ ] **Step 2: Rodar** `uv run pytest apps/editions/tests/test_extend_stage_deadline.py -q` — esperado: falha (rota e model inexistentes).
- [ ] **Step 3: Model e migração** (`uv run python manage.py makemigrations editions`). Docstring citando RF07 e #333. Não passa de 5 models por arquivo: fica em `stage.py`.
- [ ] **Step 4: Regra e caso de uso.** Ordem: `ensure_actor_is_admin`; travar a edição (`select_for_update`); `ensure_edition_not_closed`; edição não publicada levanta `EditionNotPublished("Somente edições publicadas têm o prazo adiado por esta rota.")`; travar a etapa; regra; criar o registro com `full_clean()`; salvar a etapa com `update_fields=["ends_at", "evaluation_ends_at", "updated_at"]`. A regra: `timezone.now() > stage.ends_at` levanta `StageDeadlinePassed("O prazo da etapa já venceu e não pode ser adiado.")`; erros de data acumulam em `ValidationError` com as chaves `ends_at` e `evaluation_ends_at`; a avaliação resultante (nova ou atual) precisa ser posterior ao novo `ends_at`.
- [ ] **Step 5: API.** `StageDeadlineExtensionWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer)` com `StageDateTimeField` e `StrictCharField`; serializer de saída; view `StageDeadlineExtensionView` (`IsAdmin`, `JSONParser`, só `post`); rota `stages/<int:stage_id>/deadline-extensions`, nome `stage-deadline-extensions`.
- [ ] **Step 6: Django admin** — `StageDeadlineExtension` registrado com `ReadOnlyMixin` (`list_display = ("stage", "previous_ends_at", "ends_at", "granted_by", "granted_at")`). Factory `StageDeadlineExtensionFactory`.
- [ ] **Step 7: Verificar**

```powershell
uv run pytest apps/editions -q
uv run python docs/modelagem/gen_dbml.py
uv run python manage.py makemigrations --check --dry-run
```

Esperado: tudo passa; `No changes detected`.

- [ ] **Step 8: Commit** `feat(editions): adiar o prazo de uma etapa publicada`

---

### Task 3: Prorrogação de equipe vale o maior prazo

**Files:**
- Modify: `apps/projects/selectors.py` (`get_submission_deadline`), `apps/evaluations/selectors.py` (`list_teacher_rows`, linha do `deadline`), `docs/casos-atipicos.md` (linha A1 e "Ordem sugerida")
- Test: `apps/projects/tests/test_selectors.py`, `apps/evaluations/tests/test_scores_api.py` ou o arquivo que já testa `list_teacher_rows`

**Interfaces:**
- Consumes: nada novo.
- Produces: `get_submission_deadline(project, stage) -> datetime` = `max(stage.ends_at, extension.ends_at)`.

- [ ] **Step 1: Testes que falham**
  - `test_prazo_da_etapa_adiada_vence_prorrogacao_menor`: etapa com `ends_at = agora + 5 dias`, `DeadlineExtensionFactory(ends_at=agora + 1 dia)`; `assert get_submission_deadline(project, stage) == stage.ends_at`.
  - `test_painel_do_professor_usa_o_maior_prazo`: etapa com `ends_at = agora + 5 dias`, prorrogação `agora - 1 hora`, sem versão; `deliverable == DeliveryStatus.NOT_SUBMITTED`.
- [ ] **Step 2: Rodar os dois** — esperado: falham.
- [ ] **Step 3: Aplicar o `max`** nos dois pontos e atualizar as docstrings.
- [ ] **Step 4: Atualizar o documento:** A1 vira `**Corrigido (#333):**` com a rota; "Ordem sugerida" deixa A3, A4 e A5.
- [ ] **Step 5: Suíte completa e lint**

```powershell
uv run pytest -q
uv run ruff check apps docs
uv run ruff format --check apps docs
```

Esperado: tudo passa.

- [ ] **Step 6: Commit** `fix(projects): prorrogação de equipe nunca encurta o prazo da etapa`
