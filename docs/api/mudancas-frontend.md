# Mudanças do contrato da API que exigem ajuste no frontend

Comparação: `docs/api/openapi.yaml` da `main` × branch `feat/49-email-domains` (20/11/2026). Seção 0 atualizada em 26/11/2026 contra a `developer`.
Fonte de verdade: `docs/api/openapi.yaml`. Em caso de dúvida, vale o contrato.

Formato de erro de todas as rotas: `{"error": {"code", "message", "details"}}`.
`details` é `null` ou `{campo: [mensagens]}` (erro sem campo vai em `non_field_errors`).

---

## 0. Mudanças de 24 a 26/11/2026 (decisões da #217)

Todas as mudanças desta seção já estão na `developer` e no contrato. As decisões estão na seção 0 do `docs/decisoes-regulamento.md`.

### Equipes

| O quê | Chamada | Para o front |
|---|---|---|
| **Editar o nome** (#233) | `PATCH /api/teams/{team_id}` com `{"name"}` | Só o líder, só na formação. `EditTeamDialog` só com o nome (tirar `description` de `TeamUpdate`). Erros: 403 `not_team_leader`, 409 `formation_closed`, 409 `team_disqualified`, 409 `team_name_taken`, 400 para outro campo no corpo. |
| **Alunos para convidar** (#232) | `GET /api/teams/{team_id}/invitable-students?search=` | Popup de convite. `search` obrigatório, mínimo 3 caracteres (400). Paginado. Cada item: `{id, name, course}`; mande `{"student_id": id}` no convite. Só o líder (403 `not_team_leader`). |
| **Convite por `student_id` ou `email`** (#231) | `POST /api/teams/{team_id}/invitations` e `invitations` do `POST /api/teams` | Um dos dois, nunca os dois. Aluno inexistente, inativo ou sem e-mail confirmado agora dá **404 `not_found`** (antes 409). |
| **`Invitation` sem `invited_email`** (#231) | respostas de convite | O campo saiu (vinha sempre `null`). |
| **Equipe no schema `Team`** (#245) | `GET /api/teams/{team_id}`, `POST /api/teams` | Sai `qualification`; entram `situation`, `disqualified_at` e `disqualified_by`. |
| **Admin: listar e desclassificar** (#219) | `GET /api/admin/teams`, `POST /api/admin/teams/{team_id}/disqualify` | Lista paginada com `edition_id`, `status` e `search`. Desclassificar exige `reason`; também desclassifica o projeto. 409 `team_already_disqualified` e `edition_closed`. |
| **Observações sobre integrantes** (#215) | `POST/GET /api/teams/{team_id}/member-notes` | Corpo `{member_id, text}`, sem `stage_id`. 403 `not_team_leader` no POST. |
| **Transferir liderança** (#283) | `POST /api/teams/{team_id}/leadership-transfer` | Corpo **`{"member_id"}`** (o `id` do integrante em `team.members`, não o `user_id`). Resposta 200 com a **`Team`** inteira (antes vinha só o integrante). Destinatário que não é outro integrante ativo: 400 `validation_error`; quem não é líder: 403 `not_team_leader`; equipe desclassificada: 409 `team_disqualified`. |
| **Convite por quem não é líder** (#284) | `POST /api/teams/{team_id}/invitations` | 403 `not_team_leader` (antes 409 `business_rule_violation`). |
| **Pedido de liderança sem desafio** (#285) | `POST /api/teams/{team_id}/leadership-requests` | 409 `challenge_not_selected`: quem decide é professor do curso do desafio, então a equipe precisa ter escolhido um. Mostre a mensagem e oriente a escolher o desafio antes. |

### Projeto, painel e entregas

- **Categoria obrigatória (D-06, #238):** sem categoria, o envio de entrega dá `400 validation_error` com `details.category`. Projeto incompleto passa a ser: sem desafio, título, resumo **ou categoria**.
- **Painel do aluno (#227):** `GET /api/me/dashboard`. A falta de categoria aparece como `PROJECT_DATA_MISSING` em `incomplete_requirements` e conta na pendência `PROJECT_DATA_PENDING`.
- **Notificações (#223, #224):** entrega registrada, resultado homologado e mudança de chamado geram notificação no painel. **Não há e-mail** por enquanto (#234 adiada).

### Edição (admin)

- **Escala dos critérios (D-02, #237):** cada critério vale **10** por padrão (`max_score` do critério na etapa funciona como peso). A nota da etapa é `(soma dos points / soma dos max_score) × valor da etapa`. Os critérios **não** precisam somar o valor da etapa: tirar essa validação das telas de critérios da etapa.
- **Publicar edital (#226):** `POST /api/admin/editions/{edition_id}/publish` (multipart, `notice_file`). Pré-condição nova: cada etapa pontuada com pelo menos um critério (`details.stage_criteria`). Falha do armazenamento: **503 `storage_unavailable`**. O `regulation_url` aponta para `GET /api/public/editions/{edition_id}/regulation/{token}` (download público do PDF).
- **ODS da edição (#239):** `GET/PUT /api/admin/editions/{edition_id}/sdgs`. ODS inativa já habilitada pode ficar; incluir inativa dá 400; remover ODS usada por desafio dá 409 `sdg_in_use`.
- **Desafios (#244):** `GET/POST /api/admin/editions/{edition_id}/challenges` (filtros `course_id`, `sdg_id` e `active`) e `PATCH /api/admin/challenges/{challenge_id}`. Uma ODS por desafio (D-03); a 2ª pode ir na descrição. Curso inativo, ODS inativa ou ODS não habilitada na edição dá `400 validation_error` em `course_id` ou `sdg_id`; no PATCH, só quando eles mudam. Sem limite de 3 a 5 desafios por curso (D-09).
- **Cursos (#225):** respostas no schema `Course` completo; filtros `search` e `active`; 409 `course_name_taken` e `course_in_use`.

### Resultado da edição (admin)

Ordem do fluxo: **calcular → finalistas → avaliação externa → pódio → homologar**.

| Passo | Chamada | Observações |
|---|---|---|
| Calcular | `POST /api/admin/editions/{edition_id}/results/calculate` | Nota final e posição no curso. Sem pontos do aluno (D-04). |
| Finalistas | `POST .../finalists` | Sem corpo: os 3 primeiros de cada curso. Com `project_ids`: a lista exata. |
| **Pódio (novo)** | `POST .../awards/calculate` | 1º a 3º **por categoria na edição inteira** (D-01). Botão novo na tela. |
| Homologar | `POST .../results/homologate` | 409 `awards_not_calculated` sem pódio; 409 `results_pending_scores` com nota de etapa pendente. |

- `ResultRow` ganhou `category_rank` e `award` (1 a 3, ou `null`).
- Vencedores públicos (`GET /api/public/editions/{edition_id}/winners`): pódio **por categoria**, ordenado por categoria e colocação. Agrupar a galeria por categoria (não por curso).

### Checklist desta seção

- [ ] Tela de edição da equipe só com o nome (`PATCH /api/teams/{team_id}`)
- [ ] Popup de convite com `invitable-students` e `{student_id}`
- [ ] Convite: tratar 404 e remover `invited_email`
- [ ] Equipe: `situation` e dados da desclassificação no lugar de `qualification`
- [ ] Categoria obrigatória: avisar no projeto e tratar `details.category` no envio de entrega
- [ ] Critérios valendo 10, sem exigir que somem o valor da etapa
- [ ] Publicação do edital: `stage_criteria` e 503
- [ ] Resultado: botão do pódio, `category_rank`, `award` e os dois 409 novos da homologação
- [ ] Vencedores agrupados por categoria
- [ ] Critérios da etapa: tela com `GET/PUT /api/admin/stages/{stage_id}/criteria`
- [ ] Encerrar edição: diálogo de confirmação, `{"confirm": true}` e os dois 409
- [ ] Telas de gestão de alunos, professores e avaliadores (lista, edição e status)
- [ ] Remover chamadas e telas de certificados

### Edições e JSON malformado (#122 e #71)

- O POST administrativo aceita `year` de **2000 a 2100**. O PATCH aceita
  **1 ≤ min_members ≤ max_members ≤ 20**. Valores fora dessas faixas retornam
  `400 validation_error`. As colunas existentes comportam os valores aceitos.
- JSON malformado retorna `400 parse_error`, com `error.details: null`.
  Trate-o como falha na montagem do corpo da requisição. Dados inválidos
  retornam `validation_error` e corpos acima do limite retornam
  `request_too_large`.

### Critérios de avaliação (#127)

| O quê | Chamada | Para o front |
|---|---|---|
| Listar | `GET /api/admin/editions/{edition_id}/criteria` | `200` com array de `Criterion`. |
| Criar | `POST /api/admin/editions/{edition_id}/criteria` | `201` com `Criterion`. Exige `name`. |
| Atualizar | `PATCH /api/admin/criteria/{criterion_id}` | `200` com `Criterion`. Envie pelo menos um campo. `409 criterion_in_use_by_evaluations` quando etapa vinculada já tem avaliação. |
| Excluir | `DELETE /api/admin/criteria/{criterion_id}` | `204` sem corpo. `409 criterion_linked_to_stage` se estiver vinculado a etapa. |

- As quatro rotas são administrativas. `401 not_authenticated` sem login, `403 permission_denied` para outros papéis e `404 not_found` se a edição ou o critério não existir.
- POST e PATCH recebem JSON. Campos desconhecidos, tipos inválidos ou valores fora dos limites dão `400 validation_error`. JSON malformado dá `400 parse_error`.
- `name` aceita de 1 a 150 caracteres após remover espaços das pontas e é único por edição sem diferenciar maiúsculas. Duplicata dá `409 criterion_name_taken`.
- `tiebreak_order` aceita `null` ou inteiro de 1 a 32767. Posição duplicada na edição dá `409 tiebreak_order_taken`. No PATCH, omitir `rubric` ou `tiebreak_order` mantém o valor, e `null` limpa.
- Edição `PUBLISHED` aceita as três operações de escrita, sujeitas às regras de cada rota. Edição encerrada permite leitura. As três operações de escrita devolvem `409 edition_closed`.

### Etapas e campos de entrega (#128)

| O quê | Chamada | Para o front |
|---|---|---|
| Listar | `GET /api/admin/editions/{edition_id}/stages` | `200`, array de `Stage` na ordem do cronograma, já com os campos de entrega. |
| Criar | `POST /api/admin/editions/{edition_id}/stages` | `201` com `Stage`. Envie campos novos sem `id`. |
| Consultar | `GET /api/admin/stages/{stage_id}` | `200` com `Stage` e os campos de entrega. |
| Atualizar | `PATCH /api/admin/stages/{stage_id}` | `200` com `Stage`. Se enviar `submission_fields`, a lista substitui o conjunto. Envie `kind` em cada item. Um item com `id` preserva suas propriedades omitidas. |

- As rotas são administrativas. Sem login retorna `401 not_authenticated`, outro papel retorna `403 permission_denied` e recurso inexistente retorna `404 not_found`.
- Só `SETUP` aceita escrita pela API. Edição publicada retorna `409 edition_published`, encerrada retorna `409 edition_closed` e posição duplicada retorna `409 stage_position_taken`.
- Envie datas com fuso e `max_score` como texto decimal de até duas casas (por exemplo, `"3.00"`). `formats` e `max_size_mb` só se aplicam a `FILE`. Valores inválidos retornam `400 validation_error`.
- `name` não pode ficar em branco; espaços nas pontas são removidos.
- `scored` tem padrão `true`: em `FORMATION` e `FINAL`, envie `false`. `FORMATION` é única por edição. Ao desativar a pontuação no PATCH, envie também `max_score: null`.
- Ideia, Protótipo Parcial e Momento Final do Pitch usam `SUBMISSION` com campos configuráveis. Entrega Preliminar é um marco de mentoria, sem nota nem entrega digital obrigatória (D-06).

### Entrega em texto (#399, item 5, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Tipo de campo `TEXT`** | `FieldType`, campos da etapa no admin | Novo tipo na configuração da etapa ("Texto"). Não leva `formats` nem `max_size_mb` (400 se vierem). |
| **Enviar texto** | `POST /api/projects/{project_id}/stages/{stage_id}/versions` | Item `{"field_id", "text"}`: texto não vazio, até 5.000 caracteres (400 fora disso). Vai em JSON ou no `items` do multipart. |
| **Ler texto** | `DeliverableItem.text` | Campo novo: o texto do item `TEXT`; nulo nos demais tipos. Em item `TEXT`, `content` vem nulo. Mostre o texto para o aluno e para o avaliador. |

### Critérios e pontuações da etapa (#129)

| O quê | Chamada | Para o front |
|---|---|---|
| Listar | `GET /api/admin/stages/{stage_id}/criteria` | `200`, array de `StageCriterion`: `{id, criterion: {id, name}, max_score}`. |
| Definir | `PUT /api/admin/stages/{stage_id}/criteria` | Corpo `{"items": [{"criterion_id", "max_score"}]}`. A lista **substitui** o conjunto (lista vazia desvincula tudo). `200` com o mesmo array do GET. |

- Só ADMIN. `401`, `403` e `404` (etapa inexistente) como nas outras rotas de edição.
- `max_score` vai como texto decimal (`"10.00"`), maior que 0 e até `99.99`. Número em vez de texto, campo extra ou item incompleto dão `400 validation_error`.
- A etapa precisa ser pontuada. Critério repetido ou de outra edição também dá `400 validation_error` (em `items`).
- Só edição em `SETUP` aceita o PUT: publicada dá `409 edition_published`, encerrada dá `409 edition_closed`.
- Os critérios não precisam somar o valor da etapa (D-02).

### Observações sobre integrantes por qualquer integrante (#399, item 4, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Quem registra** | `POST /api/teams/{team_id}/member-notes` | Agora **qualquer integrante ativo**, não só o líder. Libere `/academico/avaliacao-membro` para todos os integrantes; a lista de quem pode ser observado são os outros integrantes ativos, inclusive o líder. Erros: 403 **`permission_denied`** para quem não é integrante ativo (antes `not_team_leader`); 400 ao observar a si mesmo. O texto continua invisível para os alunos (anônimo entre eles); professor e admin veem o autor no `GET`. |

### Encerrar a edição (#130)

`POST /api/admin/editions/{edition_id}/close` com o corpo **exato** `{"confirm": true}`.

- `200` com a `Edition` já `CLOSED` e com `closed_at`. É irreversível: mostre um diálogo de confirmação antes.
- Corpo vazio, `false`, texto ou campo extra dão `400 validation_error`.
- Edição em configuração dá `409 edition_not_published`; já encerrada dá `409 edition_already_closed`.
- Os projetos da edição que não estão desclassificados passam a `COMPLETED`.
- A pré-carga dos critérios e categorias padrão **não** existe (foi para o backlog, #263): a edição nova nasce vazia.

### Busca de alunos antes de criar a equipe (#399, item 6, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Popup no criar equipe** | `GET /api/me/invitable-students?search=` | Mesma resposta de `/api/teams/{team_id}/invitable-students` (`PaginatedInvitableStudent`), para quem ainda não tem equipe. Use no `CreateTeamCard` e mande os escolhidos como `{"student_id": id}` em `invitations`. `search` com 3+ letras (400). Já tem equipe: 409 `student_already_in_team`; sem edição vigente: 409 `no_current_edition`. O próprio aluno não aparece. |
| **Prazo e limite nas duas buscas** (#399, 08/12) | `GET /api/me/invitable-students` e `GET /api/teams/{team_id}/invitable-students` | Fora do prazo de formação: **409 `formation_closed`** (a do líder aceita a janela extra da equipe, como o convite); mostre a mensagem e esconda a busca. Até **30 buscas por minuto** por usuário, somando as duas rotas: acima disso, **429 `throttled`** com `Retry-After` em segundos; o debounce de 300 ms já basta, só trate o 429 com uma mensagem. `page_size` acima de 20 vira 20 (o front já usa 20). |

### Gestão de usuários pelo admin (#258)

Para cada tipo (`students`, `teachers`, `external-evaluators`):

| O quê | Chamada | Para o front |
|---|---|---|
| Listar | `GET /api/admin/{tipo}` | Paginada, com `search` (nome, e-mail e, para aluno, matrícula), `active` e `course_id` (não vale para avaliador). |
| Consultar | `GET /api/admin/{tipo}/{user_id}` | `404` se não existir. |
| Atualizar | `PATCH /api/admin/{tipo}/{user_id}` | Só os campos enviados; e-mail não é editável. Aluno: `409 registration_number_taken`. |
| Ativar/desativar | `PATCH /api/admin/{tipo}/{user_id}/status` | Corpo `{"active": true}` ou `{"active": false}`; resposta `{user_id, active}`. Desativar derruba as sessões abertas; nada é excluído. |

### Certificados saíram do contrato (D-07)

Os certificados foram adiados (podem ser emitidos pela universidade). Estas rotas **saíram do contrato** e não existem no backend; não construa telas para elas:

- `GET /api/admin/editions/{edition_id}/certificate-templates`
- `PUT /api/admin/editions/{edition_id}/certificate-templates/{certificate_type}`
- `GET /api/me/certificates`

Os schemas `Certificate`, `CertificateTemplate`, `CertificateTemplateWrite` e o enum `CertificateType` também saíram. Se o tema voltar, ele está no backlog (#263).

### Paginação, filtros e validação (teste com Schemathesis, 26/11)

| O quê | Onde | Para o front |
|---|---|---|
| **Página inexistente** | todas as listas paginadas | `?page=` além da última (ou inválida) responde **404 `not_found`** ("Página inválida."). Ao apagar o último item de uma página, volte para a anterior. |
| **`page_size`** | todas as listas paginadas | Sem erro: ausente, inválido ou menor que 1 usa 20; acima de 100 vira 100. |
| **Filtro inválido** | rotas com filtro em query (`active`, `status`, `course_id`, `unread`...) | **400 `validation_error`** com o filtro em `details`. `GET /api/notifications?unread=abc` passou a dar 400 (antes ignorava). |
| **Solicitações de liderança do professor** | `GET /api/teacher/leadership-requests` | Agora vem **paginado** (`{count, next, previous, results}`), como o contrato já dizia. Antes vinha uma lista solta. |
| **ODS com datas** | `GET/POST/PATCH /api/admin/sdgs` | A resposta passa a trazer `created_at` e `updated_at`, como o schema `Sdg`. |
| **Regras declaradas no contrato** | cadastros do admin | Nomes obrigatórios não aceitam texto vazio (`minLength: 1`); domínio de e-mail tem `pattern`; curso repetido ao editar professor dá 400. A API já fazia isso; agora o contrato mostra. |
| **Avaliação em etapa sem nota** (#290) | `GET /api/projects/{project_id}/stages/{stage_id}/evaluation` | Etapa de formação ou não pontuada responde **404** (antes 200 com `max_score: "None"`). Só abra o formulário em etapa SUBMISSION pontuada. |
| **ODS: POST e PATCH incompletos** (#290) | `POST/PATCH /api/admin/sdgs` | POST sem `number` ou `title` e PATCH sem nenhum campo respondem 400 `validation_error` (antes 500 e 200). |
| **Mais limites no contrato** (#290) | formulário final, cadastro do aluno, prorrogação, retificação, observações | `order` da pergunta vai até 32767; `registration_number`, `reason` da prorrogação e da retificação com `minLength: 1`; `member_id` com `minimum: 1`. |

### Mensagem no convite e no pedido de entrada (#399, item 3, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Recado no convite** | `POST /api/teams/{team_id}/invitations` e itens de `invitations` no `POST /api/teams` | Campo opcional **`message`** (até 300 caracteres) junto de `student_id` ou `email`. Volta em `Invitation.message` (`""` quando não há); mostre ao convidado em `/api/me/invitations`. |
| **Recado no pedido de entrada** | `POST /api/teams/{team_id}/join-requests` | Corpo agora opcional **`{"message"}`** (até 300 caracteres); sem corpo continua valendo. Volta em `JoinRequest.message`; mostre ao líder na lista de pedidos. Campo desconhecido: 400. |

### Casos atípicos do professor (#304, 28/11)

| O quê | Onde | Para o front |
|---|---|---|
| **Publicar exige professores** | `POST /api/admin/editions/{edition_id}/publish` | Nova pendência **`details.teachers`** em `publication_requirements_not_met`: algum curso com desafio não tem professores ativos suficientes para o `min_evaluations` das etapas. A mensagem lista os cursos. Mostre junto das outras pendências. |
| **Equipe não ativa não é avaliada** | `PUT /api/projects/{project_id}/stages/{stage_id}/evaluation` | Equipe desclassificada ou desfeita: **400 `validation_error`** com `details.team`. Esconda o botão de avaliar para essas equipes na lista do professor. |
| **Pedido de liderança cancelado pela coordenação** | `GET /api/teacher/leadership-requests` e `GET /api/teams/{team_id}/leadership-requests` | Quando o admin define o líder, o pedido pendente vira `CANCELLED` com `decision_justification` "Liderança definida pela coordenação." Trate `CANCELLED` como encerrado. |
| **Confirmar antes de finalizar a avaliação** (P7, 28/11) | `PUT /api/projects/{project_id}/stages/{stage_id}/evaluation` com `status: FINALIZED` | Antes de enviar, peça confirmação: "Depois de finalizada, a avaliação não pode ser alterada; só a coordenação corrige." Até lá, o professor salva como rascunho (`DRAFT`) quantas vezes quiser. |
| **Desafio exige professores no curso** (P4, #317) | `POST /api/admin/editions/{edition_id}/challenges` e `PATCH /api/admin/challenges/{challenge_id}` | Em edição publicada, criar, reativar ou trocar o curso do desafio sem professores ativos suficientes no curso dá **400 `validation_error`** em `details.course_id`. Mostre a mensagem junto do campo de curso. Editar só a descrição não é afetado. |
| **Janela extra de formação vale para o projeto** (S1, #319) | `PUT /api/teams/{team_id}/project/challenge`, `.../category`, `.../details` e `PATCH /api/teams/{team_id}` | Com `formation_extended_until` no futuro (equipe que ganhou 48h para repor a vaga), o líder pode escolher desafio e categoria, editar os dados e renomear a equipe mesmo com a etapa de formação encerrada. Não esconda essas telas só pelas datas da etapa: considere também `formation_extended_until`. |
| **Curso de aluno em equipe** (S8, #322) | `PATCH /api/admin/students/{user_id}` | Trocar o curso de aluno que está em equipe ativa de edição não encerrada dá **400 `validation_error`** em `details.course_id`. Mostre a mensagem junto do campo de curso. |
| **Pendentes cancelados no fim da formação** (S9, #324) | `GET /api/me/invitations`, `GET /api/me/join-requests` e listas da equipe | Quando a formação da equipe acaba, convites e pedidos de entrada pendentes viram `CANCELLED`. Trate como encerrados (sem botão de responder). |

### Chamado: data da resposta (#399, item 2, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Data da resposta** | `GET /api/support/tickets/{ticket_id}`, listas e `PATCH /api/admin/support/tickets/{ticket_id}` | Campo novo **`responded_at`** (date-time ou `null`, só leitura) em `SupportTicket` e `SupportTicketAdmin`. Mostre "Respondido em DD/MM/AAAA HH:MM" junto da resposta. É nulo enquanto não há resposta; muda quando o admin troca o texto da resposta. |

### Preparar e excluir edição (admin, #352, #354 e #355, 01/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Prontidão para publicar** (#352) | `GET /api/admin/editions/{edition_id}/publication-readiness` | Devolve `{ready, pending}`, com as mesmas pendências do 409 `publication_requirements_not_met` do publicar. Monte a página "Preparar edição" só com `pending`, sem repetir regra. Edição fora de `SETUP`: 409 `edition_not_in_setup`. |
| **Uma edição publicada por vez** (#354) | `pending` da rota acima e `details` do 409 de `POST .../publish` | Chave nova **`published_edition`**: já existe edição publicada; a mensagem traz o nome dela. Mostre a mensagem como vem e mantenha "Publicar" desabilitado enquanto `ready` for `false`. A pendência some quando a anterior é encerrada. Criar edição em `SETUP` continua livre. |
| **Excluir edição em configuração** (#355) | `DELETE /api/admin/editions/{edition_id}` | Só ADMIN e só para `status = SETUP` (esconda o botão nas demais). 204 sem corpo. Peça confirmação: apaga desafios, categorias, critérios, etapas, ODS habilitadas, avaliadores vinculados e o formulário da final; cursos e ODS do catálogo ficam. Erros pelo `error.code`: 409 `edition_not_in_setup` (a edição já foi publicada; recarregue) e 409 `edition_in_use` (há equipe, projeto ou resultado; nada é apagado). Depois do 204, invalide a lista de edições. |

### Rodada de sugestões da homologação (#399, 04/12)

| O quê | Chamada | Para o front |
|---|---|---|
| **Descrição da etapa** (item 1) | `POST /api/admin/editions/{edition_id}/stages`, `PATCH /api/admin/stages/{stage_id}`; leitura em `Stage` e `StageSchedule` | Campo **`description`** (texto, até 2.000 caracteres, opcional, `""` por padrão). No admin, um campo de texto no formulário da etapa, editável enquanto a edição está em configuração, como os demais. Para o aluno, mostre o texto onde a etapa aparece: entrega (`StageDeliverable.stage`), painel (`DashboardStage.stage`) e cronograma público. Texto vazio: não mostre nada. |

---

## 1. Projeto: o `PUT /api/teams/{team_id}/project` foi removido

**Fazer:** apagar a chamada antiga e usar 3 chamadas, todas só para o **líder ativo** da equipe (403 `not_team_leader` para os demais) e só **durante a formação** (409 `formation_closed` depois).

| Passo | Chamada | Corpo | Observações |
|---|---|---|---|
| 1. Desafio (RF29) | `PUT /api/teams/{team_id}/project/challenge` | `{"challenge_id": 15}` | **Cria o projeto** se ainda não existe. 400 `challenge_not_eligible` se o desafio for inativo, de outra edição ou de curso sem integrante ativo. |
| 2. Dados (RF30) | `PUT /api/teams/{team_id}/project/details` | `{"title": "...", "summary": "...", "objective": "..."}` | `title` (máx. 200) e `summary` obrigatórios; `objective` opcional. Serve para cadastrar e para editar. 409 `challenge_not_selected` se o passo 1 não foi feito. 409 `project_title_taken` (título único na edição, sem diferenciar maiúsculas e espaços extras). |
| 3. Categoria (RF30/RF49) | `PUT /api/teams/{team_id}/project/category` | `{"category_id": 2}` | 409 `project_not_found` se o passo 1 não foi feito. 400 `category_not_available`. Pode trocar até o fim da formação, mas não pode limpar. |

Todas devolvem 200 com o `Project` atualizado. Os corpos não aceitam campos extras (400).

**Fazer:** a tela deve seguir essa ordem (desafio → dados → categoria). Habilitar "dados" só depois de haver desafio, e "categoria" só depois de existir projeto. As listas de desafios e categorias continuam vindo de `GET /api/teams/{team_id}/project/options`.

### Formato novo do `Project` (`GET /api/teams/{team_id}/project`)

| Campo | Antes | Agora |
|---|---|---|
| `challenge` | sempre objeto | **objeto ou `null`** (null = desafio ainda não escolhido) |
| `category` | objeto ou null | sem mudança (objeto ou `null`) |
| `title`, `summary` | sempre preenchidos | **`""` (string vazia)** até o líder salvar os dados (RF30) |
| `objective` | string ou `null` | **sempre string** (pode ser `""`), nunca `null` |

**Fazer:**
- Remover qualquer `project.challenge.title` / `challenge.course.slug` sem checar `null` antes.
- Considerar "projeto incompleto" quando `challenge === null` **ou** `title === ""` **ou** `summary === ""` **ou** `category === null`. A entrega (item 4) exige desafio, título e resumo, senão volta 400 `validation_error`.
- Não tratar `objective === null`; o teste de "vazio" passa a ser `objective === ""`.

---

## 2. Desafio sem `title`, curso sem `slug`

**`ChallengeSummary`** (dentro de `Project`, `ProjectOptions` etc.) e **`PublicChallenge`** (vitrine pública):

- **Removido:** `title`.
- **Obrigatório agora:** `description`.
- **Fazer:** em todo lugar que mostra o nome do desafio (seleção do desafio na equipe, página do projeto, vitrine e detalhe público, listas de finalistas), exibir `description`. Se o texto for longo, truncar na interface.
- Aviso: o `Challenge` das rotas de **admin** (`/api/admin/editions/{id}/challenges`) ainda traz `title` nos exemplos do contrato. Não remover o título das telas de admin sem confirmar.

**`CourseSummary`** (curso dentro de projeto, desafio, vínculo de avaliador etc.):

- **Removido:** `slug`. Sobram `{id, name}`.
- **Fazer:** buscar `course.slug` / `.slug` no código e trocar por `name` (ou `id` para chave). Isso inclui filtros, `key` de listas e rotas montadas com slug.
- Os schemas do **próprio curso** (`/api/admin/courses`, `/api/courses`) também perderam o `slug`, e o erro de duplicidade agora é `409 course_name_taken` (#225).

---

## 3. Login com Microsoft: sessão por cookie, sem token

`POST /api/auth/sessions/microsoft` com `{"code": ...}` (corpo da requisição inalterado).

**Resposta 200 (antes → agora):**

```json
// antes
{"token": "eyJ...", "role": "...", "profile_completed": false}
// agora (sem token)
{"user_id": 42, "name": "Ana Ribeiro", "email": "ana@a.catolica-to.edu.br", "role": "STUDENT", "profile_completed": false}
```

**Fazer:**
1. Parar de ler/guardar `token` (localStorage, header `Authorization`). A credencial é o **cookie de sessão**.
2. Toda requisição à API com `credentials: 'include'` (fetch) ou `withCredentials: true` (axios).
3. Toda requisição que altera estado (POST/PUT/PATCH/DELETE) envia o header **`X-CSRFToken`**. O valor vem de `GET /api/auth/csrf`. Pedir uma vez ao abrir o app e de novo depois do login, e repetir o header em cada chamada.
4. Guardar `user_id`, `name`, `email`, `role` e `profile_completed` do corpo da resposta para a sessão da interface. Para recarregar a página, usar `GET /api/auth/me`.
5. A sessão **expira com 30 minutos sem requisição** e é renovada a cada requisição. Qualquer 401 em rota autenticada deve limpar o estado local e mandar para o login.
6. Se `profile_completed === false`: aluno vai para o autocadastro (RF19, `POST /api/auth/students`); professor vai para a escolha de cursos (item 7).
7. Tratar os erros novos:
   - 401 `invalid_credentials` (código inválido, expirado, já usado ou de outro tenant)
   - 403 `domain_role_mismatch` (domínio de e-mail não permitido)
   - 403 `inactive_account`
   - 409 `microsoft_identity_mismatch`
   - 503 `external_service_error` (Microsoft fora do ar ou login não configurado)

---

## 4. Entrega da etapa (`POST /api/projects/{project_id}/stages/{stage_id}/versions`)

Só o **líder**. Agora aceita dois formatos de corpo.

**A) Só links: `application/json`**

```json
{
  "items": [
    {"field_id": 31, "link": "https://github.com/equipe/projeto"},
    {"field_id": 32, "link": "https://youtu.be/abc123"}
  ],
  "notes": "Correção do relatório."
}
```

`items` agora é um **array de objetos** (antes era uma string JSON). Mínimo 1 item, um por campo da etapa, sem repetir `field_id`. Todos os campos obrigatórios devem constar.

**B) Com arquivos: `multipart/form-data`** (use `FormData`)

| Campo do form | Conteúdo |
|---|---|
| `items` | **string** `JSON.stringify([...])`. Item de link: `{"field_id": 31, "link": "..."}`. Item de arquivo: `{"field_id": 32, "file_index": 0}` |
| `files[]` (ou `files`) | os arquivos. O `file_index` é a posição do arquivo na ordem em que foram anexados |
| `notes` | opcional |

Cada item tem **ou** `link` **ou** `file_index`, nunca os dois, e o tipo tem que bater com o do campo (campo LINK recebe link; campo FILE recebe arquivo). Arquivo sobrando ou `file_index` inexistente é 400. Não defina `Content-Type` manualmente no multipart (o navegador coloca o `boundary`).

**Fazer:**
- Se a etapa tiver algum campo FILE, montar `FormData`; senão, pode enviar JSON.
- Validar no cliente (só para ajudar o usuário; o servidor é quem manda): extensão conforme os formatos do campo, tamanho máximo do campo, arquivo não vazio.
- Tratar os erros:
  - 400 `file_format_not_allowed` (extensão fora do permitido; executáveis e scripts nunca entram)
  - 400 `file_too_large`
  - 400 `validation_error` (campo obrigatório faltando, item repetido, projeto sem desafio/título/resumo, tipo do item errado)
  - 409 `stage_not_open` (**novo**: a etapa ainda não abriu)
  - 409 `stage_deadline_closed` (considera a prorrogação da equipe)
  - 409 `team_incomplete`, 409 `team_disqualified`, 409 `edition_closed`
  - 503 (**novo**: armazenamento de arquivos indisponível; mostrar "tente novamente")
- Resposta 201 é a versão registrada (comprovante).

### Download de arquivos da entrega

`DeliverableItem.file_url` **mudou de URL pública para caminho autenticado**:

```json
{"id": 301, "field_id": 32, "type": "FILE", "link": null,
 "file_url": "/api/deliverable-items/301/file", "file_name": "relatorio.pdf", "size_bytes": 1048576}
```

Para item de link, `file_url` é `null`.

**Fazer:**
- Montar o endereço como `<base da API>` + `file_url` (é um caminho relativo, não uma URL completa).
- O arquivo só baixa com sessão ativa. Usar `<a href download>` na mesma origem, ou `fetch(..., {credentials: 'include'})` + `Blob`. **Não** dá para usar em `<img src>`, `<iframe>` ou abrir em outro domínio sem cookie.
- A resposta vem como `attachment` (baixa direto, sem pré-visualização no navegador).
- Erros: 403 `project_access_denied` (aluno fora da equipe, professor sem vínculo com o curso do desafio) e 404 (item inexistente, de link, ou arquivo removido do armazenamento).
- Quem acessa: STUDENT integrante ativo, TEACHER com vínculo ativo no curso do desafio, ADMIN.

---

## 5. Avaliação do professor (`PUT /api/projects/{project_id}/stages/{stage_id}/evaluation`)

**Códigos de erro mudaram. Quebra a lógica que decide mensagem pelo `code`.**

| Situação | Antes | Agora |
|---|---|---|
| Avaliação já finalizada | 409 `evaluation_already_finalized` | **400 `validation_error`** |
| Prazo de avaliação encerrado | 409 `evaluation_period_closed` | **400 `validation_error`** |
| Entrega inválida / critério repetido / critério de outra etapa | (não existia) | **400 `validation_error`** |
| Professor sem vínculo com o curso | 403 genérico | **403 `teacher_not_in_course`** |
| Edição encerrada | 409 `edition_closed` | 409 `edition_closed` (igual) |
| Nota fora da faixa | 400 `points_out_of_range` | igual |

**Fazer:**
- Remover os `case` de `evaluation_already_finalized` e `evaluation_period_closed`.
- Para `validation_error`, mostrar `error.message` (e `error.details` se houver). Não dá mais para diferenciar pelo `code`.

**Regras novas que a tela deve respeitar (para não gerar 400 à toa):**
- Só pode avaliar projeto com **entrega válida** (versão enviada dentro do prazo da equipe, com a prorrogação).
- **Finalizar** (`status: FINALIZED`) só é aceito **depois do prazo de entrega da equipe**. **Rascunho** (`DRAFT`) pode ser salvo antes. Desabilitar o botão "Finalizar" antes do prazo e explicar o motivo.
- Um item por critério da etapa, sem repetir, e só critérios daquela etapa.
- `FINALIZED` exige todos os critérios preenchidos e torna a avaliação imutável.

### Painel do professor (`GET /api/teacher/projects`)

Uma linha por projeto e etapa de entrega pontuada, só de edição publicada.

- `deliverable_status`: `SUBMITTED` (enviou no prazo da equipe), `NOT_SUBMITTED` (sem versão, prazo aberto) ou `NOT_DELIVERED` (sem versão, prazo encerrado). Mapear os 3 valores para rótulo e cor.
- Filtro `pending_only`: devolve só `SUBMITTED` que **este** professor ainda não finalizou.
- Cada linha tem `evaluation_count`, `min_evaluators` e `my_evaluation_status`.

---

## 6. Convites: `Invitation.student`

- Antes: `student` podia ser `null` e tinha o formato de `UserSummary`.
- Agora: `student` **nunca é null** e só tem `{"user_id": 42, "name": "João Lima"}`.
- O campo `invited_email` saiu (#231); o convite por e-mail vai no corpo, não na resposta.

**Fazer:** remover o `student?.` / checagem de null e qualquer uso de outros campos do aluno (e-mail, perfil etc.) nas telas de convites (`/api/me/invitations`, `/api/teams/{id}/invitations`).

---

## 7. Cadastro do professor no primeiro acesso (`POST /api/auth/teachers`)

Deixou de ser "proposto". Corpo inalterado (`TeacherProfileCreate`).

- A escolha dos cursos é **única**: uma nova tentativa recebe **409 `teacher_profile_exists`**. Depois disso só o admin altera os cursos.
- Os vínculos já nascem **ativos** e dão escopo de avaliação imediatamente.
- Erro novo: 400 `registration_rejected` (curso inexistente ou inativo).

**Fazer:** antes de enviar, mostrar uma tela de **confirmação** ("não poderá alterar depois, apenas o administrador"). Em 409, mandar o professor para a tela inicial em vez de reabrir o formulário.

---

## 8. Admin: domínios de e-mail institucionais (RF02), tela nova

Só ADMIN (403 para os demais).

| Ação | Chamada | Corpo |
|---|---|---|
| Listar | `GET /api/admin/email-domains` | — |
| Cadastrar | `POST /api/admin/email-domains` | `{"name": "a.catolica-to.edu.br", "role": "STUDENT", "active": true}` (`active` padrão `true`, `name` máx. 100) |
| Editar / ativar / desativar | `PATCH /api/admin/email-domains/{domain_id}` | qualquer campo de `name`, `role`, `active` (pelo menos um) |

Objeto devolvido: `{"id", "name", "role", "active"}`. `role` só aceita `STUDENT` ou `TEACHER`.

- **Não há DELETE.** Para "remover", enviar `{"active": false}`.
- O servidor normaliza `name` para minúsculas e sem espaços. Mostrar o valor devolvido, não o digitado.
- Erros: 400 (formato de domínio inválido, `role` inválido), 409 `email_domain_taken` (unicidade sem diferenciar maiúsculas), 404 no PATCH.
- Em corpo com campo desconhecido o servidor responde 400.

---

## 9. Ajustes menores

- **Avaliador externo** (`ExternalEvaluatorCreate` e `ExternalEvaluatorAdminUpdate`): `institution` com **máximo 150 caracteres** (antes 200). Ajustar o `maxLength` dos formulários.
- **Exemplos de resposta:** o `slug` do curso saiu de 36 operações. Se o frontend usa mocks baseados nos exemplos, regenerar.

---

## 10. Canvas e SWOT na entrega da etapa (#169 e #170)

O professor pediu que o Business Model Canvas e a matriz SWOT sejam preenchidos no sistema. O admin escolhe, por etapa, se a entrega exige um deles, os dois ou nenhum, como qualquer outro campo de entrega (com `required`). Não há nota própria: o professor avalia pelos critérios que já existem.

**Fazer:**

- `FieldType` (campo `type` de `DeliverableField` e de `DeliverableItem`) ganha dois valores: `CANVAS` e `SWOT`. Hoje o frontend só trata `LINK` e `FILE`; tratar os dois novos, senão a etapa com canvas ou SWOT fica sem tela de preenchimento.
- `DeliverableField` de `CANVAS` e `SWOT` vem com `formats: null` e `max_size_mb: null`. Não mostrar upload nem campo de link para eles.
- `POST /api/projects/{project_id}/stages/{stage_id}/versions` aceita um terceiro tipo de item, com `content`. Em cada item vai **só um** entre `link`, `file_index` e `content` (senão 400). Funciona em JSON e em multipart (`items` em string JSON).
- `GET /api/projects/{project_id}/deliverables` e a resposta do `POST` trazem `content` em cada item: o objeto do canvas ou do SWOT, ou `null` para link e arquivo. Aluno, professor e admin recebem o conteúdo.

**Formato fixo do `content`** (chaves exatas; chave desconhecida é 400):

Canvas (`type: "CANVAS"`): um texto por bloco, **os nove obrigatórios**.

```json
{
  "field_id": 31,
  "content": {
    "customer_segments": "Gestores de condomínios e escolas",
    "value_propositions": "Reduzir o desperdício de água",
    "channels": "Aplicativo e site",
    "customer_relationships": "Suporte por chat",
    "revenue_streams": "Assinatura mensal",
    "key_resources": "Sensores e servidor",
    "key_activities": "Desenvolver e testar o sensor",
    "key_partnerships": "Laboratório do campus",
    "cost_structure": "Hardware e hospedagem"
  }
}
```

SWOT (`type: "SWOT"`): uma lista de textos por quadrante, **ao menos um texto em cada**.

```json
{
  "field_id": 32,
  "content": {
    "strengths": ["Equipe de 5 pessoas"],
    "weaknesses": ["Pouco orçamento"],
    "opportunities": ["Edital do campus"],
    "threats": ["Concorrente com preço menor"]
  }
}
```

**Limites** (a tela deve impor antes de enviar): cada texto não vazio e com no máximo 5000 caracteres; cada quadrante do SWOT com de 1 a 20 textos. Fora disso o envio volta 400 `validation_error`, com a mensagem dizendo qual bloco ou quadrante falhou (`details.items`).

**Regras que a tela deve refletir:**

- Campo obrigatório exige o item completo. Campo opcional pode ficar sem item, mas um item enviado precisa estar completo (todos os blocos, ou todos os quadrantes).
- Cada envio cria uma versão nova e nada muda depois de enviado. Para corrigir, a tela reenvia tudo (todos os campos obrigatórios) como nova versão, como já é com links e arquivos.
- Mostrar o conteúdo como **texto puro**, sem interpretar HTML: o backend guarda o que o aluno digitou.
- Um corpo acima de 2,5 MB volta como 400 em HTML, fora do formato de erro da API. Com o limite de 5000 caracteres na tela isso não deveria acontecer.

**Em aberto:** os nomes e a lista de blocos ainda precisam ser confirmados com o professor (P-47 em `api-pendencias.md`). Se mudarem, o contrato muda junto.

---

## 11. Entregas e comprovante: nomes de campo (#187)

As respostas passam a usar os nomes do contrato. Os antigos deixam de existir, sem período de transição.

| Rota | Onde | Antes | Agora |
|---|---|---|---|
| `GET /api/projects/{project_id}/deliverables` | `stage` | `position` | `order` |
| idem | `stage` | `type` | `kind` |
| idem | `stage` | `points_value` | `max_score` (texto, ex.: `"3.00"`, ou `null`) |
| idem | `stage` | (não vinha) | `evaluation_ends_at` (data e hora ou `null`) |
| idem | `fields[]` | `type` | `kind` |
| idem | `versions[]` | `version_number` | `number` |
| `POST /api/projects/{project_id}/stages/{stage_id}/versions` | resposta 201 | `version_number` | `number` |
| `GET /api/deliverable-versions/{version_id}/receipt` | `stage` | `position` | `order` |

`items[].type` **não** mudou, e o corpo do envio também não.

**Fazer:** trocar os nomes nas telas de entrega e de comprovante.

---

## 12. Adiar o prazo de uma etapa publicada (#333)

| O quê | Chamada | Para o front |
|---|---|---|
| **Adiar o prazo** | `POST /api/admin/stages/{stage_id}/deadline-extensions` com `{"ends_at", "reason", "evaluation_ends_at"?}` | Só admin, edição publicada, antes de o prazo vencer; só adia. Resposta 201 com as datas anteriores e novas. Erros: 409 `edition_not_published`, `edition_closed`, `stage_deadline_closed`; 400 em `details`. Mande `evaluation_ends_at` quando o novo prazo alcançar o fim da avaliação. |
| **Prorrogação de equipe** | mesma rota de antes | Se a etapa for adiada para depois da prorrogação, a equipe fica com o prazo da etapa. A equipe que já tem prorrogação na etapa não recebe outra, mesmo que o adiamento a ultrapasse. (409 `deadline_extension_already_granted`) |

**Fazer:** botão "Adiar prazo" na tela de etapas da edição publicada, com justificativa.

---

## 13. Confirmar antes de encerrar a edição (#217, A5)

`POST /api/admin/editions/{edition_id}/close` é irreversível: depois dele nem o admin corrige nota, desclassificação, avaliador ou resultado. A rota não mudou.

**Fazer:** diálogo de confirmação no botão de encerrar, avisando que é definitivo e pedindo para conferir notas e resultados antes.

---

## 14. Campos novos nas telas de equipe (#338)

Resposta ao pedido sobre campos que o contrato não tinha. Nada foi removido.

| Rota | Campo novo | Para o front |
|---|---|---|
| `GET /api/me/dashboard` | `min_members`, `max_members` (inteiro ou `null`) | Vagas da equipe. A criação exige de `min_members - 1` a `max_members - 1` convites. `null` sem edição publicada. |
| `GET /api/teams` | `leader` (`{name, course: {id, name}}` ou `null`) | Líder no cartão. `null` = equipe sem líder. |
| Respostas `Invitation` | `leader` (mesmo formato) | Líder **atual**, não necessariamente quem convidou: rotular "Líder". |
| Respostas `Invitation` | `expires_at` (data e hora ou `null`) | Prazo para responder; substitui o fim da formação calculado na tela. `null` em convite que não está `PENDING`. |

**Já dá para obter:**

- Cursos e vagas da equipe do convite: `GET /api/teams?search={team.code}`, item com o mesmo `id`. Equipe cheia, desclassificada ou desfeita não aparece.
- Solicitação de liderança (professor): projeto e curso em `GET /api/teams/{team_id}/project` (`title`, `challenge.course.name`); integrantes em `GET /api/teams/{team_id}`; etapa pelas datas de `GET /api/public/editions/current`. Filtro por curso no cliente, depois de carregar todas as páginas. Em pedido pendente não há líder atual.
- Observações sobre integrantes: equipe e projeto nas mesmas rotas; semestre pelo `edition_id` cruzado com as edições públicas; etapa comparando `created_at` às datas das etapas (só na edição vigente).

**Não entra (remover ou derivar na tela):** `description` e `interest_area` (e o filtro), `previous_leader` (aviso genérico quando nenhum integrante é `LEADER`), `JoinRequest.message`, `reason` (cortar `justification`), `attachment`, `summary` (cortar `text`) e `author_role_label` (texto fixo "Líder").

---

## 15. Pendências do frontend de 30/11 (#341)

| Pedido | Resposta |
|---|---|
| ODS com `description: null` | Corrigido em `POST` e `PATCH`; `icon: null` também. A resposta traz texto vazio. |
| Consultar o resultado | `GET /api/admin/editions/{edition_id}/results` (`EditionResults`), sem recalcular; vale depois de homologado. `excluded` continua só com ids e motivo. |
| Avaliações para retificar | `GET /api/admin/projects/{project_id}/evaluations` (lista de `AdminEvaluation`, só finalizadas). A retificação está `confirmed` e pode ser usada. |
| Histórico de ajustes | `GET /api/admin/stages/{stage_id}/deadline-extensions`, `GET /api/admin/teams/{team_id}/deadline-extensions` e `GET /api/admin/evaluations/{evaluation_id}/rectifications` (listas sem paginação). Não há auditoria geral: são essas as listagens. Em `Rectification`, `stage_score` é a nota atual. |
| Quem desclassificou | `Team.disqualified_by_name`, preenchido só para o admin; nulo para aluno e professor. |
| Motivo ao desativar curso | **Não entra**: tirar o motivo da tela. Desativar é reversível e não apaga nada. |
| Situação da equipe no painel do professor | `TeacherProjectRow.team_status`; `pending_only=true` não lista equipe desclassificada nem desfeita. Dispensa a consulta por equipe. |
| Busca de equipes pelo código | Já funciona: `GET /api/teams?search=` procura nome e código. Equipe sem vaga não aparece; o convite dela fica sem cursos e vagas. |

## 16. Campos descritivos do projeto (#417)

| Campo | Limite |
|---|---|
| `problem`, `methodology` | 1.000 |
| `target_audience`, `location` | 200 |
| `advisor_name` | 150 |
| `advisor_email` | e-mail válido |
| `reference_url` | 1.000, só `http` ou `https` |

- `PUT /api/teams/{team_id}/project/details` aceita os 7, todos opcionais. **Campo omitido fica em branco**: envie sempre os 7, com o que veio do `GET`.
- `Project` (também no painel do aluno) devolve os 7 sempre como texto, `""` quando vazio.
- `GET /api/public/projects/{project_id}` passa a responder `PublicProjectDetail`: o `PublicProject` mais `objective`, `problem`, `methodology`, `target_audience`, `location`, `advisor_name` (no lugar do `advisor` proposto) e `reference_url`. **`advisor_email` não sai em rota pública.** Listagem, vencedores e finalistas não mudam.
- Avise no formulário que, menos o e-mail, esses dados aparecem na vitrine pública.

---

## 17. Aceite dos Termos de uso e da Política de privacidade (#418)

**Publicar API e front na mesma janela:** a API recusa o cadastro do front antigo.

- `POST /api/auth/students` e `/teachers` exigem `accepted_terms_version` (a `terms_version` da sessão). Sem o campo ou com versão antiga: 400 `validation_error` em `accepted_terms_version`, e nenhum perfil é criado.
- Login (Microsoft e senha) e `GET /api/auth/me` devolvem `terms_version` (texto) e `terms_pending` (booleano). `terms_pending` só é `true` para aluno ou professor **com** perfil e sem aceite da versão atual.
- Novo `POST /api/auth/terms-acceptance` com `{"accepted_terms_version"}` → 204 (repetir também dá 204). Só aluno e professor com perfil; os demais recebem 403. Versão diferente da atual: 400; releia a sessão e peça para recarregar.
- Para quem já tem cadastro, a obrigação é só de tela: as outras rotas não são bloqueadas.

---

## 18. Declaração do projeto (#418)

**Publicar API e front na mesma janela:** a API recusa o cadastro de projeto do front antigo.

- `PUT /api/teams/{team_id}/project/details` aceita `accept_declaration` (booleano). Enquanto o projeto não tiver o registro (cadastro novo ou projeto já existente), precisa ir `true`; senão, 400 `validation_error` em `accept_declaration` e nada é gravado.
- `Project` (também no painel do aluno) devolve `declaration_accepted_at` (data e hora ou nulo). Com valor, esconda a caixa e não envie o campo. Quem marcou não sai na resposta.

---

## 19. As 17 ODS

Sem mudança no contrato. As listas de ODS passam a trazer as 17 (antes, 1, 2, 3, 9 e 16): confira telas e mocks que supõem cinco. O admin continua escolhendo as de cada edição; o regulamento de 2026 aceita 1, 2, 3, 9 e 16.

---

## 20. Vídeos de orientação por etapa

- `Stage` (admin) e `StageSchedule` (cronograma público, entregas do projeto e painel do aluno) ganham `videos`: lista de `{title, url}`, vazia quando não há. Campo obrigatório no schema: atualize tipos e mocks.
- Nova rota `PUT /api/admin/stages/{stage_id}/videos` com `{"videos": [{title, url}]}` → 200 `Stage`. Substitui a lista inteira; `[]` limpa. Só admin; vale em configuração e publicada; encerrada: 409 `edition_closed`.
- Até 10 itens; `title` obrigatório (150); `url` `http`/`https` (500). Erro: 400 `validation_error` em `details.videos`. Mais de 10, título longo e link inválido vêm como lista de mensagens; título em branco, campo ausente ou extra vêm por item (`details.videos["0"].title`).
- `POST` e `PATCH` da etapa recusam `videos` (400): o formulário da etapa não deve enviá-lo.
- No front, só renderize link `http`/`https`.

---

## 21. Edição nova nasce preenchida

**Publicar o front antes ou junto da API:** sem os níveis do Quadro 1, a tela mostra o texto oficial como rubrica não preenchida.

- Sem mudança no contrato. `POST /api/admin/editions` passa a gravar 2 categorias ativas (sem descrição) e os 7 critérios do Quadro 1, com `tiebreak_order` 1 em "Observância das regras propostas" e 2 em "Clareza e objetividade dos resultados". Edições existentes não mudam.
- `rubric` vem com uma linha por nível: `Insatisfatório (0 a 2,5): <texto>`, depois `Regular (2,6 a 5,0)`, `Bom (5,1 a 7,4)` e `Excelente (7,5 a 10)`.
- Telas e mocks não podem supor edição nova sem critérios ou categorias. Cadastrar nome repetido dá 409 `criterion_name_taken` ou `category_name_taken`; usar a posição 1 ou 2 de desempate dá 409 `tiebreak_order_taken`.
- Ligar os critérios às etapas, com o peso, continua manual.

---

## 22. Textos do projeto editáveis ao longo do desafio

- `Project` (também no painel do aluno) ganha `details_editable_until` (data e hora ou nulo). Campo obrigatório no schema: atualize tipos e mocks.
- Com valor, `PUT /api/teams/{team_id}/project/details` está liberado até essa data, mesmo com a formação encerrada: é o maior entre o fim da formação (ou a janela extra) e os prazos de entrega da equipe, com prorrogação. Nulo trava os textos (antes da formação, depois do último prazo, edição não publicada, equipe desclassificada ou desfeita).
- Desafio e categoria seguem presos à formação (409 `formation_closed`): depois dela, o salvar chama só `.../details`.
- `.../details` deixa de responder `formation_closed`: fora do prazo é 409 `project_editing_closed`; equipe desclassificada, 409 `team_disqualified`. Mantenha o texto digitado na tela.
- `accept_declaration` continua exigido enquanto `declaration_accepted_at` for nulo, inclusive nas edições depois da formação.

---

## 23. Histórico de alterações do projeto

- Nova rota `GET /api/projects/{project_id}/revisions` → lista (sem paginação), a mais recente primeiro: `{id, edited_by: {user_id, name}, created_at, changes: [{field, previous, current}]}`; `[]` quando nada mudou.
- `field` é o nome do campo em `Project` (schema `ProjectTextField`): traduza para o rótulo da tela. `previous` e `current` podem ser vazios; é texto puro.
- Leem: integrantes ativos, professores do curso do desafio e admin (403 `project_access_denied` para os demais alunos e professores). Nunca em tela pública.
- O primeiro cadastro e salvar sem mudança não geram registro.

---

## 24. Professor coordenador do curso (cadastro)

- `TeacherAdmin.courses[]` (`TeacherCourseLink`) ganha `is_coordinator` (booleano, obrigatório no schema: atualize tipos e mocks).
- `PATCH /api/admin/teachers/{user_id}`: `courses[].is_coordinator` é opcional; omitido mantém. Um coordenador por curso: marcar `true` tira a marca do anterior sem aviso na resposta (avise na tela antes). `active: false` tira a marca; `active: false` com `is_coordinator: true` é 400 `validation_error` em `details.courses`.
- A marca de um curso não mexe nos outros cursos do professor. Conta desativada guarda a marca, mas não conta como coordenador.

---

## 25. Pedido de liderança decidido pelo coordenador

- `LeadershipRequest` (listas do professor e da equipe, criação e decisão) ganha `can_decide` (booleano) e `coordinator_name` (texto ou nulo), obrigatórios no schema.
- `can_decide` vale para quem consulta e não olha a situação do pedido: mostre os botões só com pedido `PENDING` **e** `can_decide`. Para aluno é sempre `false`.
- Pedido `PENDING` com `can_decide: false` e `coordinator_name`: "Somente <nome>, coordenador do curso, decide este pedido." A lista continua visível a todos os professores do curso.
- `POST /api/leadership-requests/{id}/decide` por quem não é o coordenador: 403 `not_course_coordinator` (a marca pode ter mudado com a tela aberta: recarregue a lista).
- Sem coordenador ativo, qualquer professor do curso decide, como antes. A notificação do pedido novo vai só a quem pode decidir.

---

## 26. Sorteio de avaliadores

**Publicar o front junto ou logo depois da API** e rodar `draw_evaluators` no servidor após o deploy.

Professor:

- `GET /api/teacher/projects` traz só os projetos atribuídos a ele. Antes do sorteio vem vazio: "Seus projetos aparecem aqui depois do sorteio, ao fim da formação das equipes."
- `GET` e `PUT .../stages/{stage_id}/evaluation` de projeto não atribuído: 403 `teacher_not_assigned` ("Este projeto não está atribuído a você."). Pode acontecer com a tela aberta, depois de uma troca: o rascunho não é mais salvo. `teacher_not_in_course` continua valendo.
- Pedido de liderança e consulta de equipe não mudam.

Admin (rotas novas; em edição encerrada a listagem responde 200 normalmente, só leitura, e a troca e o sorteio respondem 409 `edition_closed`: esconda ou desabilite esses botões):

- `GET /api/admin/editions/{edition_id}/evaluator-assignments` (schema `EvaluatorAssignments`): `needed`, `projects` (sem paginação) e `teachers` com `project_count`. `available: false` é conta ou vínculo com o curso inativo; `missing` conta as vagas sem avaliador disponível. `title` pode vir vazio. Só entram projetos de equipe ativa, com desafio, com a formação encerrada ou já com avaliador.
- `POST /api/admin/projects/{project_id}/evaluators/{user_id}/replace` com `{"teacher_id"}`: devolve a linha do projeto (`ProjectEvaluators`). 404 se `user_id` não está atribuído; 400 em `teacher_id` para professor de outro curso, inativo ou já atribuído. Substitutos: `GET /api/admin/teachers?course_id=&active=true`, tirando quem já está no projeto (já vem só quem tem vínculo ativo no curso).
- `POST /api/admin/projects/{project_id}/evaluators/draw`, sem corpo: preenche as vagas, tirando antes os indisponíveis; devolve a linha. Sem professor suficiente é 200 com `missing > 0`. Mostre o botão só com `missing > 0` ou avaliador indisponível. 400 em `project` quando o projeto não pode ser sorteado (recarregue a lista).

---

## 27. Parecer final obrigatório e visível à equipe

- `PUT /api/evaluator/finalists/{project_id}/final-evaluation` com `status: "EVALUATED"` e `comment` vazio, só com espaços ou nulo: 400 `validation_error` em `comment`. O rascunho (`PENDING`) continua salvando sem parecer. Rótulo "Parecer final *" e envio bloqueado vazio.
- Rota nova `GET /api/projects/{project_id}/final-feedback` (lista de `FinalFeedback`, sem paginação): `comment`, `finalized_at` e `reviewer_name`.
- Aluno integrante ativo: lista vazia até a homologação; depois, os pareceres com `reviewer_name` nulo. Admin: sempre, com o nome. Professor, outro aluno e avaliador externo: 403. Não há versão pública.
- Tela de notas: "Parecer final da banca", sem nome, e nada quando a lista vier vazia. Avaliações antigas sem parecer não aparecem.

---

## 28. Desempate ajustável até a homologação

Rotas novas, só do admin: `GET` e `PUT /api/admin/editions/{edition_id}/tiebreak`.

- `GET` (schema `Tiebreak`): `criteria` (todos os critérios, `{id, name, tiebreak_order}`, os que desempatam primeiro) e `history` (mais recente primeiro: `changed_by {user_id, name}`, `created_at`, `previous` e `current` como listas `{id, name}`).
- `PUT` com `{"criterion_ids": [...]}` na ordem desejada; `[]` limpa. Resposta (`TiebreakResult`) é o mesmo corpo mais `ranking_recalculated`. Com `true`: "Ranking recalculado. Revise os finalistas." (o pódio, se já calculado, também é refeito).
- 409 `results_already_approved` (tela em leitura) e `edition_closed`; 400 em `criterion_ids` para id repetido ou de outra edição.
- Vale com avaliações existentes, sem as travas de `PATCH /api/admin/criteria/{id}`. Lembrar na tela: "O regulamento (Art. 24) define o Critério 1 e depois o Critério 4."

---

## 29. Canvas com seis blocos

**API e front precisam subir juntos:** a API recusa o formato de nove blocos em envio novo (400 `validation_error` em `items`). Substitui o formato do canvas descrito antes neste arquivo.

```json
{
  "field_id": 31,
  "content": {
    "value_propositions": "Reduzir o desperdício de água",
    "target_audience": "Gestores de condomínios e escolas",
    "channels_relationships": "Aplicativo, site e suporte por chat",
    "key_activities_resources": "Desenvolver e testar o sensor; servidor",
    "key_partnerships": "Laboratório do campus",
    "costs_sustainability": "Hardware e hospedagem, pagos por assinatura"
  }
}
```

- Contrato: `CanvasContent` (6 blocos, envio e leitura) e `LegacyCanvasContent` (9 blocos, só leitura). O `content` da leitura é `oneOf` dos dois e do `SwotContent`: escolha o formato pelas chaves.
- Entregas antigas continuam válidas, legíveis e avaliáveis. Reenvio de entrega antiga começa em branco.

---

## 30. Notificações para todos os perfis

Sem rota nova: `GET /api/notifications` e `POST /api/notifications/{id}/read` já servem a todos os perfis; o sino pode aparecer para aluno, professor, avaliador externo e admin. Só no sistema (sem e-mail).

Novos avisos e o `link` de cada um (o front deve mapear para uma rota que o perfil abre; link desconhecido não vira link):

| Aviso | Para | `type` | `link` |
|---|---|---|---|
| Etapa aberta; Faltam 3 dias / Último dia para a entrega | equipe | `DELIVERABLE` | `/equipes/{team_id}` (etapa aberta), `/projects/{id}/deliverables` (prazos) |
| Reenvio autorizado | equipe | `DELIVERABLE` | `/projects/{id}/deliverables` |
| Prazo prorrogado | equipe | `DELIVERABLE` | `/equipes/{team_id}` |
| Parecer final disponível | equipe finalista | `EVALUATION` | `/projects/{id}/scores` |
| Projeto atribuído a você; Entrega pronta para avaliar; Faltam 3 dias para o fim da avaliação | professor | `EVALUATION` | `/teacher/projects` |
| Pedido de liderança aguardando você (novo coordenador) | professor | `TEAM` | `/equipes/{team_id}` |
| Convite para a etapa final; Formulário final publicado | avaliador externo | `EVALUATION` | `/evaluator/finalists` |
| Novo chamado de suporte | admin | `SYSTEM` | `/support/tickets/{id}` |
| Avaliações atrasadas; Projeto sem avaliador; Curso sem professores suficientes; Curso sem coordenador | admin | `SYSTEM` | `/admin/editions/{id}/evaluator-assignments` ou `/admin/editions/{id}` |

Os lembretes por data dependem do comando `send_reminders` agendado no servidor (decisão do dono). Não há aviso ao avaliador externo por prazo: o formulário final não tem prazo.

---

## 31. Meu perfil (apresentação do aluno)

- Rota nova, só aluno: `GET` e `PATCH /api/me/profile`. `MyProfile`: `name`, `email`, `registration_number`, `course {id, name}`, `term` e `about` (texto de até 500 caracteres; vazio é `""`).
- `PATCH` aceita só `{"about": "..."}`. O texto é aparado; só espaços ou quebras de linha viram `""`. Mais de 500 caracteres, valor que não é texto ou outro campo: 400 `validation_error`. Professor e admin: 403.
- Tela "Meu perfil" (`/academico/perfil`), editável a qualquer momento; nome, e-mail, matrícula, curso e período só leitura. Campo vazio não aparece nas telas que mostram o `about`.
- O `about` nunca vem em rota pública, em `TeamListing` nem na busca de alunos para convidar. As respostas de equipe e de pedidos que o trazem vêm no item 32.

---

## 32. Cursos que a equipe procura

- `Team` e `TeamListing` ganham `wanted_courses` (lista de `{id, name}`, por nome, obrigatória no schema; vazia quando a equipe não escolheu).
- `PATCH /api/teams/{team_id}` aceita `wanted_course_ids` (opcional) além de `name`, que continua obrigatório. Omitido mantém os cursos; `[]` limpa; id repetido conta uma vez; id inexistente, lista com mais de 50 itens ou valor que não é lista de inteiros: 400 em `wanted_course_ids` (`maxItems: 50` no contrato). Só a liderança, com a formação aberta (403 `not_team_leader`, 409 `formation_closed`), como no nome.
- Só informativo: não bloqueia pedido de outro curso e não se desmarca quando alguém entra. Curso excluído sai da lista.
- Tela: seleção de cursos no diálogo "Editar equipe" (já marcados os atuais, enviando sempre `wanted_course_ids` junto do nome para não apagar nem esquecer). Na busca, "Cursos na equipe" (o campo `courses`, no lugar do rótulo "Liderança") e "Procurando" (`wanted_courses`, oculto se vazio).

---

## 33. Resumo do projeto e apresentação nos pedidos

- `TeamListing.project` (`TeamProjectSummary`): `title`, `summary`, `objective`, `challenge` (`ChallengeSummary`, com curso e ODS) e `category` (ou `null`). É `null` enquanto a equipe não tem projeto ou desafio. Fora do desafio escolhido, `title` e `summary` podem vir `""`: mostre só os campos preenchidos. Sem e-mails, entregas, notas nem integrantes.
- `JoinRequest.team` é agora `JoinRequestTeam`: `id`, `name`, `code` e `project` (mesmo resumo ou `null`). Vale para os pedidos recebidos pela liderança (`GET /api/teams/{id}/join-requests`), para `GET /api/me/join-requests` e para as respostas de criar e responder o pedido.
- `about` (apresentação do aluno, `""` quando vazia) em `JoinRequest.student` e em `Team.members[].student`: liderança, colegas, professor do curso do desafio e admin. Não mostre nada quando vazio. **Nunca vem** em `TeamListing`, nas buscas de alunos para convidar nem em rota pública.
- `TeamProjectSummary` ganhou `problem`, `methodology`, `target_audience`, `location`, `advisor_name` e `reference_url` (strings; não preenchido vem `""`, então mostre só os preenchidos). Valem para a busca e para os pedidos, com a mesma visibilidade. O e-mail da orientação (`advisor_email`) **nunca** vem aqui. `reference_url` é texto livre: valide antes de virar link.
- Tela: "Ver projeto" no cartão da equipe e no pedido enviado (sem projeto: "A equipe ainda não escolheu um desafio"); `about` no pedido recebido e no cartão de integrantes. Textos longos e com várias linhas: `white-space: pre-line` e quebra de palavra.

## 34. Decidir pedido de liderança: códigos de conflito (#465, #466)

`POST /api/leadership-requests/{leadership_request_id}/decide` passa a devolver só códigos do contrato no 409 (antes alguns casos vinham como `leadership_request_review_rejected`, fora do contrato):

| Caso | Código |
|---|---|
| Pedido já decidido (#409) | `leadership_request_not_pending` |
| Equipe já tem líder ativo (#409) | `team_has_leader` |
| Equipe desclassificada ou desfeita | `team_disqualified` |
| Solicitante deixou a equipe | `requester_not_member` (novo) |
| Edição encerrada | `edition_closed` (antes a decisão passava) |

Mostre a `message` da resposta. Nos três últimos casos o pedido continua `PENDING`, mas não pode ser decidido enquanto a situação não mudar.

---

## Checklist rápido

- [ ] Remover `PUT .../project`; criar os 3 passos (desafio, dados, categoria)
- [ ] Tratar `project.challenge = null`, `title = ""`, `summary = ""`, `objective` sempre string
- [ ] Trocar `challenge.title` por `challenge.description` (aluno, professor e vitrine pública)
- [ ] Remover `course.slug` dos objetos aninhados
- [ ] Login Microsoft: cookie + `credentials: 'include'` + `X-CSRFToken`; sem token; 401 → login; erros novos
- [ ] Envio de entrega: `items` array em JSON; multipart com `items` string + `files[]`; erros novos e 503
- [ ] Download de arquivo pelo caminho autenticado de `file_url`
- [ ] Avaliação: sair dos códigos 409 antigos, ler `validation_error`, bloquear "Finalizar" antes do prazo da equipe
- [ ] Painel do professor: 3 valores de `deliverable_status` e `pending_only`
- [ ] Convites: `student` nunca null, só `user_id` e `name`
- [ ] Professor primeiro acesso: tela de confirmação e 409 `teacher_profile_exists`
- [ ] Tela de admin de domínios de e-mail
- [ ] `institution` com máximo de 150 caracteres
- [ ] Entrega: tipos `CANVAS` e `SWOT`, item com `content`, limites de 5000 caracteres e 20 itens, texto puro
- [ ] Trocar os nomes de campo das entregas e do comprovante (item 11)
- [ ] Usar `leader`, `expires_at`, `min_members` e `max_members` e tirar das telas o que não entra (item 14)
- [ ] Enviar, recarregar e mostrar os campos descritivos do projeto (item 16)
- [ ] Enviar `accepted_terms_version` no cadastro e criar a tela de aceite para `terms_pending` (item 17)
- [ ] Enviar `accept_declaration` enquanto `declaration_accepted_at` for nulo (item 18)
- [ ] Mostrar os vídeos da etapa e criar o bloco de cadastro no admin (item 20)
- [ ] Níveis e faixas do Quadro 1 na tela de rubricas; edição nova já vem preenchida (item 21)
- [ ] Liberar os textos do projeto por `details_editable_until` e tratar `project_editing_closed` (item 22)
- [ ] "Histórico de alterações" no projeto da equipe, na avaliação do professor e no detalhe da equipe no admin (item 23)
- [ ] Opção "Coordenador" por curso no cadastro do professor (item 24)
- [ ] Botões de decidir só com `can_decide`, aviso do coordenador e `not_course_coordinator` (item 25)
- [ ] Lista do professor só com os atribuídos, tratar `teacher_not_assigned` e criar a tela "Avaliadores dos projetos" no admin (item 26)
- [ ] Parecer final obrigatório ao finalizar e visível nas notas da equipe e no admin (item 27)
- [ ] Tela de desempate no admin com histórico e aviso de ranking recalculado (item 28)
- [ ] Canvas de seis blocos com dicas, exibindo também o formato antigo; publicar junto com a API (item 29)
- [ ] Sino de notificações para todos os perfis, com os links do item 30
- [ ] Tela "Meu perfil" com o texto "Sobre mim" (item 31)
- [ ] Cursos procurados no diálogo "Editar equipe" e na busca de equipes (item 32)
- [ ] "Ver projeto" nos cartões e pedidos e `about` no pedido recebido e nos integrantes (item 33)
- [ ] Decisão de liderança: tratar `team_disqualified`, `requester_not_member` e `edition_closed` (item 34)

## Pontos em aberto (confirmar com o backend)

- Nenhuma operação está marcada como `x-status: proposed`.
