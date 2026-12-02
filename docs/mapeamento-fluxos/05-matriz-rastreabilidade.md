# 05. Matriz de rastreabilidade

Requisito (revisão 09) → endpoints → tela → fluxo → situação. Legenda em [README](README.md#como-ler-cada-afirmação).

## Resumo

| Situação | Qtd. | Requisitos |
|---|---|---|
| ✅ Implementado | 46 | demais |
| 🟡 Parcial | 8 | RF06, RF19, RF28, RF31, RF40, RF49, RF51, RF57 (ver notas) |
| ⚠️ Divergente | 1 | RF45 |
| ❌ Não implementado | 0 | — |
| ➖ Fora do escopo / adiado | 3 | RF10, RF16, RF17 |

> Contagem sobre 58 itens (RF01–RF57 + RF36.1). RF06 e RF49 estão parciais pela mesma causa (pré-carga); RF28 e RF40 pela mesma causa (equipe sem líder inalcançável).

## Administrador

| RF | Nome | Endpoints | Tela | Fluxo | Situação |
|---|---|---|---|---|---|
| RF01 | Autenticar como Administrador | `POST /api/auth/sessions/password` | `/admin/login` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF02 | Domínios institucionais | `GET/POST /api/admin/email-domains`, `PATCH .../{id}` | `/admin/cursos-professores` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF03 | Cursos | `/api/admin/courses` (CRUD), `GET /api/courses` | `/admin/cursos-professores` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF04 | ODS | `/api/admin/sdgs` (CRUD), `GET/PUT /api/admin/editions/{id}/sdgs` | `/admin/ods-desafios` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF05 | Desafios | `GET/POST .../editions/{id}/challenges`, `PATCH /api/admin/challenges/{id}` | `/admin/ods-desafios` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF06 | Critérios e rubricas | `GET/POST .../editions/{id}/criteria`, `PATCH/DELETE /api/admin/criteria/{id}` | `/admin/criterios-rubricas`, `.../rubricas` | [01](fluxos/01-preparacao-da-edicao.md) | 🟡 sem pré-carga ([INC-05](06-inconsistencias.md#inc-05)) |
| RF07 | Etapas | `GET/POST .../editions/{id}/stages`, `GET/PATCH /api/admin/stages/{id}` | `/admin/etapas`, `/admin/etapas/nova`, `/admin/etapas/:stageId` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF08 | Critérios por etapa | `GET/PUT /api/admin/stages/{id}/criteria` | `/admin/criterios-rubricas/pontuacoes` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ (D-02) |
| RF09 | Publicar edital | `GET .../publication-readiness`, `POST .../publish` | `/admin/preparar-edicao` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ (ver [INC-13](06-inconsistencias.md#inc-13)) |
| RF10 | Cadastrar professores | — (só `PATCH /api/admin/teachers/{id}`, ver RF54) | — | — | ➖ "não vai existir" |
| RF11 | Avaliadores externos | `POST /api/auth/external-evaluators`, `GET/POST .../editions/{id}/evaluators`, `PATCH .../evaluators/{eid}` | `/admin/avaliadores`, `/novo`, `/:linkId` | [09](fluxos/09-avaliacao-externa.md) | ✅ |
| RF12 | Formulário final | `GET/PUT .../final-form`, `POST .../final-form/publish` | `/admin/avaliacao-final` | [09](fluxos/09-avaliacao-externa.md) | ✅ |
| RF13 | Desclassificar | `GET /api/admin/teams`, `POST .../teams/{id}/disqualify` | `/admin/equipes`, `/admin/equipes/:teamId` | [08](fluxos/08-resultado-finalistas-podio.md) | ✅ (ver [INC-24](06-inconsistencias.md#inc-24)) |
| RF14 | Ajustes pontuais | `.../teams/{id}/deadline-extensions`, `.../stages/{id}/deadline-extensions`, `.../projects/{id}/evaluations`, `.../evaluations/{id}/rectifications` | `/admin/equipes/:teamId`, `/admin/etapas/:stageId` | [05](fluxos/05-entregas.md), [06](fluxos/06-avaliacao-academica.md) | ✅ |
| RF15 | Finalistas e homologação | `GET .../results`, `POST .../results/calculate`, `.../finalists`, `.../awards/calculate`, `.../results/homologate` | `/admin/resultado` | [08](fluxos/08-resultado-finalistas-podio.md) | ✅ |
| RF16 | Auditoria | — (históricos próprios em RF13/RF14/RF40) | — | — | ➖ "não vai existir" |
| RF17 | Certificados | — (models sem rota) | — | [11](fluxos/11-encerramento.md) | ➖ adiado (D-07) |
| RF47 | Cadastrar e encerrar edição | `GET/POST /api/admin/editions`, `GET/PATCH/DELETE .../{id}`, `POST .../close` | `/admin/edicoes`, `/admin/edicoes/:editionId` | [01](fluxos/01-preparacao-da-edicao.md), [11](fluxos/11-encerramento.md) | ✅ (ver [INC-26](06-inconsistencias.md#inc-26)) |
| RF48 | Limites da equipe | `PATCH /api/admin/editions/{id}` | `/admin/edicoes/:editionId` | [01](fluxos/01-preparacao-da-edicao.md) | ✅ |
| RF49 | Categorias | `GET/POST .../categories`, `PATCH/DELETE /api/admin/categories/{id}` | `/admin/edicoes/:editionId` | [01](fluxos/01-preparacao-da-edicao.md) | 🟡 sem pré-carga ([INC-05](06-inconsistencias.md#inc-05)) |
| RF52 | Chamados (atender) | `GET /api/admin/support/tickets`, `GET/PATCH .../{id}` | `/admin/chamados` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF53 | Atualizar aluno | `GET /api/admin/students`, `GET/PATCH .../{id}` | `/admin/usuarios` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF54 | Atualizar professor | `GET /api/admin/teachers`, `GET/PATCH .../{id}` | `/admin/professores`, `/admin/usuarios` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF55 | Atualizar avaliador | `GET /api/admin/external-evaluators`, `GET/PATCH .../{id}` | `/admin/usuarios` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF56 | Desativar usuário | `PATCH /api/admin/{students,teachers,external-evaluators}/{id}/status` | `/admin/usuarios`, `/admin/professores` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ (ver [INC-04](06-inconsistencias.md#inc-04)) |

## Acadêmico

| RF | Nome | Endpoints | Tela | Fluxo | Situação |
|---|---|---|---|---|---|
| RF18 | Autenticar | `POST /api/auth/sessions/microsoft` | `/login`, `/auth/microsoft/callback` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF19 | Autocadastro | `GET /api/courses`, `POST /api/auth/students` | `/cadastro` | [02](fluxos/02-entrada-na-plataforma.md) | 🟡 ([INC-01](06-inconsistencias.md#inc-01), [INC-14](06-inconsistencias.md#inc-14)) |
| RF20 | Painel | `GET /api/me/dashboard` | `/academico` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF21 | Criar equipe | `POST /api/teams`, `PATCH /api/teams/{id}` | `/academico/equipe` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF22 | Convidar | `GET .../invitable-students`, `GET/POST .../invitations` | `/academico/equipe` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF23 | Responder convite | `GET /api/me/invitations`, `POST /api/invitations/{id}/respond` | `/academico` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF24 | Pedir entrada | `GET /api/teams`, `POST .../join-requests`, `GET /api/me/join-requests` | `/academico/equipe/buscar` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF25 | Responder pedido | `GET .../join-requests`, `POST /api/join-requests/{id}/respond` | `/academico/equipe` | [03](fluxos/03-formacao-de-equipes.md) | ✅ |
| RF26 | Sair | `POST /api/teams/{id}/leave` | `/academico/equipe` | [07](fluxos/07-integrantes-e-lideranca.md) | ✅ |
| RF27 | Transferir liderança | `POST .../leadership-transfer` | `/academico/equipe` | [07](fluxos/07-integrantes-e-lideranca.md) | ✅ |
| RF28 | Pedir liderança | `GET/POST .../leadership-requests` | `/academico/equipe` | [07](fluxos/07-integrantes-e-lideranca.md) | 🟡 ([INC-04](06-inconsistencias.md#inc-04)) |
| RF29 | Desafio e ODS | `GET .../project/options`, `PUT .../project/challenge` | `/academico/projeto/novo` | [04](fluxos/04-cadastro-do-projeto.md) | ✅ |
| RF30 | Dados do projeto | `GET /api/teams/{id}/project`, `PUT .../project/details` | `/academico/projeto/novo`, `/academico/projeto` | [04](fluxos/04-cadastro-do-projeto.md) | ✅ |
| RF31 | Entregas | `GET .../deliverables`, `POST .../versions`, `GET .../receipt`, `GET .../file` | `/academico/projeto/entrega`, `.../confirmacao` | [05](fluxos/05-entregas.md) | 🟡 ([INC-03](06-inconsistencias.md#inc-03)) |
| RF32 | Notas e feedback | `GET /api/projects/{id}/scores` | `/academico/notas` | [06](fluxos/06-avaliacao-academica.md) | ✅ |
| RF33 | Observação sobre integrante | `POST .../member-notes` | `/academico/avaliacao-membro` | [07](fluxos/07-integrantes-e-lideranca.md) | ✅ |
| RF34 | Projetos da edição atual | `GET /api/public/projects` | `/projetos` | [10](fluxos/10-divulgacao-publica.md) | ✅ (vitrine pública) |
| RF35 | Edições anteriores | `GET /api/public/editions`, `.../winners` | `/acervo` | [10](fluxos/10-divulgacao-publica.md) | ✅ (acervo público) |
| RF50 | Categoria do projeto | `PUT .../project/category` | `/academico/projeto/novo` | [04](fluxos/04-cadastro-do-projeto.md) | ✅ |
| RF51 | Situação da equipe | comando `classify_team_status`; `GET /api/me/dashboard` | `/academico` | [03](fluxos/03-formacao-de-equipes.md) | 🟡 ([INC-02](06-inconsistencias.md#inc-02)) |
| RF57 | Chamado cadastral | `GET/POST /api/support/tickets`, `GET .../{id}` | `/academico/duvidas` | [02](fluxos/02-entrada-na-plataforma.md) | 🟡 professor sem tela ([INC-10](06-inconsistencias.md#inc-10)) |

## Professor

| RF | Nome | Endpoints | Tela | Fluxo | Situação |
|---|---|---|---|---|---|
| RF36 | Autenticar | `POST /api/auth/sessions/microsoft` | `/login` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ |
| RF36.1 | Configurar perfil | `POST /api/auth/teachers` | `/cadastro` | [02](fluxos/02-entrada-na-plataforma.md) | ✅ (P-04) |
| RF37 | Painel do curso | `GET /api/teacher/projects` | `/professor` | [06](fluxos/06-avaliacao-academica.md) | ✅ |
| RF38 | Avaliar entrega | `GET/PUT .../stages/{sid}/evaluation` | `/professor/projetos/:projectId/etapas/:stageId` | [06](fluxos/06-avaliacao-academica.md) | ✅ |
| RF39 | Observações | `GET .../member-notes` | `/professor/integrantes` | [07](fluxos/07-integrantes-e-lideranca.md) | ✅ |
| RF40 | Aprovar liderança | `GET /api/teacher/leadership-requests`, `POST /api/leadership-requests/{id}/decide` | `/professor/lideranca` | [07](fluxos/07-integrantes-e-lideranca.md) | 🟡 ([INC-04](06-inconsistencias.md#inc-04)) |

## Avaliador Externo

| RF | Nome | Endpoints | Tela | Fluxo | Situação |
|---|---|---|---|---|---|
| RF41 | Autenticar | `POST /api/auth/sessions/password` | `/login` | [09](fluxos/09-avaliacao-externa.md) | ✅ |
| RF42 | Painel de finalistas | `GET /api/evaluator/finalists` | `/avaliador`, `/avaliador/avaliacoes` | [09](fluxos/09-avaliacao-externa.md) | ✅ |
| RF43 | Avaliar finalista | `GET/PUT .../final-evaluation` | `/avaliador/projetos/:projectId/avaliar` | [09](fluxos/09-avaliacao-externa.md) | ✅ (ver [INC-09](06-inconsistencias.md#inc-09)) |

## Público

| RF | Nome | Endpoints | Tela | Fluxo | Situação |
|---|---|---|---|---|---|
| RF44 | Informações e edital | `GET /api/public/editions/current`, `GET .../regulation/{token}` | `/` | [10](fluxos/10-divulgacao-publica.md) | ✅ |
| RF45 | Vitrine | `GET /api/public/projects`, `GET .../{id}` | `/projetos`, `/projetos/:projectId` | [10](fluxos/10-divulgacao-publica.md) | ⚠️ ([INC-07](06-inconsistencias.md#inc-07)) |
| RF46 | Acervo e galeria | `GET /api/public/editions`, `GET .../{id}/winners` | `/acervo` | [10](fluxos/10-divulgacao-publica.md) | ✅ |

## Regras de negócio com divergência ou dependência

| RN | Situação | Motivo |
|---|---|---|
| RN-ADM-14 (formação obrigatória) | ⚠️ | Publicação não confere a etapa de formação ([INC-13](06-inconsistencias.md#inc-13)) |
| RN-ADM-22 (rubrica padrão) | ❌ | Sem pré-carga ([INC-05](06-inconsistencias.md#inc-05)) |
| RN-ADM-24 / RN-ACA-42 (zero automático) | 🟡 | Depende de `apply_zero_scores` ([INC-02](06-inconsistencias.md#inc-02)) |
| RN-ADM-29 (desclassificação "no início") | 🟡 | Código permite a qualquer momento da edição publicada; não notifica ([INC-24](06-inconsistencias.md#inc-24)) |
| RN-ACA-12 / RN-ACA-37 (encerramento automático e cancelamento) | 🟡 | Depende de `classify_team_status` ([INC-02](06-inconsistencias.md#inc-02)) |
| RN-ACA-40 / RN-PRO-08 (liderança por abandono) | 🟡 | Abandono não é alcançável pela aplicação ([INC-04](06-inconsistencias.md#inc-04)) |
| RN-PUB-07 (vitrine) | ⚠️ | [INC-07](06-inconsistencias.md#inc-07) |
| RN-AVA-11 (bloqueio após encerramento) | 🟡 | [INC-09](06-inconsistencias.md#inc-09) |
| RN-ACA-29 (registro das alterações) | ➖ | Não implementado no MVP (RF16) |
| RN-ADM-30 (certificados) | ➖ | D-07 |
| RN-ACA-49 (período como base de pontuação) | ➖ | D-04 |
