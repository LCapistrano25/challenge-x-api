# 09. Cenários de teste

Base para automação com Cypress. Cada cenário aponta o requisito, o fluxo e o resultado esperado pela API (código de erro estável) e pela tela.

## Estratégia

| Item | Recomendação |
|---|---|
| Ambiente | API e front locais (`docker-compose.yaml` da API + `npm run dev` do front), com banco próprio. **Não** rodar cenários de escrita na homologação: o banco é compartilhado |
| Massa | Comandos `seed_users` e `seed_homologacao` da API; preparação extra por `cy.request` direto na API |
| Login nos testes | Admin e avaliador: `POST /api/auth/sessions/password`. Aluno e professor: só Microsoft em produção; em ambiente local usar a flag `ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES` **apenas no ambiente de teste** ([INC-20](06-inconsistencias.md#inc-20)) |
| CSRF | Toda escrita por `cy.request` precisa do cookie de sessão + cabeçalho `X-CSRFToken` (obtido em `GET /api/auth/csrf`) |
| Tempo | Prazos de etapa ajustados pela própria API (etapas em edição `SETUP`) ou adiamento (A1); evitar depender do relógio real |
| Processos | Rodar `classify_team_status` e `apply_zero_scores` explicitamente (`cy.exec`) quando o cenário depender deles ([INC-02](06-inconsistencias.md#inc-02)) |
| Asserções | Validar o `error.code` da resposta, não a mensagem |

Etiquetas: `@smoke` caminho feliz crítico · `@regra` regra de negócio · `@seguranca` permissão · `@defeito` cenário que hoje falha (com o ID da inconsistência) · `@api` só por requisição · `@e2e` pela tela.

Edição de referência dos exemplos (DUV-020): Formação → Ideação (3,0) → Protótipo (4,0) → Pitch (3,0) → Apresentação final (não pontuada); limites 3–5.

---

## F01 · Preparação da edição

```gherkin
# language: pt
Funcionalidade: Preparação e publicação da edição (RF09, RF47)

  @smoke @e2e
  Cenário: Publicar edição com todas as pré-condições
    Dado que sou administrador autenticado
    E existe uma edição "2027/1" em configuração com cursos, ODS, desafios, categorias,
      limites 3–5, critérios, etapas pontuadas somando 10,00 com critérios vinculados
      e professores suficientes em cada curso com desafio
    Quando abro "/admin/preparar-edicao" e publico anexando o PDF do edital
    Então a edição fica "Publicada"
    E "GET /api/public/editions/current" devolve essa edição com o link do edital

  @regra @api
  Cenário: Publicar com etapas somando menos de 10
    Dado uma edição em configuração com etapas pontuadas somando 9,00
    Quando envio "POST /api/admin/editions/{id}/publish"
    Então recebo 409 "publication_requirements_not_met" com a pendência "stages"

  @regra @api
  Cenário: Segunda edição publicada
    Dado que já existe uma edição publicada
    Quando tento publicar outra edição pronta
    Então recebo 409 "publication_requirements_not_met" com a pendência "published_edition"

  @regra @api
  Cenário: Ano e semestre repetidos
    Quando crio a edição 2027/1 duas vezes
    Então a segunda resposta é 409 "edition_exists"

  @regra @api
  Cenário: Limites travados após publicar
    Dado uma edição publicada
    Quando envio "PATCH /api/admin/editions/{id}" alterando "max_members"
    Então recebo 409 "team_limits_locked"

  @regra @api
  Cenário: Excluir edição com equipes
    Dado uma edição em configuração que já tem equipe
    Quando envio "DELETE /api/admin/editions/{id}"
    Então recebo 409 "edition_in_use"

  @defeito @api @INC-05
  Cenário: Edição nasce com critérios e categorias padrão
    Quando crio uma edição nova
    Então "GET /api/admin/editions/{id}/criteria" devolve os 7 critérios do Quadro 1
    E "GET /api/admin/editions/{id}/categories" devolve as 2 categorias do Art. 2
    # Hoje falha: listas vazias

  @defeito @api @INC-13
  Cenário: Publicar sem etapa de formação
    Dado uma edição pronta, mas sem etapa do tipo FORMATION
    Quando consulto "GET /api/admin/editions/{id}/publication-readiness"
    Então a resposta aponta a falta da etapa de formação
    # Hoje falha: a edição é considerada pronta
```

## F02 · Entrada na plataforma

```gherkin
# language: pt
Funcionalidade: Autenticação e cadastro (RF01, RF18, RF19, RF36.1, RF41)

  @smoke @e2e
  Cenário: Aluno conclui o autocadastro
    Dado um aluno autenticado pela primeira vez
    Quando preencho matrícula, curso e período em "/cadastro"
    Então sou levado para "/academico"

  @regra @api
  Cenário: Matrícula duplicada
    Dado que a matrícula "2027001" já está em uso
    Quando outro aluno envia "POST /api/auth/students" com a mesma matrícula
    Então recebo erro "registration_number_taken"

  @defeito @e2e @INC-01
  Cenário: Recarregar antes de concluir o cadastro
    Dado um aluno autenticado com cadastro pendente
    Quando recarrego a página em "/academico"
    Então sou levado para "/cadastro"
    # Hoje falha: entra na área e recebe 403

  @defeito @e2e @INC-14
  Cenário: Período limitado ao curso
    Dado um curso com 8 períodos
    Quando abro o seletor de período em "/cadastro"
    Então vejo no máximo 8 opções
    # Hoje falha: mostra 10

  @regra @api
  Cenário: Professor configura cursos uma única vez
    Dado um professor que já configurou seus cursos
    Quando envia "POST /api/auth/teachers" de novo
    Então recebe erro "teacher_profile_exists"

  @seguranca @api
  Cenário: Credencial inválida não revela o campo
    Quando envio "POST /api/auth/sessions/password" com senha errada
    Então recebo 401 "invalid_credentials"
    E o mesmo código para e-mail inexistente e conta inativa

  @regra @api
  Cenário: Avaliador sem vínculo com a edição publicada
    Dado um avaliador ativo sem vínculo com a edição publicada
    Quando tento entrar
    Então recebo 403 "reviewer_not_in_current_edition"

  @seguranca @api
  Cenário: Usuário desativado perde a sessão aberta
    Dado um aluno com sessão aberta
    Quando o administrador o desativa
    Então a próxima requisição do aluno é recusada

  @regra @e2e
  Cenário: Chamado cadastral atendido
    Dado um aluno com chamado aberto em "/academico/duvidas"
    Quando o administrador encerra o chamado como atendido com resposta
    Então o aluno recebe notificação e vê a resposta

  @regra @api
  Cenário: Encerrar chamado sem resposta
    Quando o administrador muda o chamado para "CLOSED" sem "support_response"
    Então a operação é recusada

  @defeito @e2e @INC-10
  Cenário: Professor abre chamado pela tela
    Dado um professor autenticado
    Então o menu tem "Dúvidas" e a tela de chamados
    # Hoje falha: não há rota nem menu
```

## F03 · Formação de equipes

```gherkin
# language: pt
Funcionalidade: Formação de equipes (RF21–RF25, RF51)

  Contexto:
    Dado a edição publicada com limites 3–5 e formação aberta

  @smoke @e2e
  Cenário: Criar equipe com dois convites
    Dado que sou aluno sem equipe
    Quando crio a equipe "Alfa" convidando 2 colegas
    Então sou Líder da equipe "Alfa"
    E os 2 colegas recebem convite

  @regra @api
  Esquema do Cenário: Quantidade de convites na criação
    Quando envio "POST /api/teams" com <n> convites
    Então a resposta é <resultado>
    Exemplos:
      | n | resultado                          |
      | 0 | 400 "team_invitations_required"    |
      | 1 | 400 "team_invitations_required"    |
      | 2 | 201                                |
      | 4 | 201                                |
      | 5 | 400 "team_invitations_required"    |

  @regra @api
  Cenário: Convite para aluno já em equipe desfaz a criação
    Dado um colega que já está em outra equipe
    Quando crio equipe convidando esse colega e outro livre
    Então a equipe não é criada

  @regra @e2e
  Cenário: Aceitar convite cancela os demais
    Dado que recebi convites das equipes "Alfa" e "Beta"
    Quando aceito o convite da "Alfa"
    Então o convite da "Beta" fica "Cancelado"

  @regra @api
  Cenário: Pedido de entrada em equipe cheia
    Dado a equipe "Alfa" com 5 integrantes
    Então ela não aparece em "GET /api/teams"
    E "POST /api/teams/{id}/join-requests" é recusado

  @regra @api
  Cenário: Formação encerrada
    Dado que o prazo de formação terminou
    Quando tento criar equipe, convidar, responder ou pedir entrada
    Então recebo 409 "formation_closed"

  @regra @api
  Cenário: Classificação no fim da formação
    Dado a equipe "Alfa" com 2 integrantes no fim da formação
    Quando o comando "classify_team_status" roda
    Então a situação da equipe é "INCOMPLETE" com o requisito de integrantes
    E os convites pendentes ficam "CANCELLED"
```

## F04 · Cadastro do projeto

```gherkin
# language: pt
Funcionalidade: Projeto da equipe (RF29, RF30, RF50)

  @smoke @e2e
  Cenário: Líder completa o projeto
    Dado que sou Líder com a formação aberta
    Quando escolho um desafio do curso de um integrante, a categoria e preencho título, resumo e objetivo
    Então o projeto aparece completo em "/academico/projeto"

  @regra @api
  Cenário: Desafio de curso sem integrante
    Quando escolho desafio de um curso que nenhum integrante cursa
    Então recebo 400 "challenge_not_eligible"

  @regra @api
  Cenário: Dados antes do desafio
    Quando envio "PUT /api/teams/{id}/project/details" sem desafio escolhido
    Então recebo 409 "challenge_not_selected"

  @regra @api
  Cenário: Título equivalente em outra equipe
    Dado o projeto "Água Limpa" na edição
    Quando outra equipe salva o título "  água   limpa "
    Então recebo "project_title_taken"

  @seguranca @api
  Cenário: Integrante comum não altera o projeto
    Quando um integrante que não é Líder envia "PUT .../project/category"
    Então recebo "not_team_leader"

  @regra @api
  Cenário: Projeto congelado após a formação
    Dado que a formação terminou
    Quando o Líder tenta trocar a categoria
    Então recebo 409 "formation_closed"
```

## F05 · Entregas

```gherkin
# language: pt
Funcionalidade: Entregas das etapas (RF31, RF14)

  @smoke @e2e
  Cenário: Envio com comprovante
    Dado equipe completa e etapa "Ideação" aberta
    Quando o Líder envia os itens obrigatórios
    Então vê a confirmação com número da versão e código de verificação

  @regra @api
  Cenário: Nova versão preserva a anterior
    Dado que a equipe já enviou a versão 1
    Quando envia de novo antes do prazo
    Então existe a versão 2 e a versão 1 continua no histórico

  @regra @api
  Esquema do Cenário: Bloqueios de envio
    Dado <situação>
    Quando o Líder envia a entrega
    Então recebo <erro>
    Exemplos:
      | situação                         | erro                           |
      | etapa ainda não aberta           | 409 "stage_not_open"           |
      | prazo encerrado sem prorrogação  | 409 "stage_deadline_closed"    |
      | equipe incompleta                | "team_incomplete"              |
      | equipe desclassificada           | "team_disqualified"            |
      | projeto sem categoria            | 400 "validation_error"         |
      | arquivo com extensão não aceita  | 400 "file_format_not_allowed"  |

  @regra @api
  Cenário: Prorrogação única por equipe e etapa
    Dado que a equipe já tem prorrogação na etapa
    Quando o administrador prorroga de novo
    Então recebe 409 "deadline_extension_already_granted"

  @regra @api
  Cenário: Adiar etapa já vencida
    Dado uma etapa com prazo vencido
    Quando o administrador tenta adiar
    Então recebe 409 "stage_deadline_closed"

  @defeito @e2e @INC-03
  Cenário: Tela respeita a prorrogação
    Dado que o prazo da etapa venceu e a equipe recebeu prorrogação
    Quando o Líder abre "/academico/projeto/entrega"
    Então consegue enviar
    # Hoje falha: a tela diz que o prazo terminou

  @regra @api
  Cenário: Nota zero sem entrega e retorno com prorrogação
    Dado que o prazo venceu sem entrega
    Quando roda "apply_zero_scores"
    Então a nota da etapa é 0,00 com status "ZERO_NO_SUBMISSION"
    Quando o administrador prorroga o prazo e o comando roda de novo
    Então a nota volta a "PENDING"
```

## F06 · Avaliação acadêmica

```gherkin
# language: pt
Funcionalidade: Avaliação da entrega pelo professor (RF37, RF38, RF32)

  @smoke @e2e
  Cenário: Professor finaliza avaliação e a nota fica definitiva
    Dado etapa "Ideação" de 3,0 pontos, 3 critérios de máximo 10 e mínimo de 1 avaliação
    E o prazo de entrega da equipe terminou
    Quando o professor do curso dá 8, 7 e 9 e finaliza
    Então a nota da etapa é 2,40 e "DEFINITIVE"
    E a equipe vê a nota e o feedback sem o nome do professor

  @regra @api
  Cenário: Média entre professores
    Dado mínimo de 2 avaliações e notas 2,40 e 2,10
    Então a nota da etapa é 2,25

  @regra @api
  Cenário: Nota pendente abaixo do mínimo
    Dado mínimo de 2 avaliações e só 1 finalizada
    Quando a equipe consulta "GET /api/projects/{id}/scores"
    Então o status é "PENDING" e valor e feedback não aparecem

  @regra @api
  Cenário: Finalizar antes do prazo da equipe
    Dado que a etapa ainda está aberta para a equipe
    Quando o professor envia status "FINALIZED"
    Então recebe 400 "validation_error"
    E o rascunho (status "DRAFT") é aceito

  @regra @api
  Cenário: Avaliação finalizada é imutável
    Dado uma avaliação finalizada
    Quando o professor envia nova pontuação
    Então recebe 400 "validation_error"

  @seguranca @api
  Cenário: Professor de outro curso
    Quando um professor sem vínculo com o curso do desafio abre a avaliação
    Então recebe 403 "teacher_not_in_course"

  @regra @api
  Cenário: Pontos fora da faixa
    Quando o professor envia 11 num critério de máximo 10
    Então recebe 400 "points_out_of_range"

  @regra @e2e
  Cenário: Retificação recalcula a nota
    Dado uma avaliação finalizada
    Quando o administrador retifica um critério com justificativa
    Então a nota da etapa muda e o histórico registra valor anterior, novo, autor e data
```

## F07 · Integrantes e liderança

```gherkin
# language: pt
Funcionalidade: Saída e liderança (RF26–RF28, RF33, RF39, RF40)

  @regra @api
  Cenário: Saída abaixo do mínimo pede confirmação
    Dado equipe com 3 integrantes e mínimo 3
    Quando um integrante sai sem "confirm"
    Então recebe 409 "leave_below_minimum"
    Quando sai com "confirm" verdadeiro
    Então sai e os demais são notificados

  @regra @api
  Cenário: Janela de 48h
    Dado que faltam menos de 24h para o fim da formação
    Quando a saída deixa a equipe abaixo do mínimo
    Então a equipe ganha "formation_extended_until" 48h após o fim do prazo
    E ninguém mais consegue sair durante a janela

  @regra @api
  Cenário: Líder sozinho desfaz a equipe
    Dado o Líder é o único integrante
    Quando sai
    Então a equipe fica "Desfeita" e os pendentes são cancelados

  @regra @api
  Cenário: Líder com colegas precisa transferir
    Quando o Líder de equipe com colegas tenta sair
    Então recebe "leader_must_transfer"

  @regra @api
  Cenário: Pedido de liderança com líder ativo
    Quando um integrante pede liderança e a equipe tem Líder ativo
    Então recebe 409 "team_has_leader"

  @seguranca @api
  Cenário: Observações sigilosas
    Dado que o Líder registrou observação sobre um integrante
    Então "GET /api/teams/{id}/member-notes" é recusado para alunos
    E é permitido para professor do curso do desafio e para o administrador
```

## F08 e F09 · Resultado e avaliação externa

```gherkin
# language: pt
Funcionalidade: Resultado, finalistas, pódio e avaliação externa (RF15, RF41–RF43)

  @smoke @e2e
  Cenário: Fluxo completo do resultado
    Dado todas as notas de etapa definitivas
    Quando o administrador calcula o resultado
    E escolhe os finalistas automáticos
    E os avaliadores concluem as avaliações externas
    E o administrador calcula o pódio e homologa
    Então o resultado fica homologado

  @regra @api
  Cenário: Empate na 3ª posição
    Dado dois projetos empatados em 3º no mesmo curso
    Quando escolho finalistas sem lista
    Então os dois são finalistas

  @regra @api
  Esquema do Cenário: Bloqueios da homologação
    Dado <situação>
    Quando envio "POST /api/admin/editions/{id}/results/homologate"
    Então recebo 409 <erro>
    Exemplos:
      | situação                          | erro                       |
      | projeto com nota de etapa pendente | "results_pending_scores"  |
      | nota alterada após o cálculo       | "results_outdated"        |
      | pódio não calculado                | "awards_not_calculated"   |

  @regra @api
  Cenário: Pódio por categoria na edição inteira
    Dado finalistas de cursos diferentes na mesma categoria
    Quando calculo o pódio
    Então há no máximo um 1º, um 2º e um 3º por categoria, considerando todos os cursos

  @regra @api
  Cenário: Finalista sem avaliação externa fica sem posição
    Dado um finalista sem avaliação externa concluída
    Quando calculo o pódio
    Então "category_rank" e "award" desse finalista ficam nulos

  @seguranca @api
  Cenário: Avaliador fora da abrangência
    Dado um avaliador com abrangência no curso A
    Quando abre a avaliação de finalista do curso B
    Então recebe 404

  @regra @api
  Cenário: Avaliação externa concluída é imutável
    Dado uma avaliação externa "EVALUATED"
    Quando o avaliador envia novas respostas
    Então recebe "final_evaluation_already_finalized"

  @regra @api
  Cenário: Painel sem formulário publicado
    Dado que o formulário final não foi publicado
    Quando o avaliador abre "GET /api/evaluator/finalists"
    Então recebe "final_form_not_published"
```

## F10 e F11 · Divulgação e encerramento

```gherkin
# language: pt
Funcionalidade: Vitrine, acervo e encerramento (RF44–RF47)

  @smoke @e2e
  Cenário: Visitante vê a edição vigente
    Quando abro "/"
    Então vejo o cronograma com o status de cada fase, as ODS, os desafios e o link do edital

  @seguranca @api
  Cenário: Vitrine sem dados sigilosos
    Quando consulto "GET /api/public/projects/{id}"
    Então não há notas, entregas, feedbacks nem observações

  @regra @api
  Cenário: Projeto desclassificado some da vitrine
    Dado um projeto desclassificado
    Então ele não aparece em "/projetos" e o detalhe responde 404

  @defeito @api @INC-07
  Cenário: Vitrine durante a formação
    Dado um projeto com desafio e sem título, com a formação aberta
    Então ele não aparece em "GET /api/public/projects"
    # Hoje falha: aparece

  @smoke @api
  Cenário: Encerrar a edição
    Dado uma edição publicada e homologada
    Quando o administrador encerra
    Então os projetos não desclassificados ficam "COMPLETED"
    E qualquer escrita na edição responde "edition_closed"
    E a edição aparece em "/acervo" com o pódio por categoria

  @regra @api
  Cenário: Avaliador após o encerramento
    Dado uma edição encerrada
    Quando o avaliador tenta entrar
    Então recebe 403 "reviewer_not_in_current_edition"

  @defeito @api @INC-26
  Cenário: Encerrar sem homologar
    Dado uma edição publicada sem resultado homologado
    Quando o administrador encerra
    Então a operação é recusada ou alertada
    # Hoje: encerra e a edição nunca entra no acervo
```

## Cobertura

| Fluxo | Cenários | @smoke | @defeito |
|---|---|---|---|
| F01 | 8 | 1 | 2 |
| F02 | 11 | 1 | 3 |
| F03 | 7 | 1 | 0 |
| F04 | 6 | 1 | 0 |
| F05 | 7 | 1 | 1 |
| F06 | 8 | 1 | 0 |
| F07 | 6 | 0 | 0 |
| F08–F09 | 8 | 1 | 0 |
| F10–F11 | 7 | 2 | 2 |
| **Total** | **68** | **9** | **8** |

Os cenários `@defeito` documentam o comportamento esperado e hoje falham; servem de teste de regressão para as correções de [06-inconsistencias.md](06-inconsistencias.md).
