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
| API | `ab3f383` | 10/12/2026 | [2026-12-10](#2026-12-10--api--vídeos-de-orientação-reais-na-carga) |
| Front | `200ccda` | 09/12/2026 | [2026-12-09](#2026-12-09--front--pendência-no-lugar-de-entrar-e-ajustes-do-login) |

---

## 2026-12-10 — API — Vídeos de orientação reais na carga

- **Repositório:** API
- **Tipo:** feat
- **Issue:** sem issue (pedido do dono para a apresentação à Reitoria em 10/12/2026)
- **PRs:** #485 (`feat/seed-videos-orientacao` → `developer`) e #486 (`developer` → `main`, com o histórico da #483)
- **Commit na `main`:** `ab3f383`
- **O que mudou:**
  - #485: na `seed_homologacao`, os vídeos de orientação das etapas passam a ser vídeos públicos do YouTube, no lugar dos links fictícios (`desafiox.local/videos`) que abriam uma página de erro. Na formação, ODS e trabalho em equipe; na ideia, Canvas; no protótipo, SWOT; no momento final, pitch. Cada vídeo foi conferido pelo título e pelo canal; o admin troca os vídeos pela tela de etapas.
- **Contrato:** não
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 10/12/2026 (01:15, horário de Brasília). O banco não muda com o deploy: os vídeos novos só aparecem depois de o `seed_homologacao` ser rodado na homologação.
- **Verificação:** CI verde na #485, na #486 e na `main` em `ab3f383` (lint, testes em 3.12 e 3.13, Sonar), com o deploy; teste novo visto falhando antes da troca; `apps/core/tests/test_seed_homologacao.py` e `apps/editions` com 1014 testes.
- **Como desfazer:** PR de reversão da #486

---

## 2026-12-09 — Front — Pendência no lugar de "Entrar" e ajustes do login

- **Repositório:** Front
- **Tipo:** fix
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#147 (`fix/entrar-pendencia-cadastro-aceite` → `developer`), #143 (→ `developer`) e #148 (`developer` → `main`)
- **Commit na `main`:** `200ccda`
- **O que mudou:**
  - #147: quem está logado com cadastro ou aceite pendente vê "Concluir cadastro" (→ `/cadastro`) ou "Aceitar os termos" (→ `/aceite`) no lugar de "Entrar", no menu, na gaveta do celular e no rodapé do Painel Público; o visitante continua com "Entrar". Resolve a pendência da entrada "Aba Desafio X e termos sem sidebar no primeiro acesso";
  - #143: na tela de login, o degradê de "Desafio" cobre o "o" final inteiro e a borda do cartão fica uniforme; a barra lateral ganha o canto de baixo reto no tablet e no desktop (a gaveta do celular segue arredondada).
- **Contrato:** não muda
- **Migração:** não
- **Deploy na homologação:** automático, 09/12/2026 (18:49, horário de Brasília)
- **Verificação:** CI verde na #147, na #143 e na `main` em `200ccda` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso; QA da #147 com a API local, em 1280, 1024 e 375 px, com aluno e professor pendentes e com o visitante; #143 conferida em 375, 440, 820 e 1440 px.
- **Como desfazer:** PR de reversão da #148
- **Pendências:** enquanto a sessão carrega, a moldura pública mostra "Entrar" por 0,1 a 0,4 s antes de trocar o texto (já acontecia antes da #147).

---

## 2026-12-09 — API — Carga de homologação conforme o regulamento

- **Repositório:** API
- **Tipo:** feat
- **Issue:** sem issue (pedido do dono para a apresentação à Reitoria em 10/12/2026)
- **PRs:** #481 (`feat/seed-homologacao-edital` → `developer`) e #482 (`developer` → `main`)
- **Commit na `main`:** `4dcb704`
- **O que mudou:**
  - #481: o `seed_homologacao` monta o banco conforme o Regulamento 2026. A vigente é a 4ª edição; antes dela, três encerradas com pódio (2025/1, 2025/2 e 2026/1), e depois a 5ª, em configuração. Cada edição tem as 5 ODS do regulamento (1, 2, 3, 9 e 16), os 7 critérios do Quadro 1 com o desempate do Art. 24, as categorias A e B do Art. 2, os 47 desafios do Apêndice A e as etapas do Quadro 2.
  - #481: três problemas antigos da carga corrigidos: os chamados abrem no passado e são respondidos depois de abertos; as etapas não se sobrepõem, então o aviso de cronologia do admin some; o link do edital fica vazio, e o front esconde o botão (o PDF não está no git nem na imagem).
- **Contrato:** não
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 09/12/2026 (13:08, horário de Brasília). O banco não muda com o deploy: a carga nova só vale depois de o `seed_homologacao` ser rodado na homologação.
- **Verificação:** CI verde na #481, na #482 e na `main` em `4dcb704` (lint, testes em 3.12 e 3.13, Sonar), com o deploy; suíte completa com 3179 testes na branch; revisão dos testes com 13 mutações; QA local das 9 cenas do roteiro da apresentação e das três correções.
- **Como desfazer:** PR de reversão da #482

---

## 2026-12-09 — Front — Ícone do atalho no celular

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#145 (`feat/icone-atalho-celular` → `developer`) e #146 (`developer` → `main`)
- **Commit na `main`:** `c602302`
- **O que mudou:**
  - #145: o atalho do app na tela inicial do celular ganha o ícone do Desafio X (o X no degradê azul→violeta da landing, sobre o fundo noite), em vez do ícone genérico que o celular montava sozinho;
  - #145: o manifest passa a listar PNGs de 192 e 512 px (o de 512 também como `maskable`) e o `index.html` ganha o `apple-touch-icon` de 180 px; o favicon da aba não muda.
- **Contrato:** não muda
- **Migração:** não
- **Deploy na homologação:** automático, 09/12/2026 (12:58, horário de Brasília)
- **Verificação:** CI verde na #145 e na `main` em `c602302` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso; manifest lido sem erros no Chromium e os três PNGs respondendo 200.
- **Como desfazer:** PR de reversão da #146
- **Pendências:** não testado num Android e num iPhone de verdade; quem já tinha o atalho precisa apagá-lo e criá-lo de novo para ver o ícone.

---

## 2026-12-09 — Front — Aba Desafio X e termos sem sidebar no primeiro acesso

- **Repositório:** Front
- **Tipo:** fix
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#142 (`fix/aba-desafio-x-termos-sem-sidebar` → `developer`) e #144 (`developer` → `main`)
- **Commit na `main`:** `2ca73d9`
- **O que mudou:**
  - #142: a aba do navegador mostra "Desafio X" em vez de "Plataforma";
  - #142: no primeiro acesso, os links "Termos de uso" e "Política de privacidade" da caixa de aceite (`/cadastro` e `/aceite`) abrem na moldura do Painel Público, sem a sidebar do perfil;
  - #142: quem ainda tem cadastro ou aceite pendente vê a landing do visitante em `/`, e `/projetos/:id` também o trata como visitante; quem já concluiu não vê mudança.
- **Contrato:** não muda
- **Migração:** não
- **Deploy na homologação:** automático, 09/12/2026 (12:07, horário de Brasília)
- **Verificação:** CI verde na #142 e na `main` em `2ca73d9` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso; suíte com 1124 testes; QA com a API local, em 1280 e 375 px, com aluno e professor de cadastro ou aceite pendente e com os perfis já cadastrados.
- **Como desfazer:** PR de reversão da #144
- **Pendências:** quem tem cadastro ou aceite pendente vê "Entrar" no menu da moldura pública; o link leva de volta a `/cadastro` ou `/aceite`.

---

## 2026-12-09 — Front — Contrato com as equipes desfeitas

- **Repositório:** Front
- **Tipo:** docs
- **Issue:** challenge-x-api#474
- **PRs:** challenge-x-frontend#140 (`docs/sincronizar-contrato-api-9976b00` → `developer`) e #141 (`developer` → `main`)
- **Commit na `main`:** `80506b0`
- **O que mudou:** a cópia do contrato ficou igual à `main` da API em `9976b00`; só o texto das regras da vitrine pública (exclui equipes desfeitas; projeto de equipe desfeita retorna 404). Nada no código do front.
- **Contrato:** cópia sincronizada; nenhuma rota, campo ou código muda
- **Migração:** não
- **Deploy na homologação:** automático, 09/12/2026 (11:52, horário de Brasília)
- **Verificação:** CI verde na #140 e na `main` em `80506b0` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso.
- **Como desfazer:** PR de reversão da #141

---

## 2026-12-08 — API — Vitrine sem projeto de equipe desfeita

- **Repositório:** API
- **Tipo:** fix
- **Issue:** #474
- **PRs:** #475 (`fix/474-public-equipe-desfeita` → `developer`), #473 (histórico) e #476 (`developer` → `main`)
- **Commit na `main`:** `9976b00`
- **O que mudou:**
  - #475: a vitrine pública só mostra projeto de equipe ativa. Projeto de equipe desfeita (o líder saiu sozinho, sem nenhum integrante ativo) sai da lista, o detalhe responde 404 e ele não entra nos vencedores; equipe desclassificada continua fora, como antes.
- **Contrato:** só o texto das regras de `GET /api/public/projects` e `GET /api/public/projects/{project_id}`; nenhum campo muda (cópia do front em challenge-x-frontend#140)
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 08/12/2026 (23:09, horário de Brasília)
- **Verificação:** CI verde na PR e na `main` em `9976b00` (lint, testes em 3.12 e 3.13), com o deploy; suíte completa com 3171 testes na branch da #475; na homologação, depois do deploy, a vitrine passou de 182 para 180 projetos, nenhum sem integrantes, e o detalhe dos projetos 521 e 522 responde 404.
- **Como desfazer:** PR de reversão da #476

---

## 2026-12-08 — Front — Busca de colegas, avaliador no celular, painel do admin e Ver projeto

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** challenge-x-api#399, #461 e #468
- **PRs:** challenge-x-frontend#132, #127, #129, #134, #135, #136, #137 e #138 (branches → `developer`) e #139 (`developer` → `main`)
- **Commit na `main`:** `19f655c`
- **O que mudou:**
  - #132: criar equipe escolhendo os colegas pelo popup "Buscar colegas", em vez de e-mails, com aviso próprio no limite de buscas (também no "Convidar por nome" do líder);
  - #127: "Projetos finalistas" e "Minhas avaliações" do avaliador externo viram lista de cards no celular (até 40rem), com a tabela acima disso;
  - #129: novo painel do admin (momento da edição, linha do tempo das etapas, números, equipes e "Precisa de atenção") e gaveta pelo ☰ no celular; o painel abre na edição publicada e não troca a edição sozinho;
  - #137: "Ver projeto" mostra os campos descritivos do projeto em cabeçalho, etiquetas e seções;
  - #138: o diálogo devolve o foco a quem o abriu ao fechar;
  - #136: o teste pós-deploy passa a chamar `https://desafioxis.com.br`.
- **Contrato:** a cópia do front (#134, #135 e #137) ficou igual à `main` da API em `c45e66f`
- **Migração:** não
- **Deploy na homologação:** automático, 08/12/2026 (22:24, horário de Brasília), junto com a API `c45e66f`; primeiro deploy com o teste pós-deploy em `desafioxis.com.br`, que passou
- **Verificação:** CI verde em cada PR e na `main` em `19f655c` (lint, testes, build, auditoria) e job de deploy com sucesso; QA na tela do avaliador externo de 320 a 1280 px e do painel do admin a 375 e 1280 px (#127 e #129); QA do popup com a API rodando (#132).
- **Como desfazer:** PR de reversão da #139, junto com a da API #472
- **Pendências:**
  - a gaveta do ☰ não fecha com Esc e o foco não entra nela (já existia, em todos os perfis);
  - painel do admin: edição sem equipes mostra "Ver todas as 0" e "média de 0 por equipe"; o cabeçalho mostra a edição do usuário, não a escolhida no seletor;
  - criar equipe: quando a busca diz que o prazo acabou, o cartão só bloqueia ao recarregar o painel.

---

## 2026-12-08 — API — Campos do projeto no resumo das equipes

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #468
- **PRs:** #470 (branch → `developer`), #471 (histórico) e #472 (`developer` → `main`)
- **Commit na `main`:** `c45e66f`
- **O que mudou:**
  - #470: o resumo do projeto (`TeamProjectSummary`) traz `problem`, `methodology`, `target_audience`, `location`, `advisor_name` e `reference_url` nas cinco rotas que o devolvem (listagem de equipes e pedidos de entrada); `advisor_email` fica de fora.
- **Contrato:** sim — os seis campos novos em `TeamProjectSummary`, pelo `gen_openapi.py`
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 08/12/2026 (22:24, horário de Brasília), junto com o front `19f655c`
- **Verificação:** CI verde na PR e na `main` em `c45e66f` (lint, testes em 3.12 e 3.13), com o deploy; suíte completa com 3163 testes na branch da #470; revisão de segurança sem achado alto ou médio.
- **Como desfazer:** PR de reversão da #472, junto com a do front #139
- **Correção da entrada anterior (2026-12-08, #469):** a pendência "o front não tem mensagem própria … mostram a mensagem genérica" estava errada. O front mostra a `message` da API para `team_disqualified`, `requester_not_member` e `edition_closed` na decisão de liderança (`describeLeadershipDecisionError`); não há pendência no front para esses códigos. A outra pendência, a cópia do contrato (challenge-x-frontend#135), foi mesclada e chegou à `main` do front com a #139.

---

## 2026-12-08 — API — Busca de colegas, non_field_errors e decisão de liderança

- **Repositório:** API
- **Tipo:** fix
- **Issue:** #461, #407, #409, #465 e #466
- **PRs:** #462, #456, #457 e #467 (branches → `developer`), #460 (histórico) e #469 (`developer` → `main`)
- **Commit na `main`:** `a6dcf4f`
- **O que mudou:**
  - #462: as buscas de alunos para convidar só funcionam no prazo de formação (409 `formation_closed`), aceitam até 30 buscas por minuto por usuário (429 `throttled`) e devolvem no máximo 20 por página; o cache do limite guarda até 50 mil entradas e o e-mail do login é cortado em 254 caracteres na chave do limite;
  - #456: erro sem campo vindo do `full_clean()` (constraint) sai em `details.non_field_errors`, como o contrato define, em vez de `details.__all__`;
  - #457 e #467: a decisão do pedido de liderança devolve só códigos do contrato — `leadership_request_not_pending`, `team_has_leader`, `team_disqualified` (equipe desclassificada ou desfeita) e `requester_not_member` (solicitante que deixou a equipe) — e recusa edição encerrada com `edition_closed`.
- **Contrato:** sim — 409 `formation_closed`, resposta 429 e parâmetro `SearchPageSize` nas buscas de alunos; `team_disqualified`, `requester_not_member` e `edition_closed` no 409 de `POST /api/leadership-requests/{leadership_request_id}/decide`. Itens para o front em `docs/api/mudancas-frontend.md` (inclui o 34)
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 08/12/2026 (21:27, horário de Brasília)
- **Verificação:** CI verde em cada PR e na `main` em `a6dcf4f` (lint, testes em 3.12 e 3.13, Sonar), com o deploy; suíte completa com 3154 testes na branch da #467; contrato regenerado, validação com 0 erros.
- **Como desfazer:** PR de reversão da #469
- **Pendências:**
  - a cópia do contrato no front está na challenge-x-frontend#135, ainda aberta;
  - o front não tem mensagem própria para `team_disqualified`, `requester_not_member` e `edition_closed` na decisão de liderança: esses casos mostram a mensagem genérica.

---

## 2026-12-08 — API — Termos v2, seed de homologação e points_out_of_range

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #418, #303 e #405
- **PRs:** #463, #464 e #414 (branches → `developer`), #455 e #458 (histórico) e #459 (`developer` → `main`)
- **Commit na `main`:** `bf4d61f`
- **O que mudou:**
  - #463: `TERMS_VERSION` passa a `"2"`, com os textos oficiais no front; quem aceitou a versão provisória volta a ver `/aceite`;
  - #464: o `seed_homologacao` preenche apresentação do aluno, cursos procurados pela equipe, dados descritivos e declaração do projeto, coordenador por curso, vídeos das etapas e aceite dos termos, e cada professor só avalia os projetos sorteados para ele;
  - #414: nota acima do máximo do critério responde `400 points_out_of_range` na avaliação do professor.
- **Contrato:** só os exemplos de `terms_version` e `accepted_terms_version` mudaram para `"2"`
- **Migração:** não
- **Deploy na homologação:** automático (job `deploy`), 08/12/2026 (19:50, horário de Brasília), junto com o front `c3ed1b6`
- **Verificação:** CI verde em cada PR e na `main` em `bf4d61f` (lint, testes em 3.12 e 3.13, Sonar), com o deploy; suíte completa com 3099 testes na branch do seed; contrato regenerado, validação com 0 erros.
- **Como desfazer:** PR de reversão da #459
- **Pendências:**
  - o deploy não roda o seed: os dados novos só chegam à homologação quando o `seed_homologacao` rodar de novo;
  - com 10 alunos por curso, o seed põe 2 alunos em duas equipes ao mesmo tempo (já existia; com o padrão de 60, não acontece).

---

## 2026-12-08 — Front — Textos oficiais dos termos e troca de edição no admin

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#130 e #131 (branches → `developer`) e #133 (`developer` → `main`)
- **Commit na `main`:** `c3ed1b6`
- **O que mudou:**
  - `/termos` e `/privacidade` mostram os textos oficiais (v1.0) dos Termos de uso e da Política de privacidade, para visitante e para quem está logado;
  - trocar a edição no cabeçalho do admin numa etapa ou num avaliador volta para `/admin`.
- **Contrato:** não mudou (a cópia do front segue com o exemplo antigo de `terms_version` até a sincronização)
- **Migração:** não
- **Deploy na homologação:** automático, 08/12/2026 (19:50, horário de Brasília), junto com a API `bf4d61f`
- **Verificação:** CI verde em cada PR e na `main` em `c3ed1b6` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso; QA dos termos em desktop, celular e admin a 375 px.
- **Como desfazer:** PR de reversão da #133, junto com a da API #459
- **Pendências:**
  - termos: o CNPJ quebra no meio a 320 px, a hifenização automática aparece também no desktop e o foco pelo teclado na tabela de 3 colunas fora do Chromium depende do `Table` compartilhado;
  - a troca de edição descarta alterações não salvas do formulário sem aviso.

---

## 2026-12-08 — Front — Cabeçalho padrão no avaliador e acervo no celular

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#125 (`feat/public-panel-design` → `developer`) e #126 (`developer` → `main`)
- **Commit na `main`:** `a0f062f`
- **O que mudou:**
  - as telas do avaliador externo usam o cabeçalho padrão, com saudação na tela inicial e título da página nas demais, e o fundo na cor padrão do design system;
  - a dica da navegação aparece acima do cabeçalho;
  - no acervo, sai a introdução repetida e o seletor de edições fica alinhado ao cabeçalho no celular, sem cortes ao rolar.
- **Contrato:** não mudou
- **Migração:** não
- **Deploy na homologação:** automático, 08/12/2026 (14:19, horário de Brasília)
- **Verificação:** CI verde na `main` em `a0f062f` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso.
- **Como desfazer:** PR de reversão da #126

---

## 2026-12-07 — Front — Login em tema noite, Meu perfil, ícones de curso e acervo

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#118, #120, #121, #123 (branches → `developer`), #122 (para a branch da #120) e #124 (`developer` → `main`)
- **Commit na `main`:** `f4aa9a4`
- **O que mudou:**
  - login em tema noite, na linguagem do painel público, com três colunas em telas largas, o símbolo oficial e X estático sem WebGL ou com movimento reduzido;
  - "Meu perfil" redesenhado, com o editor "Sobre mim" em destaque, sem mudar regras;
  - ícone do curso ao lado do nome nas telas;
  - novo design do acervo, com seletor de edições e pódio por categoria.
- **Contrato:** não mudou
- **Migração:** não
- **Deploy na homologação:** automático, 07/12/2026 (22:29, horário de Brasília)
- **Verificação:** CI verde na `main` em `f4aa9a4` (lint, testes, build, auditoria, SonarCloud) e job de deploy com sucesso.
- **Como desfazer:** PR de reversão da #124
- **Pendências:**
  - com o login por senha ligado, em 896x700 e 320x640 o botão "Entrar" fica abaixo da dobra; no celular a cena acrescenta cerca de 246 kB.

---

## 2026-12-07 — Front — Formulário da avaliação final e ajustes de layout do admin

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** sem issue
- **PRs:** challenge-x-frontend#115 e challenge-x-frontend#116 (branches → `developer`) e challenge-x-frontend#119 (`developer` → `main`)
- **Commit na `main`:** `1728832`
- **O que mudou:**
  - formulário da avaliação final do admin reorganizado: selo "Rascunho" ou "Publicado", resumo (perguntas, nota total possível e respostas escritas), uma pergunta aberta por vez, estado de salvamento, confirmação ao remover pergunta com texto e aviso com resumo ao publicar;
  - seletor "Edição atual" sem corte, campos alinhados em "Dados da edição" e painel de notificações sem corte pelo cabeçalho.
- **Contrato:** não mudou
- **Migração:** não
- **Deploy na homologação:** automático, 07/12/2026 (12:43, horário de Brasília)
- **Verificação:** CI e job de deploy verdes na `main` em `1728832`. No formulário, 231 testes em `src/features/admin` e conferência com a API local (salvar, publicar, edição encerrada e largura de 375 px).
- **Como desfazer:** PR de reversão da #119
- **Pendências:** reordenar, duplicar, controle segmentado do tipo, salvamento automático e pré-visualização do formulário ficaram fora.

---

## 2026-12-06 — API — Plano 8: perfil do aluno e equipes

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #451
- **PRs:** #452 (accounts) e #453 (teams) (branches → `developer`), #450 (histórico dos planos 1 a 7), #420 e #421 (correções) e #454 (`developer` → `main`)
- **Commit na `main`:** `e2c137e`
- **O que mudou:**
  - perfil do aluno com texto de apresentação (`about`, até 500 caracteres), em `GET` e `PATCH /api/me/profile`, visível só à liderança, aos colegas, ao professor do curso do desafio e ao admin, nunca em rota pública;
  - cursos que a equipe procura (`wanted_course_ids`, até 50), editados pela liderança com a formação aberta;
  - resumo do projeto e apresentação do aluno nos pedidos de entrada e na busca de equipes, sem consulta repetida por pedido;
  - #420: recusa campo extra na prorrogação de prazo da equipe; #421: responde 403 `permission_denied` ao professor sem vínculo na decisão de liderança.
- **Contrato:** mudou (rotas e campos em `docs/api/mudancas-frontend.md`)
- **Migração:** sim. `accounts/0008_student_about` e `teams/0007_team_wanted_courses`
- **Deploy na homologação:** automático (job `deploy`), 06/12/2026 (23:07, horário de Brasília)
- **Verificação:** CI verde em cada PR e na `main` em `e2c137e`, com o deploy; nos apps `accounts` e `teams`, 847 testes; contrato regenerado, validação com 0 erros e nenhuma migração pendente.
- **Como desfazer:** PR de reversão da #454 e as migrações de volta (`teams/0007`, depois `accounts/0008`)
- **Pendências:**
  - textos dos termos e da privacidade ainda provisórios;
  - formação de equipes da edição de teste já encerrada, então a edição dos cursos procurados só pode ser vista numa edição com a formação aberta.

---

## 2026-12-06 — Front — Plano 8, login novo e painel público

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** challenge-x-api#451
- **PRs:** challenge-x-frontend#112 (plano 8), #98 e #99 (login), #100 e #108 (painel público e home do acadêmico), #87, #91 e #93 (correções), #111 e #113 (infra), #84, #109 e #110 (documentação) (branches → `developer`) e #114 (`developer` → `main`)
- **Commit na `main`:** `5fbe9e8`
- **O que mudou:**
  - tela "Meu perfil" com o texto de apresentação, cursos que a equipe procura, "Ver projeto" na busca de equipes e apresentação do aluno nos pedidos;
  - login redesenhado (moldura dividida, introdução animada da marca, fonte Sora, "Avaliador externo" como link);
  - novo painel público e home do acadêmico repaginada;
  - SonarCloud, CodeQL e OWASP ZAP no CI, e cabeçalhos de segurança no nginx;
  - mapeamento de fluxos de ponta a ponta em `docs/mapeamento-fluxos` (referência de 02/12, defasada em relação à `developer`).
- **Contrato:** a cópia do front foi sincronizada com a API (limite de 50 cursos procurados)
- **Migração:** não
- **Deploy na homologação:** automático, 06/12/2026 (23:06, horário de Brasília)
- **Verificação:** CI verde em cada PR e na `main` em `5fbe9e8`, com o deploy.
- **Como desfazer:** PR de reversão da #114
- **Pendências:**
  - o login novo não foi testado com uma conta real depois da atualização com a `developer`, nem em `prefers-reduced-motion`;
  - o mapeamento de fluxos (`04`, `05` e `06`) precisa ser reconferido contra a `developer`.

---

## 2026-12-06 — Front — Telas dos planos 1 a 7 da lista de 05/12

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** #417 (campos do projeto), #418 (aceites); os planos 3 a 7 não têm issue, por decisão do dono
- **PRs:** challenge-x-frontend#101 a challenge-x-frontend#107 (branches → `main`, mescladas na ordem)
- **Commit na `main`:** `6e66d7d`
- **O que mudou:**
  - campos descritivos do projeto e aceite dos termos e da declaração (com "Sair" em `/aceite` e `/cadastro`);
  - selo de último dia, próximo prazo e vídeos de orientação por etapa;
  - níveis e faixas do Quadro 1 nas rubricas;
  - edição do projeto ao longo do desafio, com histórico, e coordenador do curso nos pedidos de liderança;
  - distribuição dos avaliadores (só consulta em edição encerrada);
  - parecer final, desempate, canvas de seis blocos e sino de avisos para todos os perfis.
- **Contrato:** a cópia do front foi sincronizada com as branches da API em cada plano
- **Migração:** não
- **Deploy na homologação:** automático, 06/12/2026
- **Verificação:** CI verde em cada PR e na `main` em `6e66d7d`, com o deploy. No topo da pilha, 804 testes, typecheck, lint e build. Implementação, testes, segurança e QA aprovados por plano.
- **Como desfazer:** PR de reversão das #101 a #107
- **Pendências:**
  - textos de `/termos` e `/privacidade` (as páginas ainda são provisórias);
  - defeitos baixos: Esc do sino, desempate homologado editável até o primeiro 409, tabela de avaliadores a 375 px, botão "Editar projeto" e projeto sem eixo com a edição encerrada.

---

## 2026-12-06 — API — Planos 1 a 7 da lista de 05/12

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #417 (campos do projeto), #418 (aceites); os planos 3 a 7 não têm issue, por decisão do dono
- **PRs:** #424 a #447 (branches → `developer`, mescladas na ordem), #448 (fix), #449 (`developer` → `main`)
- **Commit na `main`:** `052d039`
- **O que mudou:**
  - campos descritivos do projeto, aceite dos termos e declaração do projeto;
  - as 17 ODS e vídeos de orientação por etapa;
  - pré-carga do Quadro 1 e das categorias na edição nova;
  - edição do projeto ao longo do desafio, com histórico, e professor coordenador que decide os pedidos de liderança;
  - sorteio dos avaliadores (só o sorteado avalia) e distribuição pelo admin;
  - parecer final, desempate ajustável, canvas de seis blocos, avisos e lembretes de prazo.
- **Também foi junto na #449:** `filelock` 4.3.3 (#423), critérios da etapa na ordem de cadastro (#448) e o registro da entrega anterior neste arquivo (#416).
- **Contrato:** mudou (decisões #417 e #418 e os planos da lista de 05/12; rotas e campos em `docs/api/mudancas-frontend.md`)
- **Migração:** sim. `accounts/0006_terms_acceptance`, `accounts/0007_teacher_course_coordinator`, `core/0005_seed_remaining_sdgs`, `editions/0009_stage_videos`, `editions/0010_tiebreak_change`, `evaluations/0004_project_evaluator`, `notifications/0002_notification_dedupe_key`, `projects/0008_project_detail_fields`, `projects/0009_project_declaration` e `projects/0010_project_revision`. A carga das ODS ativa 12 ODS em bancos existentes.
- **Deploy na homologação:** automático (job `deploy`), 06/12/2026
- **Verificação:**
  - CI verde em cada PR, na `developer` e na `main` em `052d039`, com o deploy;
  - no topo do plano 7, 3031 testes; depois da #448, 3032;
  - contrato regenerado igual ao YAML, validação com 0 erros e nenhuma migração pendente.
- **Como desfazer:** PR de reversão da #449 e as migrações de volta, app por app, na ordem inversa
- **Pendências:**
  - rodar `draw_evaluators` no servidor e agendar `draw_evaluators` e `send_reminders` de hora em hora (o cron documentado usa `~/challenge-x-api`; a homologação roda em `/srv/desafiox/homolog/api`);
  - quando os textos dos termos entrarem, trocar `TERMS_VERSION` para `"2"`;
  - plano 8 (perfil e equipes) ainda não publicado.

---

## 2026-12-04 — Front — Telas da rodada de sugestões (#399)

- **Repositório:** Front
- **Tipo:** feat
- **Issue:** #399 (decisão, itens 1 a 6)
- **PRs:** challenge-x-frontend#94, challenge-x-frontend#95, challenge-x-frontend#96, challenge-x-frontend#97 (branches → `main`)
- **Commit na `main`:** `4510d41` (telas, até a #96) e `7461089` (contrato, #97)
- **O que mudou:**
  - o admin preenche "O que entregar" na etapa, e o aluno lê o texto;
  - o chamado mostra "Respondido em";
  - recado opcional no convite e no pedido de entrada;
  - qualquer integrante registra observação sobre os colegas;
  - a etapa pode pedir uma entrega em texto;
  - "Criar equipe" busca colegas pelo nome;
  - o início da etapa nova vem preenchido, o acervo filtra por edição e o site pode ser instalado como app (sem uso offline).
- **Contrato:** a cópia do front foi sincronizada com a `main` da API (#94 e #97)
- **Migração:** não
- **Deploy na homologação:** automático, 04/12/2026
- **Verificação:** CI e job de deploy verdes na `main` em `4510d41` e `7461089`. Os runs dos merges da #94 e da #95 foram cancelados, e o código delas foi no deploy da #96. Na #96, a suíte local deu 531 de 532; a falha foi um timeout em `SubmitDeliveryPage.test.tsx`, que passa rodando sozinho.
- **Como desfazer:** PR de reversão das #94 a #97
- **Pendências:** Refs #399 (item 7)

---

## 2026-12-04 — API — Rodada de sugestões da homologação, parte 2 (#399)

- **Repositório:** API
- **Tipo:** feat
- **Issue:** #399 (decisão, itens 5 e 6, e notificações)
- **PRs:** #410, #411, #412 (branches → `developer`), #413 (`developer` → `main`)
- **Commit na `main`:** `d8d0cb1`
- **O que mudou:**
  - a etapa pode pedir um texto digitado no sistema, de até 5.000 caracteres;
  - o aluno sem equipe busca colegas antes de criá-la;
  - os integrantes são notificados quando a nota é publicada e quando a equipe é desclassificada.
- **Também foi junto na #413:** o registro da entrega anterior neste arquivo (#406).
- **Contrato:** mudou, conforme a decisão #399: `FieldType` ganha `TEXT`, campo `text` na entrega e rota `GET /api/me/invitable-students`. Ver `docs/api/mudancas-frontend.md`.
- **Migração:** sim. `editions/0008_field_kind_text` e `projects/0007_field_kind_text` (opção nova e constraint recriada). Reversíveis enquanto não houver item de entrega do tipo `TEXT` gravado.
- **Deploy na homologação:** automático (job `deploy`), 04/12/2026
- **Verificação:** CI e job `deploy` verdes na `main`. Na `developer`, contrato regenerado igual ao YAML, validação com 0 erros e nenhuma migração pendente.
- **Como desfazer:** PR de reversão da #413; as migrações voltam com `migrate projects 0006` e `migrate editions 0007`
- **Pendências:** Refs #399 (item 7)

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
