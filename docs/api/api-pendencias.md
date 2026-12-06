# Pendências da API — Projeto X (Desafio X)

**Referência oficial:** DBML atualizado em 23/10/2026 (nomes em inglês, com `support_ticket` e `notification`).
**Fontes cruzadas:** requisitos funcionais (Administrador, Acadêmico, Professor, Avaliador, Público), documento de arquitetura dos apps e contrato das rotas de autenticação e usuários.
**Especificação relacionada:** `openapi.yaml` (OpenAPI 3.1.0). Cada operação aponta para estas pendências em `x-pendencias`.
**Regra:** nenhum item abaixo altera o modelo. Cada um aguarda decisão. As sugestões são apenas opções para revisão.

**Severidade**
- **Alta**: impede definir ou implementar o endpoint (ou a migration) sem decisão.
- **Média**: o endpoint pode ser definido com uma suposição, que precisa ser confirmada.
- **Baixa**: clareza, nomenclatura ou documentação.

---

## Resumo

| ID | Tema | Severidade | Afeta |
|---|---|---|---|
| P-01 | `users` sem os campos nativos do Django — **resolvida** | Alta | `accounts`, 1ª migration |
| P-02 | Contrato de auth com valores e campos fora do DBML — **resolvida** | Média | `accounts` |
| P-03 | Expiração por inatividade × JWT de 7 dias — **resolvida** | Média | `accounts` |
| P-04 | Professor define o próprio escopo de avaliação — **resolvida** | Alta | `accounts`, `evaluations` |
| P-05 | Criação de avaliador externo sem vínculo à edição — **resolvida** | Média | `accounts`, `evaluations` |
| P-06 | Status de chamado divergentes — **resolvida** | Alta | `support` |
| P-07 | Justificativa de recusa e histórico do chamado — **resolvida** | Média | `support` |
| P-08 | `WAITING_USER` sem canal de resposta do usuário — **resolvida** | Média | `support` |
| P-09 | Tipo de solicitação e prioridade do chamado — **resolvida** | Baixa | `support` |
| P-10 | Quem abre e quem atende chamados — **resolvida** | Média | `support` |
| P-11 | Nomes de campos do chamado na API — **resolvida** | Baixa | `support` |
| P-12 | Regra de `resolved_at` — **resolvida** | Baixa | `support` |
| P-13 | Notificação de convite por e-mail sem usuário | Média | `teams`, notificações |
| P-14 | Formato do `link` da notificação — **resolvida** | Baixa | notificações |
| P-15 | Ação de exclusão das FKs novas — **resolvida** | Baixa | `support`, notificações |
| P-16 | Transição para `IN_PROGRESS` da edição — **resolvida** | Média | `editions` |
| P-17 | "Código/sigla" do curso × `slug` | Baixa | `core` |
| P-18 | Conteúdo da pré-carga da edição | Média | `editions` (seed) |
| P-19 | Prazo de avaliação dos professores | Alta | `editions`, `evaluations` |
| P-20 | Etapa `FINAL` pontuada | Baixa | `editions` |
| P-21 | Ajustes pontuais (RF14) sem persistência | Alta | `editions`, `evaluations` |
| P-22 | Desclassificação sem data e responsável — **resolvida** | Média | `teams` |
| P-23 | Equipe incompleta (RF51) × `team_qualification` — **resolvida** | Alta | `teams`, `projects` |
| P-24 | RF28 × RF40 sobre o ex-líder — **resolvida** | Baixa | `teams` |
| P-25 | `project` com campos NOT NULL × fluxo RF29/RF30 — **resolvida** | Alta | `projects` |
| P-26 | Transições de `project_status` — **resolvida** | Média | `projects` |
| P-27 | Status de entrega e nota zero automática — **resolvida** | Média | `projects`, `evaluations` |
| P-28 | Visibilidade pública do acervo | Baixa | `results` |
| P-29 | Seleção de finalistas sem requisito — **resolvida** | Alta | `results`, `evaluations` |
| P-30 | Nota final, ranking e premiação — **resolvida** | Alta | `results` |
| P-31 | Fórmula da pontuação individual — **resolvida** | Alta | `results` |
| P-32 | Banca do avaliador externo — **resolvida** | Média | `evaluations` |
| P-33 | Significado de `PARTIAL` em `stage_score` | Baixa | `evaluations` |
| P-34 | Tipos de certificado incompletos | Média | `results` |
| P-35 | Notícias e canal de dúvidas sem tabela | Baixa | painel público |
| P-36 | Referências quebradas nos requisitos | Baixa | documentação |
| P-37 | Formato padrão de erro — **resolvida** | Média | todos |
| P-38 | Paginação das listagens — **resolvida** | Baixa | listagens |
| P-39 | Decimais serializados como string — **resolvida** | Baixa | notas e pontuações |
| P-40 | 400 × 422 para erros de validação — **resolvida** | Baixa | todos |
| P-41 | Definição de "edição vigente" — **resolvida** | Média | `public`, `teams`, `auth` |
| P-42 | Campo `profile_completed` na sessão Microsoft — **resolvida** | Média | `auth` |
| P-43 | Formato multipart dos uploads — **resolvida** | Média | `editions`, `projects`, `results` |
| P-44 | Anonimato do professor nos feedbacks — **resolvida** | Média | `evaluations` |
| P-45 | Confirmação explícita no encerramento da edição | Baixa | `editions` |
| P-46 | Emissão de certificados e endpoints de resultados ausentes | Alta | `results` |
| P-47 | Campos de entrega Canvas e SWOT: modelos fixos e escopo | Média | `editions`, `projects` |

---

## 1. Autenticação e usuários

### P-01 — `users` sem os campos nativos do Django · Alta
- **Decisão anterior:** os campos nativos do modelo de usuário do Django podem permanecer (`AbstractBaseUser` + `PermissionsMixin`).
- **DBML:** `users` não tem `last_login`, `is_superuser` e `is_staff`. As tabelas M2M `users_groups` e `users_user_permissions` também não aparecem.
- **Impacto:** a primeira migration de `accounts` vai gerar colunas e tabelas ausentes do DBML, e o `AUTH_USER_MODEL` não pode ser trocado depois.
- **Decidir:** incluir esses campos e tabelas no DBML ou abrir mão dos campos nativos (`last_login = None`, sem `PermissionsMixin`). Também é preciso confirmar o mapeamento `password_hash` ↔ `password` e `active` ↔ `is_active` (via `db_column`/property).
- **Resolvida (21/11/2026):** `User` herda de `AbstractUser` e mantém os campos nativos do Django (`is_staff`, `is_superuser`, `last_login`, permissões). O DBML ainda precisa refletir esses campos.

