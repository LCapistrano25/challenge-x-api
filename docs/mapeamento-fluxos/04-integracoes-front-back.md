# 04. Integrações front-end ↔ back-end

Todas as 132 operações do contrato (`docs/api/openapi.yaml`, commit `d48605b`), com o arquivo do front que as consome (`src/features/...`, commit `c00364d`) e a tela onde aparecem. **[IMP]**

- Prefixo dos arquivos do front: `src/features/`, exceto `shared/lib/...`.
- "URL recebida na resposta": o front não monta o caminho; usa o link que a API devolve.
- Única chamada do front sem rota real: `POST /auth/microsoft/mock` (só existe com MSW).
- Não há operação no contrato sem consumidor no front.

## Padrão de integração

```mermaid
sequenceDiagram
    autonumber
    participant P as Página (pages/*)
    participant H as Hook (hooks/use*.ts)
    participant A as API client (api/*.api.ts)
    participant X as http.ts (axios)
    participant S as API Django
    P->>H: useQuery / useMutation
    H->>A: função tipada
    A->>X: http.get/post/put/patch/delete
    X->>X: withCredentials + X-CSRFToken
    X->>S: /api/...
    alt 401
        S-->>X: sessão expirada
        X-->>P: interceptador → /login
    else erro de regra
        S-->>X: {error:{code,message,details}}
        X-->>P: toast (sonner) com a mensagem
    else ok
        S-->>X: JSON
        X-->>H: dados → cache do TanStack Query
    end
```

## Resumo por domínio

| Domínio | Operações |
|---|---|
| Autenticação | 7 |
| Catálogos | 13 |
| Edição | 28 |
| Avaliadores | 4 |
| Prazos | 4 |
| Equipes | 22 |
| Equipes (admin) | 2 |
| Projeto | 5 |
| Entregas | 4 |
| Avaliação | 7 |
| Avaliação externa | 3 |
| Resultado | 7 |
| Cadastros | 12 |
| Chamados | 6 |
| Público | 6 |
| Notificações | 2 |
| **Total** | **132** |

## Autenticação

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/auth/csrf` | Obter o token CSRF | `shared/lib/http.ts` | `todas (antes de escrita)` | — |
| POST | `/api/auth/logout` | Encerrar a sessão | `auth/api/auth.api.ts` | `menu do usuário` | — |
| GET | `/api/auth/me` | Consultar o usuário autenticado | `auth/api/auth.api.ts` | `guards (RequireRole)` | — |
| POST | `/api/auth/sessions/microsoft` | Autenticar aluno ou professor com a Microsoft | `auth/api/auth.api.ts` | `/auth/microsoft/callback` | RF18, RF36 |
| POST | `/api/auth/sessions/password` | Autenticar administrador ou avaliador externo com e-mail e senha | `auth/api/auth.api.ts` | `/login, /admin/login` | RF01, RF41 |
| POST | `/api/auth/students` | Concluir autocadastro do aluno | `auth/api/profile.api.ts` | `/cadastro` | RF19 |
| POST | `/api/auth/teachers` | Configurar perfil do professor | `auth/api/profile.api.ts` | `/cadastro` | RF36.1 |

## Catálogos

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/courses` | Listar cursos (administração) | `admin/api/catalog.api.ts` | `/admin/cursos-professores` | RF03 |
| POST | `/api/admin/courses` | Cadastrar curso | `admin/api/catalog.api.ts` | `/admin/cursos-professores` | RF03 |
| PATCH | `/api/admin/courses/{course_id}` | Atualizar curso | `admin/api/catalog.api.ts` | `/admin/cursos-professores` | RF03 |
| DELETE | `/api/admin/courses/{course_id}` | Excluir curso sem vínculos | `admin/api/catalog.api.ts` | `/admin/cursos-professores` | RF03 |
| GET | `/api/admin/email-domains` | Listar domínios institucionais | `admin/api/email-domains.api.ts` | `/admin/cursos-professores` | RF02 |
| POST | `/api/admin/email-domains` | Cadastrar domínio institucional | `admin/api/email-domains.api.ts` | `/admin/cursos-professores` | RF02 |
| PATCH | `/api/admin/email-domains/{domain_id}` | Atualizar domínio institucional | `admin/api/email-domains.api.ts` | `/admin/cursos-professores` | RF02 |
| GET | `/api/admin/sdgs` | Listar ODS (administração) | `admin/api/catalog.api.ts` | `/admin/ods-desafios` | RF04 |
| POST | `/api/admin/sdgs` | Cadastrar ODS | `admin/api/catalog.api.ts` | `/admin/ods-desafios` | RF04 |
| PATCH | `/api/admin/sdgs/{sdg_id}` | Atualizar ODS | `admin/api/catalog.api.ts` | `/admin/ods-desafios` | RF04 |
| DELETE | `/api/admin/sdgs/{sdg_id}` | Excluir ODS sem uso | `admin/api/catalog.api.ts` | `/admin/ods-desafios` | RF04 |
| GET | `/api/courses` | Listar cursos ativos | `auth/api/profile.api.ts · public.api.ts · editions.api.ts · users.api.ts` | `/cadastro, /projetos, admin` | RF03 |
| GET | `/api/sdgs` | Listar ODS ativas | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF04 |

