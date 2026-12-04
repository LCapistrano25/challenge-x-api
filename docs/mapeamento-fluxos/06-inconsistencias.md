# 06. Inconsistências

Comparação entre a revisão 09 do Documento de Requisitos, as decisões do repositório e o código (`d48605b` / `c00364d`). Nada foi corrigido: as soluções são sugestões.

## Resumo

| Status | Qtd. | IDs |
|---|---|---|
| 🔴 Aberta, severidade alta | 3 | 01, 02, 03 |
| 🟠 Aberta, severidade média | 8 | 04, 05, 07, 09, 10, 13, 24, 26 |
| 🟡 Aberta, severidade baixa | 5 | 14, 15, 16, 17, 18 |
| ⚪ Informativa | 7 | 19, 20, 21, 22, 23, 25, 27 |
| ✅ Resolvida por decisão ou pela revisão 09 | 4 | 06, 08, 11, 12 |

## Abertas

### INC-01

**`/api/auth/me` não devolve `profile_completed`** · 🔴 Alta · Defeito de back-end

| Item | Descrição |
|---|---|
| Evidência | `apps/accounts/views/login.py` (`user_data`); front `src/features/auth/roles.ts`; relatório E2E do front, defeito #4 |
| Requisito | RF19, RF36.1 |
| Cenário | Aluno faz login Microsoft, não conclui `/cadastro` e recarrega a página → o guard não sabe que o cadastro está pendente → entra em `/academico` e recebe 403 em todas as chamadas |
| Sugestão | Incluir `profile_completed` na resposta de `GET /api/auth/me` |

### INC-02

**Processos automáticos sem agendamento versionado** · 🔴 Alta · Operação

| Item | Descrição |
|---|---|
| Evidência | Comandos `classify_team_status` e `apply_zero_scores`; `deploy/` só tem o `Caddyfile`; nem `docker-compose.prod.yaml` nem o `Dockerfile` agendam os comandos |
| Requisito | RF51, RN-ACA-12, RN-ACA-26, RN-ACA-37, RN-ACA-42, RN-ADM-24 |
| Impacto | Se não rodarem: nenhuma equipe fica `INCOMPLETE`, convites ficam `PENDING` após a formação, não há nota zero e o projeto sem entrega fica fora do ranking por nota pendente, o que bloqueia a homologação (`results_pending_scores`) |
| Sugestão | Agendar (cron no host, container de agendamento ou tarefa periódica) e documentar no `deploy/` |
| Decisão | Registrado como risco (DUV-005) |

### INC-03

**Prazo prorrogado não aparece para o aluno** · 🔴 Alta · Defeito de integração

| Item | Descrição |
|---|---|
| Evidência | Relatório E2E do front, defeito #3; serializers de `projects` não expõem o prazo efetivo da equipe |
| Requisito | RF14, RF31, RN-ACA-13 |
| Cenário | Admin prorroga o prazo da equipe → `/academico/projeto/entrega` continua dizendo "prazo terminou" e bloqueia o envio, embora a API aceite |
| Sugestão | Expor o prazo efetivo (etapa + prorrogação) em `GET /api/projects/{id}/deliverables` e usar na tela |

### INC-04

**Equipe sem líder só surge por intervenção externa** · 🟠 Média · Lacuna de regra

| Item | Descrição |
|---|---|
| Evidência | `apps/accounts/use_cases/set_user_active.py` não mexe na liderança; `teams/rules.py` exige transferência antes da saída do líder; E2E #6 |
| Requisito | RF28, RF40, RN-ACA-40, RN-PRO-08 |
| Impacto | O caminho "integrante pede liderança → professor aprova" não é alcançável pela aplicação. Líder desativado continua sendo o único que pode entregar |
| Decisão | Aceito como limitação conhecida; correção pelo Django admin ("Tornar líder da equipe", S2) (DUV-007-1) |
| Sugestão futura | Ao desativar a conta do líder, desativar o vínculo `LEADER` |

### INC-05

**Edição nasce sem os 7 critérios e as 2 categorias** · 🟠 Média · Requisito não implementado

