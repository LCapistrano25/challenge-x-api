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
| API | `5f52175` | 03/12/2026 | [2026-12-03](#2026-12-03--api--catálogo-travado-no-django-admin) |
| Front | `4232733` | 03/12/2026 | anterior a este registro |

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