## Edição

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| PATCH | `/api/admin/categories/{category_id}` | Atualizar categoria | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF49 |
| DELETE | `/api/admin/categories/{category_id}` | Excluir categoria sem uso | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF49 |
| PATCH | `/api/admin/challenges/{challenge_id}` | Atualizar desafio | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF05 |
| PATCH | `/api/admin/criteria/{criterion_id}` | Atualizar critério | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas` | RF06 |
| DELETE | `/api/admin/criteria/{criterion_id}` | Excluir critério sem vínculo com etapa | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas` | RF06 |
| GET | `/api/admin/editions` | Listar edições | `admin/api/editions.api.ts · evaluation-setup.api.ts` | `/admin/edicoes` | RF47 |
| POST | `/api/admin/editions` | Cadastrar edição | `admin/api/editions.api.ts · evaluation-setup.api.ts` | `/admin/edicoes` | RF47 |
| GET | `/api/admin/editions/{edition_id}` | Consultar edição | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF47, RF48 |
| PATCH | `/api/admin/editions/{edition_id}` | Atualizar edição e limites de equipe | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF47, RF48 |
| DELETE | `/api/admin/editions/{edition_id}` | Excluir edição em configuração | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF47, RF48 |
| GET | `/api/admin/editions/{edition_id}/categories` | Listar categorias da edição | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF49 |
| POST | `/api/admin/editions/{edition_id}/categories` | Cadastrar categoria | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF49 |
| GET | `/api/admin/editions/{edition_id}/challenges` | Listar desafios da edição | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF05 |
| POST | `/api/admin/editions/{edition_id}/challenges` | Cadastrar desafio | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF05 |
| POST | `/api/admin/editions/{edition_id}/close` | Encerrar edição | `admin/api/editions.api.ts` | `/admin/edicoes/:editionId` | RF47 |
| GET | `/api/admin/editions/{edition_id}/criteria` | Listar critérios de avaliação | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas` | RF06 |
| POST | `/api/admin/editions/{edition_id}/criteria` | Cadastrar critério | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas` | RF06 |
| POST | `/api/admin/editions/{edition_id}/final-form/publish` | Publicar formulário da etapa final | `admin/api/editions.api.ts (edição) · final-phase.api.ts (formulário)` | `/admin/preparar-edicao · /admin/avaliacao-final` | RF09 · RF12 |
| GET | `/api/admin/editions/{edition_id}/publication-readiness` | Consultar prontidão para publicar | `admin/api/editions.api.ts` | `/admin/preparar-edicao` | RF09 |
| POST | `/api/admin/editions/{edition_id}/publish` | Publicar edital da edição | `admin/api/editions.api.ts (edição) · final-phase.api.ts (formulário)` | `/admin/preparar-edicao · /admin/avaliacao-final` | RF09 · RF12 |
| GET | `/api/admin/editions/{edition_id}/sdgs` | Listar ODS habilitadas na edição | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF04 |
| PUT | `/api/admin/editions/{edition_id}/sdgs` | Definir ODS habilitadas na edição | `admin/api/editions.api.ts` | `/admin/ods-desafios` | RF04 |
| GET | `/api/admin/editions/{edition_id}/stages` | Listar etapas da edição | `admin/api/evaluation-setup.api.ts` | `/admin/etapas, /admin/etapas/:stageId` | RF07 |
| POST | `/api/admin/editions/{edition_id}/stages` | Cadastrar etapa | `admin/api/evaluation-setup.api.ts` | `/admin/etapas, /admin/etapas/:stageId` | RF07 |
| GET | `/api/admin/stages/{stage_id}` | Consultar etapa | `admin/api/evaluation-setup.api.ts` | `/admin/etapas, /admin/etapas/:stageId` | RF07 |
| PATCH | `/api/admin/stages/{stage_id}` | Atualizar etapa | `admin/api/evaluation-setup.api.ts` | `/admin/etapas, /admin/etapas/:stageId` | RF07 |
| GET | `/api/admin/stages/{stage_id}/criteria` | Listar critérios da etapa | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas/pontuacoes` | RF08 |
| PUT | `/api/admin/stages/{stage_id}/criteria` | Definir critérios e pontuações da etapa | `admin/api/evaluation-setup.api.ts` | `/admin/criterios-rubricas/pontuacoes` | RF08 |

## Avaliadores

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/editions/{edition_id}/evaluators` | Listar avaliadores externos da edição | `admin/api/evaluators.api.ts` | `/admin/avaliadores` | RF11 |
| POST | `/api/admin/editions/{edition_id}/evaluators` | Vincular avaliador externo à edição | `admin/api/evaluators.api.ts` | `/admin/avaliadores` | RF11 |
| PATCH | `/api/admin/editions/{edition_id}/evaluators/{evaluator_id}` | Alterar abrangência do avaliador na edição | `admin/api/evaluators.api.ts` | `/admin/avaliadores` | RF11 |
| POST | `/api/auth/external-evaluators` | Cadastrar avaliador externo | `admin/api/evaluators.api.ts` | `/admin/avaliadores/novo` | RF11 |

