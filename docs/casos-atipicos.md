# Casos atípicos — o que falta para o sistema absorver

Situações fora do fluxo normal do Desafio X e o que o sistema permite hoje. Levantado lendo o código da `developer` em 28/11/2026; nada aqui foi testado rodando, salvo onde indicado. Cada item que pede rota nova passa pelo processo do contrato (issue de decisão → `gen_openapi.py` → YAML) antes de virar código.

Parte da #217. Decisões dos casos do professor: #304 (28/11/2026).

## 1. Administrador — casos que precisam de rota

Já resolvido sem rota (Django admin, #267 e #301): status e limites da edição só leitura, avaliação e nota só leitura, limite de integrantes no cadastro da equipe, ações "Reverter desclassificação" e "Tornar líder da equipe", status de equipe e projeto só leitura (#327), formação só em edição publicada. Etapa de edição publicada continua ajustável pelo Django admin (#128).

| # | Caso | Hoje | O que falta decidir/implementar |
|---|---|---|---|
| A1 | Adiar o prazo de uma etapa para todas as equipes depois de publicar | Rota `POST /api/admin/stages/{stage_id}/deadline-extensions` (e Django admin) | **Corrigido (#333):** antes de o prazo vencer, só adiando, com justificativa e histórico. A equipe com prorrogação fica com o maior dos dois prazos. Prazo já vencido continua só no Django admin |
| A2 | Prorrogar o prazo de uma equipe pelo painel | Rota `POST /api/admin/teams/{team_id}/deadline-extensions` (e Django admin): uma por projeto e etapa, depois do fim da etapa, com justificativa | **Já atendido** (a rota existe desde 23/11; correção deste levantamento em 29/11). Não implementado: avisar o admin quando a prorrogação passar do prazo de avaliação da etapa (P1) |
| A3 | Reabrir a avaliação de um professor para ele refazer | Não existe. Só a retificação item por item (`POST /api/admin/evaluations/{id}/rectifications`), que muda pontos, não comentários | **Decidido (29/11): fica como está, sem rota.** Erro de nota é resolvido pela retificação; reabrir poderia voltar a pendente uma nota que a equipe já viu |
| A4 | Retirar um arquivo entregue (arquivo errado ou impróprio) | Versões são só leitura em todo lugar | **Decidido (29/11): fica como está, sem rota.** Arquivo errado se resolve com nova versão (depois do prazo, com a prorrogação da A2); o antigo continua no histórico. Arquivo impróprio não tem caminho pela aplicação nem procedimento escrito |
| A5 | Corrigir algo depois de encerrar a edição | Nada: o encerramento é irreversível e `ensure_edition_not_closed` barra nota, desclassificação e avaliador | **Decidido (29/11): fica como está.** O front confirma antes de encerrar, pedindo para conferir notas e resultados (`mudancas-frontend.md`, seção 13) |
| A6 | Reverter desclassificação e trocar líder pelo painel | Só como ação do Django admin | **Decidido (29/11): fica como está, sem rota.** Quem corrige usa as ações do Django admin; os casos de uso (`reinstate_team`, `assign_leader`) já existem se o painel precisar |
| A7 | Status de equipe e projeto editáveis à mão no Django admin | Grava qualquer valor, sem efeitos colaterais | **Corrigido (#327):** status só leitura nos cadastros de equipe e projeto; muda pelas ações e rotas existentes |

## 2. Professor

O professor avalia a entrega das equipes cujo desafio é do curso dele (vínculo ativo em `TeacherCourse`) e decide os pedidos de liderança dessas equipes. A nota da etapa é a média das avaliações **finalizadas**; com menos avaliações que o `min_evaluations` da etapa (padrão 1) ela fica **pendente**, e nota pendente impede aprovar os finalistas (`ensure_no_pending_scores`).

Regras da avaliação: só finaliza depois do prazo de entrega da equipe (com a prorrogação dela) e até o `evaluation_ends_at` da etapa; finalizada é imutável; só muda pela retificação do admin.

| # | Caso | O que acontece hoje | Quem resolve hoje | Lacuna |
|---|---|---|---|---|
| P1 | **Prorrogação da equipe passa do prazo de avaliação** | `ensure_extension_after_stage_end` só exige depois do fim da etapa. Se a prorrogação termina depois de `evaluation_ends_at`, o professor nunca consegue finalizar: antes do prazo da equipe recusa, depois passa do prazo de avaliação. A nota fica pendente e trava os finalistas | Admin estendendo `evaluation_ends_at` da etapa no Django admin (vale para todas as equipes) | **Decidido (28/11): fica como está.** O admin estende o `evaluation_ends_at` da etapa no Django admin quando conceder prorrogação longa |
| P2 | Professor perdeu o prazo de avaliação | Não finaliza mais; a nota fica pendente | Admin estende `evaluation_ends_at` da etapa no Django admin (passo a passo abaixo) | **Decidido (28/11): fica como está, sem rota.** Estender a etapa inteira é seguro: o prazo só controla até quando se finaliza; avaliação finalizada continua imutável e nenhuma nota definitiva muda |
| P3 | Professor finalizou com nota errada | Avaliação imutável | Admin retifica item por item (rota existe, com histórico) | Nenhuma: a retificação basta (A3 decidido: sem rota de reabertura). Comentários não são corrigidos |
| P4 | Curso sem professor ativo (saiu, desativado, sem vínculo) | Ninguém avalia os projetos do curso; nota pendente; pedidos de liderança das equipes ficam parados | Admin vincula outro professor ao curso (rota de professores do admin) | **Corrigido (#317):** desafio criado, reativado ou com curso trocado numa edição publicada exige professores suficientes no curso (400 em `details.course_id`). Desativar ou desvincular professor não é barrado (o acesso cai na hora); o filtro "professores do curso: Insuficientes" na lista de desafios do Django admin mostra onde vincular outro |
| P5 | Professor desligado no meio da etapa, com rascunho | O rascunho fica e não conta; as avaliações já finalizadas continuam valendo na média | Outro professor do curso avalia | Nenhuma, mas o rascunho órfão aparece no Django admin; nada a fazer |
| P6 | `min_evaluations` maior que o número de professores do curso | A nota nunca chega a definitiva; trava os finalistas | Admin baixaria o mínimo, mas a etapa publicada só muda pelo Django admin | **Corrigido (#304):** publicar exige professores ativos suficientes em cada curso com desafio (pendência `teachers`). Professor desligado depois da publicação continua sem aviso (ver P4) |
| P7 | Professor quer corrigir uma avaliação que já finalizou | Imutável. Antes de finalizar, o rascunho pode ser alterado à vontade, até o prazo de avaliação | Admin retifica item por item, com histórico | **Decidido (28/11): fica como está.** Reabrir mudaria uma nota que a equipe já pode estar vendo (a nota aparece assim que fica definitiva, antes do fim do prazo). O front pede confirmação antes de finalizar |
| P8 | Pedido de liderança parado (professor não responde) | Fica `PENDING` sem prazo | Admin usa "Tornar líder da equipe" no Django admin, mas o pedido continua `PENDING` | **Corrigido (#304):** "Tornar líder da equipe" cancela o pedido pendente da equipe, com a justificativa registrada |
| P9 | Professor avalia projeto de equipe desclassificada | `evaluate_submission` não confere o status da equipe; a nota é gravada, mas o projeto já está fora dos finalistas e do ranking | Ninguém precisa agir | **Corrigido (#304):** avaliação de equipe desclassificada ou desfeita é recusada (400 `validation_error`, `details.team`) |
| P10 | Projeto com desafio invalidado (curso sem representante) | Sem desafio, nenhum professor tem vínculo; sem entrega válida, a etapa vira zero (`apply_zero_scores`) | Sistema | Nenhuma: comportamento coerente |
| P11 | Equipe enviou nova versão depois de o professor começar o rascunho | O rascunho continua; a finalização só abre depois do prazo da equipe, então ele avalia a versão válida | Sistema | Nenhuma |
| P12 | Etapa encerra sem entrega de equipe desclassificada ou desfeita | `apply_zero_scores` gravava zero para ela, como para qualquer equipe | Sistema | **Corrigido (#294):** o comando só aplica zero a equipe ativa, como a avaliação em P9 (#304) |

### Passo a passo: estender o prazo de avaliação (P1 e P2)

Quando um professor perde o prazo, ou uma prorrogação de equipe passa do prazo de avaliação:

1. No Django admin, abra **Etapas** e a etapa pontuada em questão.
2. Altere **só** o campo `evaluation_ends_at` para a nova data. O formulário mostra todos os campos da etapa (edição publicada continua ajustável no admin, #128): não mexa em datas de entrega, pontuação nem campos de entrega.
3. Salve e avise o professor.

O que muda: quem ainda tem rascunho, ou não começou, pode finalizar até a nova data. O que não muda: avaliações já finalizadas, notas definitivas, prazo de entrega das equipes. A data nova aparece no painel do aluno e na página pública. Se os resultados da edição já tiverem sido calculados, recalcule depois que as notas pendentes ficarem definitivas.

Se o formulário inteiro preocupar, uma ação "Estender prazo de avaliação" na lista de etapas, só com a data, resolve sem mudar o contrato (não implementada).

## 3. Aluno

O aluno forma a equipe (cria, convida, pede para entrar, responde, sai), troca o líder (transferência ou pedido ao professor) e, como líder, escolhe desafio e categoria, cadastra os dados do projeto e envia as entregas. Também vê as notas e abre chamados. Levantado em 28/11/2026.

| # | Caso | O que acontece hoje | Quem resolve hoje | Lacuna |
|---|---|---|---|---|
| S1 | **Janela extra de formação não deixava escolher o desafio de novo** | O único integrante do curso do desafio sai nas últimas 24h: o desafio é invalidado e a equipe ganha 48h (`formation_extended_until`). As regras de teams aceitavam repor o integrante, mas escolher desafio, categoria e dados do projeto usava só as datas da etapa | Ninguém: a equipe ficava incompleta | **Corrigido (#319):** `ensure_formation_period_is_open` usa a janela da equipe (e exige edição publicada), como em teams. Vale também para renomear a equipe |
| S2 | Líder some ou é desativado perto do prazo de entrega | Só o líder entrega | Integrantes pedem liderança ao professor; admin usa "Tornar líder da equipe" (#299) | Nenhuma: a ação do admin resolve na hora |
| S3 | Arquivo errado enviado | Antes do prazo, nova versão (vale a última) | Equipe | Depois do prazo: prorrogação da equipe (A2, uma por etapa) para enviar nova versão; o arquivo antigo não é retirado (A4 decidido como está) |
| S4 | Equipe perdeu o prazo de entrega por motivo justo | Entrega recusada | Admin prorroga por equipe (rota ou Django admin) | Nenhuma: atendido pela rota (A2) |
| S5 | Aluno quer sair ou trocar de equipe depois da formação | `formation_closed` | Admin pelo cadastro de integrantes no Django admin | Fora do MVP (Art. 18), já decidido |
| S6 | Equipe marcada incompleta no fim da formação | A situação congela e bloqueia as entregas | Admin corrige o que faltava e usa a ação | **Corrigido (#324):** ação "Reclassificar situação" na lista de equipes do Django admin apura de novo com a regra do fim da formação (só equipe ativa, formação encerrada para ela e edição não encerrada) |
| S7 | Aluno desativado continua integrante | Vínculo ativo; conta para o mínimo | Se for o líder, ver S2 | Nenhuma |
| S8 | Admin troca o curso de aluno que está em equipe | O desafio podia ficar sem representante do curso sem ser invalidado | Ninguém | **Corrigido (#322):** o painel recusa trocar o curso de aluno em equipe ativa de edição não encerrada (400 em `details.course_id`). O Django admin continua permitindo, para corrigir cadastro errado |
| S9 | Convites e pedidos de entrada pendentes no fim da formação | Ficavam `PENDING`; responder dava `formation_closed` | Sistema | **Corrigido (#324):** a classificação do fim da formação cancela os convites e pedidos pendentes da equipe |
| S10 | Líder sozinho sai | Equipe desfeita; convites cancelados | Sistema | Nenhuma |
| S11 | Aluno tenta entrar em duas equipes | Banco e regras barram | Sistema | Nenhuma |
| S12 | Aluno sem e-mail confirmado ou inativo recebe convite | Recusado (404) | Sistema | Nenhuma |

## Ordem sugerida

1. Feito na #304: P6, P8 e P9. P1, P2 e P7 decididos como estão.
2. Decisões de contrato: nenhuma pendente. A3, A4, A5 e A6 decididos como estão; A1 corrigido na #333; A2 já atendida pela rota.
3. P4 corrigido na #317 (trava no desafio e filtro no Django admin).
4. Alunos: S1 corrigido na #319, S8 na #322, S6 e S9 na #324. S4 atendido pela rota da A2; S3 sem lacuna além da A4, decidida como está.