| Item | Descrição |
|---|---|
| Evidência | `apps/editions/use_cases/create_edition.py` |
| Requisito | RF06 r1, RF49 r1, RN-ADM-22 (revisão 09: "cada edição nasce com os 7 critérios ... e as 2 categorias") |
| Decisão | Regra mantida; implementação pendente na issue #130 (P-18). O texto oficial dos critérios já está em `docs/decisoes-regulamento.md` |
| Sugestão | Criar critérios (com `tiebreak_order` 1 e 2 nos critérios 1 e 4) e categorias em `create_edition` |

### INC-07

**Vitrine mostra projeto sem título e durante a formação** · 🟠 Média · Divergência

| Item | Descrição |
|---|---|
| Evidência | `apps/public/selectors.py` (filtro por projeto com desafio e equipe não desclassificada) |
| Requisito | RN-PUB-07 (revisão 09): só título e resumo cadastrados, após o fim da formação |
| Sugestão | Filtrar por título e resumo não vazios e pela formação encerrada |

### INC-09

**Avaliador com sessão aberta vê formulário editável em edição encerrada** · 🟠 Média · Defeito de front/back

| Item | Descrição |
|---|---|
| Evidência | Relatório E2E do front, defeito #20 (não corrigido) |
| Requisito | RN-AVA-11 |
| Sugestão | `GET .../final-evaluation` informar somente leitura quando a edição estiver `CLOSED`, e a tela respeitar |

### INC-10

**Professor sem tela de chamados** · 🟠 Média · Lacuna de front

| Item | Descrição |
|---|---|
| Evidência | `src/app/config/navigation.tsx` (menu do professor sem "Dúvidas"); `routes.tsx` (`/academico/duvidas` só para `STUDENT`); a API aceita professor em `POST /api/support/tickets` |
| Requisito | RF57 (revisão 09: "Acadêmico e Professor") |
| Sugestão | Rota `/professor/duvidas` reaproveitando `HelpCenterPage` |

### INC-13

**Edição pode ser publicada sem etapa de formação** · 🟠 Média · Divergência

| Item | Descrição |
|---|---|
| Evidência | `apps/editions/rules.py`: `publication_pending` confere cursos, ODS, desafios, categorias, critérios, limites, soma das etapas, critérios por etapa e professores, mas não a etapa `FORMATION`. Só há `ensure_formation_stage_is_unique` |
| Requisito | RN-ADM-14 (prazo de formação obrigatório) |
| Impacto | Sem formação, `POST /api/teams` sempre recusa (`formation_closed`) e a edição fica inutilizável |
| Sugestão | Adicionar pendência `formation_stage` |

### INC-24

**Desclassificação a qualquer momento e sem aviso à equipe** · 🟠 Média · Divergência parcial

| Item | Descrição |
|---|---|
| Evidência | `apps/teams/use_cases/disqualify_team.py` (sem notificação; permitida em qualquer fase da edição publicada) |
| Requisito | RN-ADM-29 ("ocorre no início da edição"); RN-ACA-30 (notificações ao acadêmico) |
| Sugestão | Confirmar se o "início" é restrição ou exemplo; notificar a equipe |

### INC-26

**Edição pode ser encerrada sem resultado homologado** · 🟠 Média · Lacuna de regra

| Item | Descrição |
|---|---|
| Evidência | `apps/editions/use_cases/close_edition.py` só confere o status `PUBLISHED` |
| Requisito | RN-PUB-08 (acervo só com resultado homologado); RN-ADM-33 (nada muda após encerrar) |
| Impacto | Encerrar antes de homologar deixa a edição fora do acervo para sempre: depois de `CLOSED` não é possível homologar |
| Sugestão | Exigir homologação para encerrar, ou ao menos alertar na tela |

### INC-14

**Cadastro oferece períodos além do curso** · 🟡 Baixa

`GET /api/courses` não devolve `term_count` (`apps/core/use_cases/list_public_courses.py`); a tela `/cadastro` oferece 10 períodos para curso de 8; a API recusa. E2E #17. Requisito RF19 r2. Sugestão: expor `term_count`.

### INC-15

**Nomes duplicados por maiúsculas e minúsculas** · 🟡 Baixa