## Prazos

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/stages/{stage_id}/deadline-extensions` | Histórico de adiamentos da etapa | `admin/api/deadlines.api.ts` | `/admin/etapas/:stageId` | RF14 |
| POST | `/api/admin/stages/{stage_id}/deadline-extensions` | Adiar o prazo de uma etapa publicada | `admin/api/deadlines.api.ts` | `/admin/etapas/:stageId` | RF14 |
| GET | `/api/admin/teams/{team_id}/deadline-extensions` | Histórico de prorrogações da equipe | `admin/api/deadlines.api.ts` | `/admin/equipes/:teamId` | RF14 |
| POST | `/api/admin/teams/{team_id}/deadline-extensions` | Prorrogar o prazo de uma equipe | `admin/api/deadlines.api.ts` | `/admin/equipes/:teamId` | RF14 |

## Equipes

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| POST | `/api/invitations/{invitation_id}/respond` | Aceitar ou recusar convite | `teams/api/teams.api.ts` | `/academico` | RF23 |
| POST | `/api/join-requests/{join_request_id}/respond` | Aprovar ou recusar solicitação de entrada | `teams/api/my-team.api.ts` | `/academico/equipe` | RF25 |
| POST | `/api/leadership-requests/{leadership_request_id}/decide` | Aprovar ou recusar solicitação de liderança | `teams/api/teacher.api.ts` | `/professor/lideranca` | RF40 |
| GET | `/api/me/dashboard` | Painel do acadêmico | `teams/api/dashboard.api.ts` | `/academico` | RF20 |
| GET | `/api/me/invitations` | Listar convites recebidos | `teams/api/teams.api.ts` | `/academico` | RF23 |
| GET | `/api/me/join-requests` | Listar minhas solicitações de entrada | `teams/api/teams.api.ts` | `/academico/equipe/buscar` | RF24 |
| GET | `/api/teacher/leadership-requests` | Listar solicitações de liderança dos meus cursos | `teams/api/teacher.api.ts` | `/professor/lideranca` | RF40 |
| POST | `/api/teams` | Criar equipe | `teams/api/teams.api.ts` | `/academico/equipe` | RF21 |
| GET | `/api/teams` | Consultar equipes com vagas | `teams/api/teams.api.ts` | `/academico/equipe/buscar` | RF24 |
| GET | `/api/teams/{team_id}` | Consultar equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF20, RF21 |
| PATCH | `/api/teams/{team_id}` | Editar o nome da equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF20, RF21 |
| GET | `/api/teams/{team_id}/invitable-students` | Buscar alunos para convidar | `teams/api/my-team.api.ts` | `/academico/equipe` | RF22 |
| POST | `/api/teams/{team_id}/invitations` | Enviar convite | `teams/api/my-team.api.ts` | `/academico/equipe` | RF22 |
| GET | `/api/teams/{team_id}/invitations` | Listar convites enviados pela equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF22 |
| POST | `/api/teams/{team_id}/join-requests` | Solicitar entrada em equipe | `teams/api/teams.api.ts` | `/academico/equipe/buscar` | RF24 |
| GET | `/api/teams/{team_id}/join-requests` | Listar solicitações recebidas pela equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF25 |
| POST | `/api/teams/{team_id}/leadership-requests` | Solicitar liderança de equipe sem líder | `teams/api/my-team.api.ts` | `/academico/equipe` | RF28 |
| GET | `/api/teams/{team_id}/leadership-requests` | Listar solicitações de liderança da equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF28 |
| POST | `/api/teams/{team_id}/leadership-transfer` | Transferir liderança | `teams/api/my-team.api.ts` | `/academico/equipe` | RF27 |
| POST | `/api/teams/{team_id}/leave` | Sair da equipe | `teams/api/my-team.api.ts` | `/academico/equipe` | RF26 |
| POST | `/api/teams/{team_id}/member-notes` | Registrar observação sobre integrante | `evaluations/api/member-evaluation.api.ts` | `/academico/avaliacao-membro` | RF33 |
| GET | `/api/teams/{team_id}/member-notes` | Consultar observações sobre integrantes | `teams/api/teacher.api.ts` | `/professor/integrantes` | RF39 |

## Equipes (admin)

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/teams` | Listar equipes (administração) | `admin/api/teams.api.ts` | `/admin/equipes` | RF13 |
| POST | `/api/admin/teams/{team_id}/disqualify` | Desclassificar equipe | `admin/api/teams.api.ts` | `/admin/equipes/:teamId` | RF13 |

