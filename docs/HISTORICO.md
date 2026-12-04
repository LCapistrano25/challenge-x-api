# Histórico de atualizações — Desafio X

Registro das mudanças que chegaram à `main` e à homologação, na API, no front e na infra.

## Regras deste arquivo

- **Só cresce:** a entrada nova vai no topo. Entrada antiga não se edita, a não ser para preencher uma vez o commit e o deploy logo depois do merge. Correção vira entrada nova, que cita a anterior.
- **Tudo verificável:** cada entrada cita issue, PR e commit (SHA curto). Sem PR, não entra. A exceção são as operações de dados (recarga de banco, restauração de backup), que citam o backup e o horário.
- **Nada sensível:** nada de senhas, chaves, tokens, conteúdo do `.env`, dados de alunos nem e-mails pessoais. Se precisar citar um segredo, escreva "trocado em DD/MM" e nunca o valor.
- **Uma entrada por entrega:** uma entrega é um merge na `main` que vai para a homologação. Várias PRs da mesma entrega ficam na mesma entrada.
- **Front e infra também entram aqui:** cite as PRs do repositório do front como `challenge-x-frontend#N`.

## Estado atual da homologação

| Repositório | SHA na `main` | Deploy em | Entrada |
|---|---|---|---|
| API | `1cab80a` | 04/12/2026 | [2026-12-04](#2026-12-04--api--rodada-de-sugestões-da-homologação-399) |
| Front | `4232733` | 03/12/2026 | anterior a este registro |

---

## 2026-12-04 — API — Rodada de sugestões da homologação (#399)

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #399 (decisão, itens 1 a 4)
- **PRs:** #400, #401, #402, #403 (branches → `developer`), #404 (`developer` → `main`)
- **Commit na `main`:** `1cab80a`
- **O que mudou:**
  - etapa com descrição para o aluno;
  - chamado com a data da resposta;
  - recado opcional no convite e no pedido de entrada;
  - qualquer integrante ativo registra observação sobre os colegas, e não só o líder.
- **Também foi junto na #404:** correções de ODS (#389, #390), `details` em lista (#393 a #396), `apply_zero_scores` (#330), ZAP no CI (#315) e documentação (#370, #377, #388, #398).
- **Contrato:** mudou, conforme a decisão #399. O que o front precisa ajustar está em `docs/api/mudancas-frontend.md`.
- **Migração:** sim. `editions/0007_stage_description`, `support/0002_ticket_responded_at` e `teams/0006_request_message`: só campos novos com valor padrão, todas reversíveis.
- **Deploy na homologação:** automático (job `deploy`), 04/12/2026
- **Verificação:**
  - CI verde na `developer` e na `main`;
  - suíte local na `developer`: 2680 passed;
  - árvore da `main` idêntica à da `developer`;
  - contrato regenerado idêntico e validado.
- **Como desfazer:** PR de reversão da #404; as migrações voltam com `migrate editions 0006`, `migrate support 0001` e `migrate teams 0005`.
- **Pendências:**
  - telas do front para os itens 1 a 4;
  - recarga do banco da homologação;
  - Refs #399 (itens 5 a 7).

---

## 2026-12-03 — API — Catálogo travado no django-admin

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #384 (decisão)
- **PRs:** #391 (`feat/384-admin-catalogo-travado` → `developer`), #392 (`developer` → `main`)
- **Commit na `main`:** `5f52175`
- **O que mudou:** a ODS e o curso já usados em edição encerrada não mudam de conteúdo pelo `/django-admin` (título, descrição e ícone da ODS; nome do curso). O `clean()` dos models chama as regras de `apps/core/rules.py`. Ativar, inativar e reenviar o mesmo valor continuam permitidos.
- **Contrato:** sem mudança (usa os códigos `sdg_in_use` e `course_in_use`, que já existiam)
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 03/12/2026
- **Verificação:** CI verde na `main` (lint e testes)
- **Como desfazer:** reverter a #392 com uma PR nova `developer` → `main`
- **Pendências:** nenhuma

---

<!-- MODELO — copie acima da última entrada

## AAAA-MM-DD — API|Front|Infra — título curto

- **Repositório:** API | Front | Infra
- **Tipo:** feat | fix | refactor | infra | dados
- **Issue:** #N (e a issue de decisão, se mudou o contrato)
- **PRs:** #N (branch → `developer`), #N (`developer` → `main`)
- **Commit na `main`:** `sha curto`
- **O que mudou:** uma ou duas frases do ponto de vista de quem usa
- **Contrato:** sem mudança | mudou (issue de decisão #N, campos/rotas afetados)
- **Migração:** não | sim (`app/NNNN_nome`), reversível? sim/não
- **Deploy na homologação:** automático | manual, DD/MM/AAAA
- **Verificação:** CI, teste manual feito, o que foi conferido
- **Como desfazer:** PR de reversão, migração reversa, backup usado
- **Pendências:** Refs #N | nenhuma
-->