Equipes e categorias aceitam nomes que só diferem na caixa (E2E #16). Título de projeto já ignora (RN-ACA-03). Sugestão: unicidade case-insensitive.

### INC-16

**`REQUIREMENTS_NOT_MET` sem uso** · 🟡 Baixa · Documento e código

`apps/teams/enums.py` define o valor; `flag_team_status.py` grava só `COMPLETE` ou `INCOMPLETE`. A revisão 09 ainda lista "requisitos não atendidos" como situação da equipe. Decisão: registrar como inconsistência do documento (DUV-016); o código está certo.

### INC-17

**Cópia do OpenAPI no front desatualizada** · 🟡 Baixa

`challenge-x-frontend/docs/api/openapi.yaml` tem 109 operações (a API tem 132) e rotas de certificado inexistentes. Sugestão: sincronizar ou apontar para o arquivo da API.

### INC-18

**Código morto e páginas legais vazias** · 🟡 Baixa

`src/features/auth/pages/RegisterPage.tsx` sem rota; `/termos` e `/privacidade` são `PagePlaceholder`.

## Informativas

### INC-19

**Operações só no Django admin.** Reverter desclassificação, tornar líder, reclassificar equipe, ajustar etapa publicada e prazo vencido, editar integrantes após a formação. Decisão: canal administrativo secundário (A5, A6, A7, P1, P2, P8, S2, S5, S6). Ver [01](01-visao-geral-e-arquitetura.md#canal-administrativo-secundário-django-admin-dec).

### INC-20

**Credenciais e flag de login por senha.** O documento de acessos da homologação traz a senha comum em texto (não reproduzida aqui). A flag `ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES` (`config/settings/base.py`) libera senha para aluno e professor. Requisito RNF de segurança. Sugestão: garantir a flag desligada em produção e retirar a senha do documento.

### INC-21

**Limite de tentativas de login em cache local.** `config/settings/base.py` usa cache por processo; com vários workers o limite se multiplica. Sugestão: cache compartilhado.

### INC-22

**`GET /api/sdgs` podia devolver campos administrativos.** Registrado em `docs/testes/README.md` §5 item 2. Não reconfirmado nesta análise.

### INC-23

**Inconsistências restantes do Documento de Requisitos (revisão 09).**

- RF10 e RF16 ainda trazem o texto "IGNORE ESSE REQUISITO FUNCIONAL, ELE NÃO VAI EXISTIR".
- A capa ainda diz "Versão 1.7", embora o histórico tenha a revisão 09.
- A tabela de dados da equipe ainda lista "requisitos não atendidos" ([INC-16](#inc-16)).
- RN-ACA-36 diz que os dados ficam "para consulta conforme as permissões", sem dizer quem consulta após o encerramento (decidido: só acervo público).

Já corrigidos pela revisão 09: UC01 de outro sistema (agora UC00), RNs repetidos (agora `RN-ADM-xx` etc.), "RFXX" (agora RF52–RF57), RN "a validar".

### INC-25

**Líder não relê a observação que registrou.** Conforme RN-ACA-46 (o conteúdo não é consultável pelo líder). Registrado só como ponto de UX: a tela não confirma o que foi gravado.

### INC-27

**Descrições do OpenAPI desatualizadas em dois pontos.**

- `authCreateMicrosoftSession` cita os domínios `@a.` e `@p.` fixos, mas o código usa a tabela de domínios do RF02 (`ensure_microsoft_domain`).
- `editionsClose` diz "exceto emissão de certificados", que não existe (D-07).

## Resolvidas

| ID | Problema | Resolução |
|---|---|---|
| INC-06 | Criar equipe exige convites | Revisão 09, RF21: regra oficial |
| INC-08 | Aluno e avaliador perdem acesso após o encerramento | Revisão 09, RN-AVA-11 (avaliador não acessa) e decisão DUV-010-1 (aluno só acervo) |
| INC-11 | Pedido de liderança exige desafio | Revisão 09, RF28: regra oficial (#285) |
| INC-12 | Homologação com avaliação externa pendente | Revisão 09, RN-AVA-09: finalista sem avaliação fica sem posição (DUV-018) |