## Projeto

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/teams/{team_id}/project` | Consultar projeto da equipe | `projects/api/project.api.ts` | `/academico/projeto` | RF30 |
| PUT | `/api/teams/{team_id}/project/category` | Escolher a categoria do projeto | `projects/api/project.api.ts` | `/academico/projeto/novo` | RF50 |
| PUT | `/api/teams/{team_id}/project/challenge` | Escolher o desafio do projeto | `projects/api/project.api.ts` | `/academico/projeto/novo` | RF29 |
| PUT | `/api/teams/{team_id}/project/details` | Cadastrar ou atualizar os dados do projeto | `projects/api/project.api.ts` | `/academico/projeto/novo` | RF30 |
| GET | `/api/teams/{team_id}/project/options` | Desafios e categorias elegíveis | `projects/api/project.api.ts` | `/academico/projeto/novo` | RF29, RF50 |

## Entregas

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/deliverable-items/{item_id}/file` | Baixar arquivo de um item da entrega | URL recebida na resposta (shared/lib/download.ts) | `telas de entrega e avaliação` | RF31, RF38 |
| GET | `/api/deliverable-versions/{version_id}/receipt` | Consultar comprovante de envio | URL recebida na resposta (DeliveryConfirmationPage, StageDetailsDialog) | `/academico/projeto/entrega/confirmacao` | RF31 |
| GET | `/api/projects/{project_id}/deliverables` | Consultar entregas do projeto por etapa | `projects/api/deliverables.api.ts` | `/academico/projeto, /professor/projetos/...` | RF31 |
| POST | `/api/projects/{project_id}/stages/{stage_id}/versions` | Enviar ou atualizar entrega da etapa | `deliveries/api/deliveries.api.ts` | `/academico/projeto/entrega` | RF31 |

