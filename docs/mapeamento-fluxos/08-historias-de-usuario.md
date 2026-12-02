# 08. Histórias de usuário

Escritas a partir do comportamento confirmado (revisão 09 + decisões + código). Cada história aponta o requisito e o fluxo; os critérios de aceite viram os cenários de [09-cenarios-de-teste.md](09-cenarios-de-teste.md).

Formato: **Como** \<ator\>, **quero** \<ação\>, **para** \<valor\>. Situação: ✅ atende hoje · 🟡 atende com ressalva · ⚠️ diverge.

## Administrador

### HU-ADM-01: Preparar a edição · RF47, RF48, RF49 · [Fluxo 01](fluxos/01-preparacao-da-edicao.md) · 🟡

Como administrador, quero criar a edição do semestre e configurar limites e categorias, para deixá-la pronta para publicar.

- [ ] Criar edição com ano e semestre inéditos; ela nasce "Em configuração".
- [ ] Ano/semestre repetido é recusado.
- [ ] Limites: mínimo ≥ 1 e ≤ máximo; travados após publicar.
- [ ] A edição já nasce com as 2 categorias do Art. 2 e os 7 critérios do Quadro 1. ⚠️ não implementado ([INC-05](06-inconsistencias.md#inc-05))
- [ ] Edição em configuração sem equipes, projetos nem resultados pode ser excluída.

### HU-ADM-02: Configurar etapas e rubrica · RF06, RF07, RF08 · [Fluxo 01](fluxos/01-preparacao-da-edicao.md) · ✅

Como administrador, quero cadastrar etapas, critérios e pesos, para que os professores avaliem com a rubrica oficial.

- [ ] Etapa com fim depois do início, ordem única, tipo formação/entrega/final.
- [ ] Etapa pontuada exige valor e prazo de avaliação posterior ao fim das entregas.
- [ ] Critério com nome único e ordem de desempate única na edição.
- [ ] Critério na etapa vale 10 por padrão, com máximo > 0; a soma não precisa igualar o valor da etapa.
- [ ] A soma 10,00 das etapas pontuadas só é exigida na publicação.

### HU-ADM-03: Publicar o edital · RF09 · [Fluxo 01](fluxos/01-preparacao-da-edicao.md) · 🟡

Como administrador, quero ver o que falta e publicar com o PDF do edital, para abrir a edição ao público.

- [ ] A tela lista as pendências antes de publicar.
- [ ] Com pendência, a publicação é recusada e as pendências aparecem.
- [ ] Só uma edição publicada por vez.
- [ ] Após publicar, etapas, critérios por etapa e limites ficam congelados.
- [ ] Sem etapa de formação, a publicação deveria ser recusada. ⚠️ ([INC-13](06-inconsistencias.md#inc-13))

### HU-ADM-04: Cadastrar e vincular avaliadores · RF11 · [Fluxo 09](fluxos/09-avaliacao-externa.md) · ✅

Como administrador, quero criar a conta do avaliador e vinculá-lo à edição com uma abrangência, para que ele avalie os finalistas certos.

- [ ] E-mail único, sem restrição de domínio; senha nunca devolvida.
- [ ] Uma abrangência por avaliador e edição (um curso ou todos).

### HU-ADM-05: Montar o formulário da avaliação final · RF12 · [Fluxo 09](fluxos/09-avaliacao-externa.md) · ✅

- [ ] Perguntas de nota (máximo > 0), conceito e texto, em ordem única.
- [ ] Formulário vazio não publica; publicado não republica; com respostas não muda.

### HU-ADM-06: Ajustar prazos · RF14 · [Fluxo 05](fluxos/05-entregas.md) · ✅

Como administrador, quero prorrogar o prazo de uma equipe ou adiar a etapa para todos, para tratar casos justificados.

- [ ] Prorrogação: uma por equipe e etapa, depois do fim da etapa, com justificativa.
- [ ] Adiamento: só antes de vencer, só para frente, com justificativa; pode repetir.
- [ ] Equipe já prorrogada não recebe outra prorrogação.
- [ ] Histórico de prorrogações e adiamentos consultável.

### HU-ADM-07: Retificar nota · RF14 · [Fluxo 06](fluxos/06-avaliacao-academica.md) · ✅

- [ ] Só em avaliação finalizada; justificativa obrigatória; valor novo diferente e dentro da faixa.
- [ ] A nota da etapa é recalculada na hora.
- [ ] Histórico imutável; edição encerrada não aceita.

### HU-ADM-08: Desclassificar equipe · RF13 · 🟡

- [ ] Justificativa obrigatória; grava data e responsável.
- [ ] Equipe e projeto ficam desclassificados; saem da vitrine, do ranking e das entregas.
- [ ] A equipe é avisada. ⚠️ não notifica ([INC-24](06-inconsistencias.md#inc-24))

### HU-ADM-09: Apurar e homologar o resultado · RF15 · [Fluxo 08](fluxos/08-resultado-finalistas-podio.md) · ✅

Como administrador, quero calcular o ranking, escolher finalistas, calcular o pódio e homologar, para divulgar o resultado oficial.

- [ ] Ranking por curso com desempate do Art. 24; lista de excluídos com motivo.
- [ ] Finalistas automáticos (3 por curso, empate no 3º leva todos) ou lista da comissão.
- [ ] Pódio de 1º a 3º por categoria na edição inteira, pela média das avaliações externas.
- [ ] Homologar é recusado com nota pendente, cálculo desatualizado ou pódio não calculado.

### HU-ADM-10: Encerrar a edição · RF47 · [Fluxo 11](fluxos/11-encerramento.md) · 🟡

- [ ] Só edição publicada; irreversível; projetos viram concluídos.
- [ ] Depois de encerrar, nenhuma alteração é aceita.
- [ ] Encerrar sem homologar deveria ser bloqueado ou alertado. ⚠️ ([INC-26](06-inconsistencias.md#inc-26))

### HU-ADM-11: Atender chamados e corrigir cadastros · RF52–RF56 · [Fluxo 02](fluxos/02-entrada-na-plataforma.md) · ✅

- [ ] Lista e detalhe de chamados; mudar status e prioridade.
- [ ] Encerrar exige resposta; o solicitante é notificado.
- [ ] Corrigir aluno (matrícula única, período válido, sem trocar curso de quem está em equipe ativa), professor (cursos) e avaliador.
- [ ] Desativar usuário derruba as sessões abertas.

## Acadêmico

### HU-ACA-01: Entrar e completar o cadastro · RF18, RF19 · 🟡

Como acadêmico, quero entrar com a conta Microsoft e informar matrícula, curso e período, para participar do Desafio X.

- [ ] Só domínio institucional de aluno entra como acadêmico.
- [ ] No primeiro acesso sou levado ao cadastro.
- [ ] Ao recarregar a página antes de concluir, continuo no cadastro. ⚠️ ([INC-01](06-inconsistencias.md#inc-01))
- [ ] Período limitado à quantidade do curso. ⚠️ ([INC-14](06-inconsistencias.md#inc-14))
- [ ] Matrícula duplicada é recusada.

### HU-ACA-02: Criar equipe com convites · RF21, RF22 · ✅

Como acadêmico, quero criar uma equipe já convidando colegas, para formar o time dentro do prazo.

- [ ] Informo nome e de (mín−1) a (máx−1) convidados; fora disso, é recusado.
- [ ] Viro Líder; os convidados são notificados.
- [ ] Nome repetido na edição é recusado.
- [ ] Fora do prazo de formação, é recusado.

### HU-ACA-03: Entrar em equipe · RF23, RF24, RF25 · ✅

- [ ] Vejo e respondo convites recebidos.
- [ ] Busco equipes com vaga e peço para entrar; só um pedido pendente por equipe.
- [ ] O Líder aprova ou recusa; ao entrar, meus outros convites e pedidos são cancelados.

### HU-ACA-04: Sair da equipe · RF26 · ✅

- [ ] Só durante a formação.
- [ ] Se a saída deixar a equipe abaixo do mínimo, preciso confirmar e os colegas são avisados.
- [ ] Nas últimas 24h, a equipe ganha 48h extras uma vez.
- [ ] Líder com colegas precisa transferir antes; líder sozinho desfaz a equipe.

### HU-ACA-05: Transferir ou pedir liderança · RF27, RF28 · 🟡

- [ ] Líder transfere para integrante ativo; vira membro.
- [ ] Integrante pede liderança só se a equipe estiver sem líder e com desafio. 🟡 situação não alcançável pela aplicação ([INC-04](06-inconsistencias.md#inc-04))

### HU-ACA-06: Cadastrar o projeto · RF29, RF30, RF50 · ✅

Como líder, quero escolher desafio, categoria e dados do projeto, para que a equipe fique completa.

- [ ] Só desafios dos cursos dos integrantes ativos; ODS e curso vêm do desafio.
- [ ] Categoria ativa da edição; pode trocar, não pode limpar.
- [ ] Dados exigem desafio; título único na edição, ignorando caixa e espaços.
- [ ] Tudo congela no fim da formação.

### HU-ACA-07: Enviar a entrega da etapa · RF31 · 🟡

Como líder, quero enviar links, arquivos, Canvas ou SWOT e receber comprovante, para garantir a entrega no prazo.

- [ ] Só com equipe ativa e completa e projeto completo.
- [ ] Campos obrigatórios, formatos e tamanhos validados.
- [ ] Cada envio cria nova versão; vale a última dentro do prazo.
- [ ] Comprovante com versão e código de verificação.
- [ ] Com prorrogação, a tela permite enviar. ⚠️ ([INC-03](06-inconsistencias.md#inc-03))

### HU-ACA-08: Ver notas e feedback · RF32 · ✅

- [ ] Nota só aparece quando atinge o mínimo de avaliações; antes, "pendente".
- [ ] Feedback sem o nome do professor.
- [ ] Sem entrega no prazo, nota zero.

### HU-ACA-09: Registrar observação sobre integrante · RF33 · ✅

- [ ] Só o Líder; só sobre integrante da equipe; o conteúdo não é exibido a alunos.

### HU-ACA-10: Abrir chamado cadastral · RF57 · ✅

- [ ] Abro chamado com título e descrição; acompanho o status e a resposta.

## Professor

### HU-PRO-01: Configurar meus cursos · RF36, RF36.1 · ✅

- [ ] No primeiro acesso escolho os cursos; o vínculo vale na hora.
- [ ] Não posso escolher de novo; mudanças só pelo administrador.

### HU-PRO-02: Avaliar entregas · RF37, RF38 · ✅

Como professor, quero avaliar as entregas dos projetos dos meus cursos pela rubrica, para compor a nota da etapa.

- [ ] Vejo só projetos dos cursos com vínculo ativo; filtro "pendentes".
- [ ] Salvo rascunho a qualquer momento; finalizo só depois do prazo da equipe e até o fim da avaliação.
- [ ] Finalizar exige todos os critérios; depois não altero.
- [ ] Equipe desclassificada ou sem entrega válida não é avaliada.

### HU-PRO-03: Decidir pedidos de liderança · RF40 · 🟡

- [ ] Vejo pedidos das equipes dos meus cursos; aprovo ou recuso com justificativa.

### HU-PRO-04: Ler observações sobre integrantes · RF39 · ✅

### HU-PRO-05: Abrir chamado cadastral · RF57 · ⚠️

- [ ] Tenho a mesma tela de chamados do acadêmico. ⚠️ não existe ([INC-10](06-inconsistencias.md#inc-10))

## Avaliador Externo

### HU-AVA-01: Avaliar finalistas · RF41, RF42, RF43 · 🟡

Como avaliador, quero avaliar os finalistas da minha abrangência pelo formulário, para definir o pódio.

- [ ] Só entro se estiver vinculado à edição publicada.
- [ ] Vejo os finalistas da minha abrangência, sem notas internas, com status pendente/avaliado.
- [ ] Salvo e altero até concluir; concluir exige todas as respostas e torna imutável.
- [ ] Após o encerramento, não acesso nem altero. 🟡 ([INC-09](06-inconsistencias.md#inc-09))

## Público

### HU-PUB-01: Conhecer a edição vigente · RF44 · ✅

- [ ] Vejo cronograma com status das fases, ODS, desafios e baixo o edital.

### HU-PUB-02: Ver a vitrine · RF45 · ⚠️

- [ ] Só projetos com título e resumo, após a formação, sem desclassificados. ⚠️ ([INC-07](06-inconsistencias.md#inc-07))
- [ ] Nunca vejo notas, entregas ou observações.

### HU-PUB-03: Ver o acervo e os vencedores · RF46 · ✅

- [ ] Só edições encerradas e homologadas; pódio por categoria sem notas.