### P-02 — Contrato de autenticação fora do DBML · Média
- O contrato retorna `"profile": "ALUNO"`/`"PROFESSOR"`, mas o enum `user_role` usa `STUDENT`/`TEACHER`.
- `POST /api/auth/students` recebe `enrollment` e `semester`, enquanto o DBML usa `registration_number` e `period`.
- `POST /api/auth/professors` usa `professor`/`course_ids`, mas a tabela é `teacher`/`teacher_course`.
- **Suposição para os endpoints:** a API expõe os nomes e valores do DBML (`role`, `STUDENT`, `registration_number`, `period`, `/teachers`). Confirmar e atualizar o contrato.
- **Resolvida (21/11/2026):** a API segue o DBML e o glossário: `role` com `STUDENT`/`TEACHER`, `registration_number`, `term` e `/api/auth/teachers`.

### P-03 — Expiração por inatividade × JWT de 7 dias · Média
- O RF01 exige que a sessão expire **por inatividade**, mas o contrato sugere um JWT com validade fixa de 7 dias. Um JWT sem estado não tem como detectar inatividade.
- **Opções:** access token curto com refresh token deslizante, ou revisar o RF01.
- **Resolvida (21/11/2026, #70, #157):** sessão por cookie com CSRF, sem JWT. Expira após 30 minutos sem uso (`SESSION_COOKIE_AGE = 1800` com `SESSION_SAVE_EVERY_REQUEST`).

### P-04 — Professor define o próprio escopo de avaliação · Alta
- O RF36.1 deixa o professor selecionar os próprios cursos no primeiro acesso, e `teacher_course.active` tem default `true`.
- Pelo RF54 ("Atualizar cadastro de professor"), o vínculo com cursos define quais projetos ele avalia, e somente o Administrador altera esse vínculo.
- **Impacto:** do jeito atual, o professor ganha permissão de avaliação sem validação administrativa. O próprio contrato de auth já sinaliza esse risco.
- **Decidir:** se o vínculo criado no RF36.1 nasce ativo ou pendente de aprovação do Admin (por exemplo, gravado com `active = false`, sem mudar o schema).
- **Resolvida (16/11/2026, #68):** o vínculo nasce ativo. A escolha é única, no primeiro acesso: uma nova tentativa recebe 409 `teacher_profile_exists`. Depois disso, só o Admin altera os cursos. O frontend confirma a escolha antes de salvar.

### P-05 — Criação de avaliador externo sem vínculo à edição · Média
- O RF11 pede cadastrar o avaliador **e** vinculá-lo à edição com uma abrangência (todos os cursos ou um curso), o que envolve `edition_evaluator`.
- `POST /api/auth/external-evaluators` só cria `users` + `external_evaluator`.
- O RF41 nega login a avaliador sem vínculo com a edição vigente, então um avaliador criado só por essa rota não consegue entrar.
- **Decidir:** uma única rota que cria o avaliador e o vínculo, ou duas rotas (criação e `POST /api/admin/editions/{id}/evaluators`).
- **Resolvida (21/11/2026, #95):** duas rotas. `POST /api/auth/external-evaluators` cria o avaliador e `POST /api/admin/editions/{id}/evaluators` faz o vínculo com a abrangência (`link_reviewer_to_edition`).

---

## 2. Chamados (`support_ticket`)

### P-06 — Status divergentes · Alta
| Fonte | Status |
|---|---|
| RF52 (Admin) | em análise, atendido, recusado |
| Contrato da API | `PENDENTE`, `EM_ANALISE`, `ATENDIDO`, `RECUSADO` |
| DBML | `OPEN`, `IN_PROGRESS`, `WAITING_USER`, `RESOLVED`, `CLOSED` |

- O DBML não tem um estado equivalente a **recusado**.
- **Mapeamento sugerido, para revisão:** PENDENTE→`OPEN`, EM_ANALISE→`IN_PROGRESS`, ATENDIDO→`RESOLVED`, RECUSADO→`CLOSED` com `support_response` obrigatório. Também é preciso definir as **transições permitidas** entre os estados.
- **Resolvida (24/11/2026, #217):** em análise = `IN_PROGRESS`, atendido = `RESOLVED`, recusado = `CLOSED`. Transições: `CLOSED` é final; `RESOLVED` só volta para `IN_PROGRESS` ou vai para `CLOSED`; transição proibida responde 409 `invalid_status_transition`.

### P-07 — Justificativa de recusa e histórico · Média
- O RF exige justificativa na recusa e o contrato pede preservar o "histórico básico do atendimento".
- O DBML tem um único campo, `support_response`, que é sobrescrito a cada atualização. Não há histórico de mudanças de status nem de respostas.
- **Decidir:** se um único campo basta ou se é necessária uma tabela de histórico ou mensagens.
- **Resolvida (24/11/2026, #217):** um único campo. Encerrar (`CLOSED`) equivale a recusar e exige `support_response`. Sem histórico de respostas: guarda só a última.

### P-08 — `WAITING_USER` sem canal de resposta do usuário · Média
- O status `WAITING_USER` pressupõe que o solicitante possa responder ou complementar o chamado.
- O contrato proíbe o usuário de alterar o chamado e não existe tabela de mensagens.
- **Decidir:** como o usuário responde (novo campo, tabela de mensagens ou edição da `description`) e quem tira o chamado de `WAITING_USER`.
- **Resolvida (24/11/2026, #217):** `WAITING_USER` continua no contrato, mas a orientação aos admins é não usar, porque o usuário não tem como responder. A API não bloqueia o status.

### P-09 — Tipo de solicitação e prioridade · Baixa
- O RF57 (Aluno/Professor) recebe um "tipo de solicitação", mas não existe campo para isso no DBML.
- `priority` existe no DBML, mas nenhum requisito diz quem define (usuário ou Admin) nem se pode ser alterada.
- **Resolvida (26/11/2026, #73):** sem tipo de solicitação. O chamado abre com `priority = MEDIUM`, e só o admin altera a prioridade ao atender (`answer_ticket`).

### P-10 — Quem abre e quem atende · Média
- O RF e o contrato falam em **alunos e professores**, enquanto a nota do DBML fala em "authenticated users". Avaliadores externos e admins também podem abrir chamados?
- `assigned_to` aponta para qualquer `users`, e a nota cita "support/admin roles", mas `user_role` não tem papel de suporte.
- **Suposição:** apenas `ADMIN` pode ser atribuído e atender (validação na aplicação).
- **Resolvida (24/11/2026, #217):** abrem STUDENT e TEACHER; só ADMIN ativo é atribuído (`assigned_to`) e atende. O chamado não altera o cadastro: o admin corrige pelas rotas de usuários. O solicitante é notificado (SYSTEM) quando muda o status ou a resposta.

### P-11 — Nomes de campos na API · Baixa
- O contrato usa `subject` e `response`, enquanto o DBML usa `title` e `support_response`.
- **Suposição:** a API segue o DBML.
- **Resolvida (26/11/2026, #73):** a API usa `title` e `support_response`, como o banco, e o contrato foi alinhado a esses nomes.

### P-12 — Regra de `resolved_at` · Baixa
- Não há regra nem CHECK dizendo quando `resolved_at` é preenchido (apenas em `RESOLVED`? também em `CLOSED`?) e se volta a nulo em caso de reabertura.
- **Resolvida (24/11/2026, #217):** `resolved_at` é preenchido em `RESOLVED` e `CLOSED` e volta a nulo na reabertura (`IN_PROGRESS`).

---

## 3. Notificações (`notification`)

### P-13 — Convite por e-mail para aluno sem cadastro · Média
- `invitation` aceita `invited_email` sem `student_id`, mas `notification.user_id` é NOT NULL.
- O RF22 exige notificar o convidado no painel, o que é impossível enquanto ele não tiver usuário.
- **Decidir:** se, ao concluir o autocadastro (RF19), o sistema associa os convites pendentes daquele e-mail ao aluno (preenchendo `student_id` e limpando `invited_email`, conforme o CHECK de exclusividade) e só então gera a notificação.

### P-14 — Formato do `link` · Baixa
- Não está definido se `link` guarda uma rota do frontend ou o caminho de um recurso da API. Também não há referência estruturada à entidade de origem (convite, solicitação etc.).
- **Resolvida (26/11/2026, #74):** `link` é uma rota do frontend (ex.: `/projects/{id}/deliverables`), opcional, sem referência estruturada à origem.

### P-15 — Ação de exclusão das FKs novas · Baixa
- `notification.user_id`, `support_ticket.user_id` e `support_ticket.assigned_to` não definem `delete`/`update`, enquanto todas as outras referências definem.
- **Suposição:** `RESTRICT`, já que usuários nunca são excluídos fisicamente.
- **Resolvida (26/11/2026, #74):** `notification.user` e `support_ticket.requester` usam `CASCADE`; `support_ticket.assigned_to` usa `SET_NULL`. Usuários não são excluídos fisicamente, então o efeito prático é nenhum.

---

## 4. Edições e configuração

### P-16 — Transição para `IN_PROGRESS` · Média
- `edition_status` tem `SETUP → PUBLISHED → IN_PROGRESS → CLOSED`, mas os requisitos só descrevem a publicação (RF09) e o encerramento (RF47).
- **Decidir:** se `IN_PROGRESS` é definido manualmente pelo Admin, automaticamente pela data da primeira etapa, ou se é dispensável.
- **Resolvida (26/11/2026, #72):** `IN_PROGRESS` é dispensável e saiu do modelo e do contrato. A edição passa por `SETUP → PUBLISHED → CLOSED`: publica com o edital (RF09) e encerra pelo admin (RF47, #130).

### P-17 — "Código/sigla" do curso × `slug` · Baixa
- O RF03 pede "código/sigla" e unicidade por nome **ou** sigla. O DBML tem `slug` (único).
- **Confirmar:** `slug` é a sigla informada pelo Admin ou um valor gerado a partir do nome?

### P-18 — Conteúdo da pré-carga da edição · Média
- O RF47/RF06/RF49 manda pré-carregar os 7 critérios do Quadro 1 do regulamento, as categorias padrão (Art. 2) e os limites 3–5.
- O texto dos 7 critérios e de suas faixas não está no material disponível.
- **Atualização (26/11/2026, #72):** segue na #130, esperando a coordenação (D-09a). Cada critério vale 10; o Critério 1 entra com `tiebreak_order = 1` e o Critério 4 com `tiebreak_order = 2`.
- **Resolvida (05/12/2026):** `create_edition` grava os 7 critérios com as rubricas, as 2 categorias e o desempate, com os textos do regulamento (`apps/editions/defaults.py`). Edições existentes não mudam.

### P-19 — Prazo de avaliação dos professores · Alta
- O RF38 diz que a avaliação deve respeitar o "prazo limite de avaliação definido no cronograma da etapa".
- `stage` só tem `starts_at`/`ends_at`, que são o período de submissão das equipes. Não há prazo de avaliação.
- **Decidir:** se o prazo de avaliação é o mesmo `ends_at`, uma janela posterior (o que exige campo novo) ou se não existe limite.
- **Resolvida (26/10/2026):** campo `Stage.evaluation_ends_at`, obrigatório em etapa pontuada e depois de `ends_at` (CHECKs no banco).

### P-20 — Etapa `FINAL` pontuada · Baixa
- O RF07 diz que a etapa `FINAL` não compõe a nota acadêmica, mas não há CHECK impedindo `type = FINAL` com `scored = true`.
- **Suposição:** validar na aplicação.
- **Resolvida (26/10/2026):** CHECK `stage_final_not_scored` no banco.

### P-21 — Ajustes pontuais (RF14) sem persistência · Alta
- O RF14 exige um histórico **imutável** de cada ajuste (responsável, data/hora, valor anterior, valor novo, justificativa), mas não existe tabela para isso. A arquitetura também proíbe criar auditoria sem decisão.
- A prorrogação de prazo **para uma equipe específica** não tem onde ser gravada, porque `stage` só tem prazo global.
- Não está definido se uma `evaluation` em `FINALIZED` pode ser alterada. A retificação de nota do RF14 pressupõe que sim, mas apenas pelo Admin.
- **Resolvida (20/11/2026):** uma tabela por tipo de ajuste, cada uma sendo o próprio histórico imutável. A prorrogação por equipe é `DeadlineExtension` (projeto, etapa, novo prazo, justificativa, admin), e `get_valid_version` usa esse prazo. A retificação de nota é `ScoreRectification` (item, pontos anteriores e novos, justificativa, admin), gravada pelo caso de uso `rectify_score`, que troca os pontos do item mesmo com a avaliação finalizada. O prazo do professor (`ensure_within_evaluation_deadline`) não vale para a retificação.
- **Decisões da #67:** (1) o prazo de avaliação é um campo próprio da etapa, `evaluation_ends_at` (P-19); (2) os ajustes ficam em uma tabela por tipo, não em uma tabela genérica de auditoria; (3) a avaliação finalizada só muda pelo admin, por retificação de um item, e cada retificação fica registrada; o professor não altera depois de finalizar. A imutabilidade é garantida no admin do Django, que não tem permissão de alterar nem apagar `DeadlineExtension` e `ScoreRectification`; a retificação só é gravada por `rectify_score`.
- **Fora desta decisão:** a rota para o admin conceder a prorrogação (hoje só pelo admin do Django, que grava `granted_by`) e a consulta do histórico de ajustes (RF16). Seguem em tasks próprias.
- **Atualização (21/11/2026):** a retificação tem endpoint (`POST /api/admin/evaluations/{id}/rectifications`, #98), exige admin antes de travar o item (BUG-05). A prorrogação por equipe tem endpoint (`POST /api/admin/teams/{id}/deadline-extensions`, #109): só o admin, uma por projeto e etapa, 409 `deadline_extension_already_granted` na segunda; a consulta do histórico (RF16) segue em task própria.

---

## 5. Equipes

### P-22 — Desclassificação sem data e responsável · Média
- O RF13 exige registrar a justificativa **com data e responsável**. `team` só tem `disqualification_reason`.
- **Resolvida (26/10/2026):** `disqualified_at` e `disqualified_by` (usuário ADMIN) na `Team`. Um CHECK exige motivo, data e responsável quando a equipe está desclassificada e proíbe os três nos demais status.

### P-23 — Equipe incompleta (RF51) × `team_qualification` · Alta
- O RF51 exige registrar a equipe como "incompleta" **e** os requisitos não atendidos (número de integrantes, desafio, dados do projeto).
- `team_qualification` só tem `QUALIFIED`/`NOT_QUALIFIED` e não há campo para os motivos.
- A semântica do campo também é ambígua: `NOT_QUALIFIED` significa "incompleta" ou "não classificada para a final"?
- **Impacto:** bloqueia o painel do RF20 e o bloqueio de entregas do RF31/RF51.
- **Resolvida (26/10/2026):** a BM4 trocou o campo por `TeamSituation` (completa, incompleta, requisitos não atendidos), apurada no fim do prazo de formação. Os motivos são calculados na hora por `compute_unmet_requirements(team)`: integrantes ativos fora do mínimo/máximo da edição, desafio não escolhido e projeto sem título ou resumo. Nada é gravado além da `situation`.

### P-24 — RF28 × RF40 sobre o ex-líder · Baixa
- O RF40 diz que, ao aprovar a solicitação, o ex-líder passa a "Membro". Mas o RF28 só permite a solicitação quando **não existe** líder ativo, ou seja, quando o líder já saiu ou perdeu o acesso.
- **Resolvida (20/11/2026):** ao perder a liderança, o ex-líder continua **membro ativo**, com o papel `MEMBER`. Ele só deixa de ser membro se sair da equipe (possível só com o prazo de formação aberto) ou se o admin o remover. Na transferência o ex-líder vira `MEMBER` na mesma transação; na aprovação da solicitação (RF40), qualquer líder ainda ativo também vira `MEMBER`. O líder não pode sair da equipe sem antes transferir a liderança, então, com o prazo de formação aberto, a equipe não fica sem líder pelas rotas do sistema. A transferência e a solicitação de liderança valem também depois do prazo, porque só o líder envia a entrega.
- **Pendência nova:** "líder ativo" é o vínculo `TeamMember` com papel `LEADER` e `active = true`, não a conta do usuário. Se o líder perder o acesso (conta desativada) depois do prazo, o vínculo continua ativo e a equipe segue com "líder ativo": ninguém consegue pedir a liderança (RF28). Falta definir como destravar essa equipe, por exemplo uma rota para o admin remover o integrante ou soltar a liderança.

---

## 6. Projetos e entregas

### P-25 — `project` com campos NOT NULL × fluxo RF29/RF30 · Alta
- `challenge_id`, `title` e `summary` são NOT NULL.
- O RF29 seleciona o desafio **antes** do RF30 (título e resumo), então a seleção do desafio não pode ser gravada sozinha.
- O RF26 (regra 5) e o RF29 exigem **invalidar** o desafio quando o curso perde representante, o que é impossível com `challenge_id` NOT NULL.
- **Decidir:** tornar esses campos anuláveis ou adotar um fluxo único (desafio + categoria + título + resumo numa só requisição), com outra forma de marcar a invalidação.
- **Resolvida (25/10/2026):** `challenge` anulável e `title`/`summary` em branco até o RF30. O RF26 invalida o desafio gravando nulo. A entrega (RF31) exige os três preenchidos (`ensure_project_complete`), e o título único na edição ignora título em branco. O `PUT /api/teams/{team_id}/project` foi dividido (#65, #103) em `PUT .../project/challenge` (RF29) e `PUT .../project/details` (RF30); a categoria é escolhida em `PUT .../project/category` (UC39, #105).

### P-26 — Transições de `project_status` · Média
- `project_status` tem `IN_PROGRESS`, `SUBMITTED`, `UNDER_EVALUATION`, `APPROVED` e `REJECTED`, mas nenhum requisito define quando o projeto é aprovado ou reprovado, nem quem faz cada transição.
- **Resolvida (26/11/2026, #72):** os status são `IN_PROGRESS`, `COMPLETED` e `DISQUALIFIED`. O projeto nasce `IN_PROGRESS`; vira `DISQUALIFIED` junto com a equipe (D-05, `disqualify_team`); ao encerrar a edição (`close_edition`, #130), os que não foram desclassificados viram `COMPLETED`, na mesma transação. Não há aprovação nem reprovação de projeto.

### P-27 — Status de entrega e nota zero automática · Média
- O RF31 define os status "Não enviada", "Enviada" e "Não entregue", que não estão persistidos.
- **Suposição:** são derivados (sem versão + prazo aberto = Não enviada; com versão = Enviada; sem versão + prazo encerrado = Não entregue).
- **Implementado (#106):** o status é derivado em `get_delivery_status` (selectors de `projects`), sem gravar nada; `official_version_id` só aparece depois do prazo da equipe.
- **Decidir:** como aplicar a nota zero (RF31/RF32). O `stage_score` com `value = 0` é gravado por um job ao fim do prazo ou calculado na consulta? Com que `status`?
- **Resolvida (21/11/2026, #97):** a nota zero é gravada por `apply_zero_for_missing_submission` (comando `apply_zero_scores`) ao fim do prazo, sem regravar e sem sobreviver à prorrogação (RN24).

### P-28 — Visibilidade pública do acervo · Baixa
- O RF35 e o RF46 falam em projetos "homologados para exibição pública". Não há flag de publicação, só `project_result.homologated_at` e o `edition.status`.
- **Suposição:** são públicos os projetos de edições `CLOSED`, não desclassificados e com resultado homologado.

---

## 7. Avaliações e resultados

### P-29 — Seleção de finalistas sem requisito · Alta
- `project_result.finalist` existe e o RF42 depende dele ("homologados pelo Administrador", citando o RF15). Porém **o RF15 foi removido** e nenhum outro requisito define quem marca os finalistas nem com qual critério.
- **Resolvida (24/11/2026, D-01, #221):** finalistas são os 3 primeiros de cada curso por `final_score` e desempate (Cap. VIII IV). `POST .../finalists` sem lista marca os 3 primeiros (empatados no 3º entram todos); com `project_ids`, a comissão ajusta.

### P-30 — Nota final, ranking e premiação · Alta
- **Nota final (0–10):** não está explícito que `final_score` é a soma dos `stage_score.value` das etapas pontuadas.
- **Ranking da premiação** (3 primeiros por categoria dentro do curso, RF49): ele usa a nota acadêmica ou a nota do formulário final dos avaliadores externos (RF12/RF43)?
- **Agregação das notas externas:** média ou soma das `final_evaluation`? Conta só `FINALIZED`?
- **Desempate (RF06, Art. 24):** os critérios de desempate valem para qual ranking?
- **Homologação:** quem homologa (`homologated_at`) e o que fica bloqueado depois disso.
- **Resolvida (24/11/2026, #217):**
  - Nota final = soma das notas das etapas pontuadas (total 10). Nota da etapa = `(soma dos points / soma dos max_score dos critérios) × Stage.max_score`, média entre os professores (D-02, #228).
  - Pódio único: 1º a 3º **por categoria na edição inteira** (Art. 26), pela média das `FinalEvaluation` `EVALUATED`; desempate por `final_score` e pelos critérios (D-01, #230). O RF49 ("dentro do curso") precisa ser corrigido nos requisitos.
  - Desempate (Art. 24): `Criterion.tiebreak_order` (padrão Critério 1, depois 4), nota do critério normalizada por etapa (`points / max_score × 10`), média dos professores e soma entre etapas; empate total divide a posição (#221).
  - Homologação: o ADMIN homologa (`approve_finalists`) por último, depois do pódio (`POST .../awards/calculate`, `awards_not_calculated`). Recusa enquanto houver nota de etapa pendente (`results_pending_scores`), decidido em 25/11/2026 (#230).

### P-31 — Fórmula da pontuação individual · Alta
- O RF19 (regra 6) diz que o período do aluno é a base da pontuação individual, e `student_score` congela `considered_period`. A fórmula não está em nenhum requisito.
- **Resolvida (24/11/2026, D-04, #221):** fora do escopo. O sistema não calcula pontos do aluno na disciplina, porque o período não se atualiza; o professor converte a nota final. `StudentScore` foi removido (#221).

### P-32 — Banca do avaliador externo · Média
- O RF43 exige avaliar todos os finalistas "alocados para a sua banca", mas não existe tabela de alocação. Só existe a abrangência por curso em `edition_evaluator.course_id`.
- **Suposição:** a banca é todo finalista dentro da abrangência do avaliador. Confirmar.
- **Resolvida (21/11/2026, #101):** a banca é todo finalista dentro da abrangência do avaliador (`EditionReviewer.course` nulo = todos os cursos).

### P-33 — Significado de `PARTIAL` em `stage_score` · Baixa
- O RF32 só prevê os status "Definitiva" e "Pendente". O DBML tem também `PARTIAL`.
- **Suposição:** `PARTIAL` = há avaliações, mas abaixo de `min_evaluators`. Nesse caso, a API exibe "Pendente" e esconde o valor parcial?

### P-34 — Tipos de certificado incompletos · Média
- O RF17 lista como elegíveis: Participante, Finalista, Premiado, **Professor Avaliador** e **Avaliador Externo**.
- `certificate_type` só tem `PARTICIPATION`, `FINALIST` e `AWARD`. Com a unicidade `(edition_id, type)` em `certificate_template`, não dá para ter modelos distintos para professores e avaliadores.
- **Adiada (24/11/2026, D-07):** certificados aguardam a coordenação. A universidade talvez emita pelo site dela; nesse caso o sistema só listaria os elegíveis.

---

## 8. Painel público

### P-35 — Notícias e canal de dúvidas sem tabela · Baixa
- O RF44 cita notícias e um canal de dúvidas na página pública, mas não há tabelas para isso.
- **Decidir:** se ficam fora do escopo, se viram conteúdo estático no frontend ou se precisam de modelagem.

---

## 9. Documentação dos requisitos

### P-36 — Referências quebradas · Baixa
- O RF20 referencia o RF51 nas regras, mas o **RF50** no critério de aceitação. O correto é RF51.
- O RF37 cita "RF10 e RF12" para o vínculo professor–curso. O RF10 foi removido e o RF12 é o formulário final.
- O RF42 cita o **RF15**, que foi removido (ver P-29).
- Os critérios de aceitação do RF19 são cópia dos do RF18.
- O texto do RF50 está duplicado e truncado.
- Há requisitos com código **RFXX** sem numeração, e o requisito de chamado aparece duplicado em Acadêmico e Professor. (A revisão 09 do documento, de 02/12, numerou esses requisitos como RF52 a RF57.)
- O RF30 diz que o projeto é cadastrado "com base nas ODS previamente selecionadas" (plural), mas o projeto tem um único desafio e, portanto, uma única ODS.

---

## 10. Decisões tomadas na especificação (`openapi.yaml`)

Estas são convenções que a especificação adota para ficar completa. Cada uma é uma **proposta** e pode ser trocada sem afetar o modelo.

### P-37 — Formato padrão de erro · Média
- Nenhuma fonte define o corpo dos erros.
- **Proposta:** `{"error": {"code": "<snake_case>", "message": "<texto>", "details": <objeto|null>}}` (schema `Error`). Em erros de validação, `details` é um mapa campo → lista de mensagens. Os conflitos de negócio (409) têm um `code` estável por regra (ex.: `formation_closed`, `team_full`).
- **Impacto na implementação:** exige um `EXCEPTION_HANDLER` customizado no DRF, porque o formato padrão do DRF é diferente.
- **Adotada (#90):** `config/exception.py`. Erro de validação sem campo vai em `details.non_field_errors`. As exceções da aplicação herdam de `AppError` (`apps/core/exceptions.py`) e trazem `code`, `default_message` e `http_status`; `BusinessRuleViolation` responde 409 e `ExternalServiceError`, 503.

### P-38 — Paginação · Baixa
- **Proposta:** `page` e `page_size` (padrão 20, máximo 100), resposta `{count, next, previous, results}`, que é o `PageNumberPagination` do DRF. Só as listagens que podem crescer são paginadas. Listas curtas e de configuração (cursos, etapas, critérios) retornam um array simples.
- **Adotada (#90):** `config/pagination.py`, padrão no `REST_FRAMEWORK`. A listagem curta desliga com `pagination_class = None`.

### P-39 — Decimais como string · Baixa
- Campos `decimal(4,2)` (notas, pontos, `points_value`, `max_score`) são serializados como string (`"2.50"`), que é o padrão do `DecimalField` do DRF e evita erro de ponto flutuante. Confirmar com o frontend.
- **Adotada (21/11/2026):** é o padrão do `DecimalField` do DRF e está no contrato.

### P-40 — 400 × 422 · Baixa
- A especificação usa **400** para validação de dados e **409** para conflito com regra de negócio. O código 422 não é usado. Se o time preferir 422 para validação semântica, a mudança é mecânica.
- **Adotada (21/11/2026):** 400 para validação e 409 para regra de negócio (`BusinessRuleViolation`); 403 para permissão.

### P-41 — Definição de "edição vigente" · Média
- RF20, RF21, RF24, RF41 e RF44 dependem da "edição vigente", mas nenhum requisito a define.
- **Suposição:** a única edição com status `PUBLISHED` ou `IN_PROGRESS`. Também é preciso decidir se pode haver mais de uma ao mesmo tempo (o modelo não impede) e o que a API retorna quando não há nenhuma (a especificação usa 404 no painel público e 409 `no_current_edition` na criação de equipe).
- **Resolvida (26/11/2026, #71):** edição vigente é a edição com status `PUBLISHED` (contrato, #197; `get_current_edition` em `apps/public/selectors.py`).

### P-42 — `profile_completed` na sessão Microsoft · Média
- O contrato de auth exige que o aluno conclua o autocadastro (RF19) e que o professor configure seus cursos (RF36.1) no primeiro acesso, mas não diz como o frontend descobre que isso ainda falta.
- **Proposta:** a resposta de `POST /api/auth/sessions/microsoft` inclui `role` e `profile_completed` (se o registro `student`/`teacher` já existe). O campo não é persistido, porque é derivado.
- O contrato também não define **expiração, refresh token, logout nem endpoint de callback**. A especificação não presume nada disso (ver P-03).
- **Implementada (21/11/2026):** `POST /api/auth/sessions/microsoft` devolve `profile_completed` (`apps/accounts/views/login.py`). Logout e expiração estão em P-03.

### P-43 — Uploads em multipart · Média
- **Entrega de etapa:** `items` vai como string JSON com `field_id` e `link` ou `file_index`, e os arquivos vão em `files[]`. Isso é necessário porque a etapa tem um número variável de campos LINK e FILE.
- **Edital (RF09)** e **modelo de certificado (RF17):** um campo de arquivo único.
- **Atualização (#106):** nesta sprint a entrega aceita só links, em JSON (`{"items": [{"field_id", "link"}], "notes"}`). O `multipart` volta com os arquivos (FILE) na V5.
- **Atualização (#107):** a entrega de etapa aceita links em JSON ou links e arquivos em `multipart/form-data` (`items` em string JSON com `file_index`, `files[]` ou `files`). Os arquivos ficam em armazenamento privado (alias `deliveries`, disco local por padrão), sem URL pública: `file_url` é o caminho autenticado `GET /api/deliverable-items/{item_id}/file`. A escolha do armazenamento definitivo (L10) segue em aberto; trocar é configuração. Edital (RF09) e modelo de certificado (RF17) continuam pendentes.
- Também é preciso definir onde os arquivos são armazenados (ex.: Azure Blob) e se as URLs devolvidas (`notice_url`, `file_url`, `template_url`) são públicas ou assinadas e com validade. Entregas e certificados não devem ficar com URL pública permanente.
- **Atualização (#108):** o comprovante tem consulta própria (`GET /api/deliverable-versions/{version_id}/receipt`; aluno integrante e admin). O `file_url` do comprovante segue nulo até o PDF ser gerado; quando existir, usa o armazenamento privado e o download autenticado, nunca URL pública.
- **Pendente (21/11/2026):** a entrega de etapa está pronta. Faltam o upload do edital (RF09, #123) e do modelo de certificado (RF17, #112), e a escolha do armazenamento definitivo (#99, #102).
- **Resolvida (26/11/2026, #71):** entrega de etapa e edital (#226) usam multipart, com armazenamento privado e download autenticado ou por token. O modelo de certificado segue a D-07 (adiada). A escolha do armazenamento definitivo fica com o deploy (#99, #102).

### P-44 — Anonimato do professor nos feedbacks · Média
- O RF32 exibe ao aluno os feedbacks dos professores, mas não diz se o professor é identificado.
- **Suposição:** os feedbacks são exibidos **sem** o nome do professor. Confirmar.
- **Resolvida (26/11/2026, #71):** os feedbacks aparecem ao aluno **sem** o nome do professor (só comentário e itens).

### P-45 — Confirmação no encerramento da edição · Baixa
- O encerramento (RF47) é irreversível. A especificação exige `{"confirm": true}` no corpo para evitar disparo acidental. Isso é uma proposta e não está nos requisitos.
- **Pendente com a #130:** o encerramento da edição ainda não tem rota; a confirmação entra com ela.

### P-46 — Emissão de certificados e endpoints de resultados ausentes · Alta
- **Não foram incluídos** na especificação, porque dependem de regras não definidas:
  - Emissão de certificados pelo Admin (RF17): a elegibilidade de Finalista e Premiado depende de P-29/P-30, e não existem tipos para professor e avaliador (P-34).
  - Seleção e homologação de finalistas, cálculo da nota final, ranking, premiação e pontuação individual (P-29, P-30, P-31).
  - Ajustes pontuais (RF14), sem persistência no modelo (P-21).
- **Rotas candidatas, ainda não especificadas:** `POST /api/admin/editions/{id}/certificates/issue` (certificados adiados, D-07). As rotas de cálculo, finalistas e homologação entraram no contrato em 24/11/2026.
- **Atualização (#109):** a rota `POST /api/admin/teams/{id}/deadline-extensions` foi especificada e implementada; sai da lista de candidatas.

### P-47 — Campos de entrega Canvas e SWOT: modelos fixos e escopo · Média
- O professor pediu que o Business Model Canvas e a matriz SWOT sejam preenchidos no sistema. O admin escolhe por etapa, como qualquer campo de entrega (`type` `CANVAS` e `SWOT`, com `required`); não há nota própria, o professor avalia pelos critérios existentes.
- Os modelos ficam fixos no código, sem configuração. Campo `CANVAS` ou `SWOT` não usa `formats` nem `max_size_mb`.
- **A confirmar com o professor:** os nomes e a lista dos blocos do canvas e dos quadrantes do SWOT (formato proposto na #170) e se o canvas vale para outras etapas além da entrega.
- O envio do conteúdo (`POST .../versions`, item com `content`) e a leitura (`GET .../deliverables`, `content` no item) são da #170. Formato fixo: canvas com os nove blocos (`customer_segments`, `value_propositions`, `channels`, `customer_relationships`, `revenue_streams`, `key_resources`, `key_activities`, `key_partnerships`, `cost_structure`), um texto por bloco; SWOT com `strengths`, `weaknesses`, `opportunities` e `threats`, uma lista de textos por quadrante. Cada texto tem até 5000 caracteres e cada quadrante até 20 itens (limites fixos no código, a confirmar). Campo opcional pode ficar sem item; item enviado precisa estar completo.

---

## 11. Endpoints confirmados e propostos

A especificação tem **112 operações em 83 caminhos**:
- **100 confirmadas** (`x-status: confirmed`): podem ter pendências de severidade média ou baixa, com uma suposição registrada que não muda o contrato de forma estrutural.
- **12 propostas** (`x-status: proposed`): dependem de uma pendência de severidade alta e podem mudar.

| Método | Caminho | Depende de |
|---|---|---|
| POST | `/api/auth/sessions/password` | P-01 (campos nativos de `users`) |
| POST | `/api/admin/editions/{edition_id}/stages` | P-19 (prazo de avaliação) |
| PATCH | `/api/admin/stages/{stage_id}` | P-21 (prorrogação individual) |
| GET | `/api/me/dashboard` | P-23 (equipe incompleta) |
| POST | `/api/projects/{project_id}/stages/{stage_id}/versions` | P-23 |
| PUT | `/api/teams/{team_id}/project` | P-25 (fluxo desafio → dados) |
| POST | `/api/teams/{team_id}/leave` | P-25 (invalidação do desafio) |
| PUT | `/api/projects/{project_id}/stages/{stage_id}/evaluation` | P-19, P-21 |
| GET | `/api/evaluator/finalists` | P-29 (seleção de finalistas) |
| PUT | `/api/evaluator/finalists/{project_id}/final-evaluation` | P-30 |
| GET | `/api/public/editions/{edition_id}/winners` | P-30 |
| POST | `/api/support/tickets` | P-06 (status do chamado) |
| PATCH | `/api/admin/support/tickets/{ticket_id}` | P-06 |

Duas decisões de desenho merecem atenção:
- **Projeto em duas operações:** `PUT /api/teams/{team_id}/project/challenge` (RF29) e `PUT .../project/details` (RF30), porque P-25 tornou desafio, título e resumo independentes. `CourseSummary` e `ChallengeSummary` seguem os models: curso sem `slug` e desafio sem `title` (usam `description`).
- **Avaliador externo:** a criação (`POST /api/auth/external-evaluators`, do contrato) e o vínculo com a edição (`POST /api/admin/editions/{edition_id}/evaluators`) ficaram separados (P-05).

Dois desvios do contrato de auth, ambos pela regra "DBML como referência":
- `POST /api/auth/professors` virou `POST /api/auth/teachers`.
- Os valores de perfil seguem `user_role` (`STUDENT`, `TEACHER`, `EXTERNAL_EVALUATOR`, `ADMIN`), não `ALUNO`/`PROFESSOR` (P-02).

---

## 12. Cobertura dos requisitos

| Requisito | Situação | Endpoints principais |
|---|---|---|
| RF01 | Coberto | `POST /api/auth/sessions/password` |
| RF02 | Coberto | `/api/admin/email-domains` |
| RF10, RF15, RF16 | Removidos no documento de requisitos | — |
| RF03, RF04 | Coberto | `/api/admin/courses`, `/api/admin/sdgs`, `/api/admin/editions/{id}/sdgs` |
| RF05, RF06, RF07, RF08, RF49 | Coberto | `/api/admin/editions/{id}/challenges`, `/criteria`, `/stages`, `/categories`, `/api/admin/stages/{id}/criteria` |
| RF09 | Coberto | `POST /api/admin/editions/{id}/publish` |
| RF11 | Coberto | `POST /api/auth/external-evaluators` + `/api/admin/editions/{id}/evaluators` |
| RF12 | Coberto | `/api/admin/editions/{id}/final-form` |
| RF13 | Coberto (data e responsável não persistidos, P-22) | `POST /api/admin/teams/{id}/disqualify` |
| **RF14** | Coberto | Prorrogação por equipe (#109), adiamento de etapa (#333) e retificação de nota, com a consulta do histórico de cada ajuste (#341) |
| **RF17** | **Parcial** | Modelos e consulta dos próprios certificados; a emissão depende de P-29, P-30, P-34 e P-46 |
| RF18, RF36 | Coberto | `POST /api/auth/sessions/microsoft` |
| RF19 | Coberto | `POST /api/auth/students` |
| RF20 | Coberto (proposto) | `GET /api/me/dashboard` |
| RF21–RF28 | Coberto | `/api/teams`, convites, solicitações, saída, liderança |
| RF29, RF30, RF49, RF50 | Coberto (proposto) | `PUT /api/teams/{id}/project/challenge`, `PUT .../project/details`, `PUT .../project/category`, `/project/options` |
| RF31 | Coberto | entregas, versões e comprovante (consulta do comprovante: #108) |
| RF32 | Coberto | `GET /api/projects/{id}/scores` |
| RF33, RF39 | Coberto | `/api/teams/{id}/member-notes` |
| RF34, RF35, RF45, RF46 | Coberto | `/api/public/projects`, `/api/public/editions`, `/winners` |
| RF36.1 | Coberto (proposto) | `POST /api/auth/teachers` |
| RF37, RF38 | Coberto | `/api/teacher/projects`, `/api/projects/{id}/stages/{id}/evaluation` |
| RF40 | Coberto | `/api/teacher/leadership-requests`, `/decide` |
| RF41 | Coberto | `POST /api/auth/sessions/password` (regra de vínculo à edição) |
| RF42, RF43 | Coberto (proposto) | `/api/evaluator/finalists` |
| RF44 | Parcial | `GET /api/public/editions/current`; notícias e canal de dúvidas sem modelo (P-35) |
| RF47, RF48 | Coberto | `/api/admin/editions`, `/close` |
| RF51 | Parcial | Reflexo no painel e bloqueio de entregas; a verificação é um processo agendado, sem endpoint (P-23) |
| RF53 a RF56 (atualizar aluno, professor e avaliador; desativar usuário) | Coberto | `/api/admin/students`, `/teachers`, `/external-evaluators` e `/status` |
| RF52 e RF57 (chamados) | Coberto (proposto) | `/api/support/tickets`, `/api/admin/support/tickets` |
| Notificações (RF22–RF28) | Coberto | `GET /api/notifications`, `POST /api/notifications/{id}/read` |

O processamento agendado (cancelar convites ao fim da formação, aplicar RF51 e gravar nota zero) não aparece como endpoint, porque não é uma operação HTTP.

---

## 13. Validação executada

O validador oficial (`openapi-spec-validator`) **não pôde ser instalado**, porque o acesso ao PyPI e ao npm estava bloqueado neste ambiente. A especificação **não** passou por esse validador nem por uma importação de teste no Apidog. Em vez disso, foi executado um script de validação próprio (`jsonschema` 4.26 local), com estas verificações:

| Verificação | Resultado |
|---|---|
| YAML sintaticamente válido (`yaml.safe_load`) | OK |
| `openapi: 3.1.0`, `info.title`, `info.version`, campos de topo e de operação permitidos | OK |
| 109 `operationId` únicos | OK |
| 201 `$ref` distintos, nenhum quebrado; nenhum componente sem uso | OK |
| Parâmetros de rota declarados e `required: true` em todas as rotas | OK |
| Nenhuma rota duplicada (mesmo método e caminho equivalente) | OK |
| Sem `requestBody` em GET ou DELETE | OK |
| Cada um dos 162 schemas é JSON Schema 2020-12 válido (meta-schema oficial) | OK |
| 572 exemplos de request e response validados contra os respectivos schemas | OK |
| Toda operação tem tag, summary, description e `x-requirements` | OK |

**Recomendação antes de considerar o arquivo definitivo:** rodar `npx @redocly/cli lint openapi.yaml` ou `openapi-spec-validator openapi.yaml` numa máquina com acesso à internet e fazer uma importação de teste no Apidog.

---

## 14. O que impede considerar a especificação definitiva

1. **Pendências altas que mudam contratos:** P-01, P-06, P-19, P-21, P-23, P-25, P-29, P-30 e P-31 (afetam as 12 operações propostas e a ausência de RF14 e de parte do RF17).
2. **Convenções transversais ainda não aprovadas:** decimais (P-39) e multipart (P-43). Formato de erro (P-37) e paginação (P-38) foram adotados.
3. **Contrato de auth:** nomes e valores alinhados ao DBML (P-02) e a ausência de definição para expiração, refresh e logout (P-03, P-42).
4. **Validação oficial e importação no Apidog** ainda não executadas (seção 13).

---

## Notas de implementação (não são inconsistências)

- `edition_sdg`, `teacher_course` e `project_course` têm PK composta, o que exige `CompositePrimaryKey` (Django 5.2 ou superior). `challenge → edition_sdg` usa a `CompositeForeignKey` customizada.
- O índice parcial `ux_invitation_pending_email` usa `lower(invited_email)` e precisa de um `UniqueConstraint` com expressão (`Lower("invited_email")`) e `condition`.
- `student.term ≤ course.term_count` envolve duas tabelas e, portanto, deve ser validado na aplicação.

---

## Histórico de alterações do contrato

| Data | Alteração | Motivo |
| :- | :- | :- |
| 24/10/2026 | `Course.period_count` → `term_count`; campo `period` do aluno → `term` (cadastro, perfil e atualização de aluno). | Glossário do guia de implementação: período do aluno é `term`. Alinha com `User.term` e `Course.term_count` no código. |
| 08/11/2026 | Ids de usuário (`user_id`, `evaluator_id`, `student_id`, `assigned_to` e os parâmetros `UserId`, `EvaluatorId` e `assigned_to`) passam de UUID para inteiro; `registration_number` com no máximo 30 caracteres. | `User.id` é inteiro no código e no DBML (`usuario.id integer`), e a matrícula é `varchar(30)`. Ids de chamado e notificação continuam UUID. |
| 08/11/2026 | `POST /api/auth/sessions/password` devolve o usuário da sessão (`user_id`, `name`, `email`, `role`) em vez de um JWT, com 403 `reviewer_not_in_current_edition` para o avaliador fora da edição vigente; entram `POST /api/auth/logout` e `GET /api/auth/me`. | A #91 usa sessão com CSRF; a credencial vai no cookie. O esquema de segurança do contrato (`bearerAuth`) e o login Microsoft continuam como estão até a decisão da #70. |
| 10/11/2026 | `CourseSummary` (resumo do curso dentro de outros recursos) perde o `slug`. | O `Course` não tem mais `slug` desde a P-17. Os schemas do próprio curso (`Course`, cadastro e atualização) e o conflito `course_slug_taken` ainda têm o campo e ficam para a task de cursos (UC03). |
| 20/11/2026 | Contrato alinhado aos models. Enums: `EXTERNAL_REVIEWER`; `EditionStatus` sem `IN_PROGRESS`; `StageType` `SUBMISSION`; `TeamSituation` no lugar de `TeamQualification`; `ProjectStatus` `IN_PROGRESS/COMPLETED/DISQUALIFIED`; `ScoreStatus` `PENDING/DEFINITIVE/ZERO_NO_SUBMISSION`; `QuestionType` com `CONCEPT`; `FinalEvaluationStatus` `PENDING/EVALUATED`. Campos: `Course` sem `slug` e `term_count` ∈ {8, 10}; `Edition.regulation_url`; `Challenge` sem `title`; `Criterion.rubric`; `Stage` com `order`, `kind`, `max_score`, `min_evaluations`, `submission_fields` e `evaluation_ends_at`; `kind` nos campos e itens de entrega e no certificado; `DeliverableVersion.number`; `Team.situation`, `disqualified_at` e `disqualified_by`; convite só por `student_id` (sem `invited_email`); `MemberNote.text`; `FinalQuestion.order/kind`; `FinalAnswer.text`; `Winner.award`; `Certificate` sem `project` e `workload_hours` ∈ {20, 40}; decimais com até 3 dígitos inteiros. | Os models seguem o glossário do guia de implementação, que prevalece sobre o OpenAPI (CLAUDE.md). |
| 20/11/2026 | `FieldType` ganha `CANVAS` e `SWOT`; `formats` e `max_size_mb` só valem para `FILE`. | Pedido do professor: Business Model Canvas e matriz SWOT preenchidos no sistema (#169, P-47). |
| 20/11/2026 | O item de entrega ganha `content` (envio e consulta): `DeliverableSubmissionItem` aceita `link`, `file_index` ou `content`, e `DeliverableItem` devolve `content` (nulo para link e arquivo). Novos schemas `CanvasContent` e `SwotContent`, com limite de 5000 caracteres por texto e 20 itens por quadrante. | Canvas e SWOT preenchidos no sistema na entrega da etapa (#170, P-47). |
| 21/11/2026 | Pendências P-01, P-02, P-03, P-05, P-27, P-32, P-39, P-40 e P-42 marcadas como resolvidas; P-21 e P-43 atualizadas. | Levantamento do código da `developer` e das PRs abertas (#172) feito na #179. |
| 21/11/2026 | A resposta `BadRequest` (400) documenta também `request_too_large`, para corpo acima de 2,5 MB (`DATA_UPLOAD_MAX_MEMORY_SIZE`), com exemplo próprio. | Comportamento entregue na #182 (P-37); registrado no contrato, que é a autoridade da interface. |
| 21/11/2026 | Autenticação por sessão: o esquema `bearerAuth` (JWT) vira `sessionAuth` (cookie `sessionid`) e `csrfToken` (cabeçalho `X-CSRFToken`); a descrição de cada operação deixa de citar Bearer JWT; entra `GET /api/auth/csrf` (schema `CsrfToken`). | Decisão da #70 (sessão + CSRF), já implementada desde a #91; o contrato ainda descrevia JWT (I-08, I-10, I-36). |
| 23/11/2026 | Entra `POST /api/admin/teams/{team_id}/deadline-extensions` (`projectsCreateDeadlineExtension`), com os schemas `DeadlineExtensionWrite` e `DeadlineExtension`. | Prorrogação de prazo por equipe (RF14), decidida na P-21 e entregue na #109. |
| 24/11/2026 | Entram `POST /api/admin/editions/{edition_id}/results/calculate` (`resultsCalculate`), `.../finalists` (`resultsSelectFinalists`) e `.../results/homologate` (`resultsApprove`), com os schemas `EditionResults`, `ResultRow`, `ResultExcluded`, `FinalistsSelect` e o enum `ResultExclusionReason`. Sem `project_ids`, os finalistas são os 3 primeiros de cada curso. | Rotas entregues na #220 (#110) e alinhadas às decisões de 24/11 (#217): sem pontos do aluno (D-04), desempate normalizado por etapa. |
| 30/11/2026 | Pedido do frontend (#341): entram `GET .../editions/{id}/results`, as listagens de avaliações, retificações e prorrogações, `Team.disqualified_by_name` e `TeacherProjectRow.team_status`; as operações marcadas só por P-19 e P-21 passam a `confirmed`; motivo ao desativar curso não entra. | Decisão de 30/11/2026. |