## Avaliação

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/evaluations/{evaluation_id}/rectifications` | Histórico de retificações da avaliação | `admin/api/rectifications.api.ts` | `/admin/equipes/:teamId` | RF14 |
| POST | `/api/admin/evaluations/{evaluation_id}/rectifications` | Retificar a nota de um critério | `admin/api/rectifications.api.ts` | `/admin/equipes/:teamId` | RF14 |
| GET | `/api/admin/projects/{project_id}/evaluations` | Avaliações finalizadas do projeto | `admin/api/rectifications.api.ts` | `/admin/equipes/:teamId` | RF14 |
| GET | `/api/projects/{project_id}/scores` | Notas e feedbacks das etapas | `evaluations/api/scores.api.ts` | `/academico/notas` | RF32 |
| GET | `/api/projects/{project_id}/stages/{stage_id}/evaluation` | Formulário e avaliação do professor | `deliveries/api/delivery-evaluation.api.ts` | `/professor/projetos/:projectId/etapas/:stageId` | RF38 |
| PUT | `/api/projects/{project_id}/stages/{stage_id}/evaluation` | Salvar avaliação da entrega | `deliveries/api/delivery-evaluation.api.ts` | `/professor/projetos/:projectId/etapas/:stageId` | RF38 |
| GET | `/api/teacher/projects` | Painel de acompanhamento do curso | `deliveries/api/teacher-projects.api.ts · teams/api/teacher.api.ts` | `/professor` | RF37 |

## Avaliação externa

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/evaluator/finalists` | Painel de projetos finalistas | `evaluations/api/final-evaluation.api.ts` | `/avaliador` | RF42 |
| GET | `/api/evaluator/finalists/{project_id}/final-evaluation` | Formulário e avaliação final do projeto | `evaluations/api/final-evaluation.api.ts` | `/avaliador/*` | RF42, RF43 |
| PUT | `/api/evaluator/finalists/{project_id}/final-evaluation` | Avaliar projeto finalista | `evaluations/api/final-evaluation.api.ts` | `/avaliador/*` | RF42, RF43 |

## Resultado

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| POST | `/api/admin/editions/{edition_id}/awards/calculate` | Calcular o pódio | `admin/api/final-phase.api.ts` | `/admin/resultado` | RF15 |
| GET | `/api/admin/editions/{edition_id}/final-form` | Consultar formulário da etapa final | `admin/api/final-phase.api.ts` | `/admin/avaliacao-final` | RF12 |
| PUT | `/api/admin/editions/{edition_id}/final-form` | Estruturar formulário da etapa final | `admin/api/final-phase.api.ts` | `/admin/avaliacao-final` | RF12 |
| POST | `/api/admin/editions/{edition_id}/finalists` | Escolher os finalistas | `admin/api/final-phase.api.ts` | `/admin/resultado` | RF15 |
| GET | `/api/admin/editions/{edition_id}/results` | Consultar o resultado da edição | `admin/api/final-phase.api.ts` | `/admin/resultado` | RF15 |
| POST | `/api/admin/editions/{edition_id}/results/calculate` | Calcular nota final e ranking | `admin/api/final-phase.api.ts` | `/admin/resultado` | RF15 |
| POST | `/api/admin/editions/{edition_id}/results/homologate` | Homologar o resultado | `admin/api/final-phase.api.ts` | `/admin/resultado` | RF15 |

## Cadastros

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/external-evaluators` | Listar avaliadores externos | `admin/api/users.api.ts · evaluators.api.ts` | `/admin/usuarios, /admin/avaliadores` | RF55, RF56 |
| GET | `/api/admin/external-evaluators/{user_id}` | Consultar avaliador externo | `admin/api/users.api.ts · evaluators.api.ts` | `/admin/usuarios, /admin/avaliadores` | RF55, RF56 |
| PATCH | `/api/admin/external-evaluators/{user_id}` | Atualizar cadastro de avaliador externo | `admin/api/users.api.ts · evaluators.api.ts` | `/admin/usuarios, /admin/avaliadores` | RF55, RF56 |
| PATCH | `/api/admin/external-evaluators/{user_id}/status` | Ativar ou desativar avaliador externo | `admin/api/users.api.ts · evaluators.api.ts` | `/admin/usuarios, /admin/avaliadores` | RF55, RF56 |
| GET | `/api/admin/students` | Listar alunos | `admin/api/users.api.ts` | `/admin/usuarios` | RF53, RF56 |
| GET | `/api/admin/students/{user_id}` | Consultar aluno | `admin/api/users.api.ts` | `/admin/usuarios` | RF53, RF56 |
| PATCH | `/api/admin/students/{user_id}` | Atualizar cadastro de aluno | `admin/api/users.api.ts` | `/admin/usuarios` | RF53, RF56 |
| PATCH | `/api/admin/students/{user_id}/status` | Ativar ou desativar aluno | `admin/api/users.api.ts` | `/admin/usuarios` | RF53, RF56 |
| GET | `/api/admin/teachers` | Listar professores | `admin/api/teachers.api.ts · users.api.ts` | `/admin/professores` | RF54, RF56 |
| GET | `/api/admin/teachers/{user_id}` | Consultar professor | `admin/api/teachers.api.ts · users.api.ts` | `/admin/professores` | RF54, RF56 |
| PATCH | `/api/admin/teachers/{user_id}` | Atualizar cadastro de professor | `admin/api/teachers.api.ts · users.api.ts` | `/admin/professores` | RF54, RF56 |
| PATCH | `/api/admin/teachers/{user_id}/status` | Ativar ou desativar professor | `admin/api/teachers.api.ts · users.api.ts` | `/admin/professores` | RF54, RF56 |

## Chamados

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/admin/support/tickets` | Listar chamados (administração) | `admin/api/support.api.ts` | `/admin/chamados` | RF52 |
| GET | `/api/admin/support/tickets/{ticket_id}` | Consultar chamado (administração) | `admin/api/support.api.ts` | `/admin/chamados` | RF52 |
| PATCH | `/api/admin/support/tickets/{ticket_id}` | Atender chamado | `admin/api/support.api.ts` | `/admin/chamados` | RF52 |
| POST | `/api/support/tickets` | Abrir chamado de correção cadastral | `support/api/support.api.ts` | `/academico/duvidas` | RF57 |
| GET | `/api/support/tickets` | Listar meus chamados | `support/api/support.api.ts` | `/academico/duvidas` | RF57 |
| GET | `/api/support/tickets/{ticket_id}` | Consultar meu chamado | `support/api/support.api.ts` | `/academico/duvidas` | RF57 |

## Público

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/public/editions` | Listar edições encerradas | `public-panel/api/public.api.ts` | `/acervo` | RF46 |
| GET | `/api/public/editions/current` | Informações gerais da edição vigente | `public-panel/api/public.api.ts` | `/` | RF44 |
| GET | `/api/public/editions/{edition_id}/regulation/{token}` | Baixar o edital da edição | URL recebida na resposta (regulation_url) | `/` | RF44 |
| GET | `/api/public/editions/{edition_id}/winners` | Galeria de vencedores da edição | `public-panel/api/public.api.ts` | `/acervo` | RF46 |
| GET | `/api/public/projects` | Vitrine e acervo de projetos | `public-panel/api/public.api.ts` | `/projetos, /projetos/:projectId` | RF45 |
| GET | `/api/public/projects/{project_id}` | Detalhe público do projeto | `public-panel/api/public.api.ts` | `/projetos, /projetos/:projectId` | RF45 |

## Notificações

| Método | Endpoint | Operação | Consumidor no front | Tela | Req. |
|---|---|---|---|---|---|
| GET | `/api/notifications` | Listar minhas notificações | `notifications/api/notifications.api.ts` | `sino (todas as áreas)` | RN-ACA-30 |
| POST | `/api/notifications/{notification_id}/read` | Marcar notificação como lida | `notifications/api/notifications.api.ts` | `sino (todas as áreas)` | RN-ACA-30 |
