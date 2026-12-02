# 02. Atores e permissões

Não existe papel de Coordenador de Curso no MVP: coordenadores usam o perfil de Administrador ou de Professor (D-10). **[REQ][DEC]**

## Resumo dos atores

| Ator | Papel na API | Autenticação | Como a conta nasce | Escopo de dados |
|---|---|---|---|---|
| Público | — | Nenhuma | — | Edição publicada (vitrine) e edições encerradas (acervo) |
| Acadêmico (Líder ou Integrante) | `STUDENT` | Microsoft institucional | 1º login Microsoft + autocadastro em `/cadastro` (RF19) | Própria equipe e projeto **na edição publicada** |
| Professor | `TEACHER` | Microsoft institucional | 1º login Microsoft + escolha dos cursos (RF36.1) | Projetos dos cursos com vínculo ativo |
| Avaliador Externo | `EXTERNAL_REVIEWER` (front: `EXTERNAL_EVALUATOR`) | E-mail e senha | Criado pelo Administrador (`POST /api/auth/external-evaluators`) e vinculado à edição | Finalistas da sua abrangência (um curso ou todos) |
| Administrador | `ADMIN` | E-mail e senha, em `/admin/login` | Conta pré-definida (comando ou Django admin) (RN-ADM-01) | Tudo |

O papel do aluno e do professor é atribuído pelo **domínio do e-mail** cadastrado no RF02 (`/api/admin/email-domains`, campo de perfil associado). **[IMP][REQ]**

## Diagrama de casos de uso por ator

```mermaid
flowchart LR
    ADM(["Administrador"])
    ACA(["Acadêmico"])
    LID(["Líder"])
    PRO(["Professor"])
    AVA(["Avaliador Externo"])
    PUB(["Público"])

    LID -->|é um| ACA

    ADM --- a1["Configurar catálogos<br/>RF02 RF03 RF04"]
    ADM --- a2["Preparar e publicar edição<br/>RF05–RF09 RF47–RF49"]
    ADM --- a3["Avaliadores e formulário final<br/>RF11 RF12"]
    ADM --- a4["Desclassificar e ajustar<br/>RF13 RF14"]
    ADM --- a5["Resultado, finalistas, pódio<br/>RF15"]
    ADM --- a6["Cadastros e chamados<br/>RF52–RF56"]
    ADM --- a7["Encerrar edição<br/>RF47"]

    ACA --- b1["Login e autocadastro<br/>RF18 RF19"]
    ACA --- b2["Painel, notas<br/>RF20 RF32"]
    ACA --- b3["Entrar/sair de equipe<br/>RF23 RF24 RF26"]
    ACA --- b4["Pedir liderança<br/>RF28"]
    ACA --- b5["Chamado cadastral<br/>RF57"]
    LID --- c1["Criar equipe e convidar<br/>RF21 RF22 RF25"]
    LID --- c2["Transferir liderança<br/>RF27"]
    LID --- c3["Desafio, categoria, dados<br/>RF29 RF30 RF50"]
    LID --- c4["Entregas<br/>RF31"]
    LID --- c5["Observações<br/>RF33"]

    PRO --- d1["Configurar cursos<br/>RF36 RF36.1"]
    PRO --- d2["Acompanhar e avaliar<br/>RF37 RF38"]
    PRO --- d3["Observações e liderança<br/>RF39 RF40"]

    AVA --- e1["Avaliar finalistas<br/>RF41–RF43"]

    PUB --- f1["Edição, vitrine, acervo<br/>RF44–RF46"]
```

## Menu por ator (front)

Fonte: `src/app/config/navigation.tsx`. **[IMP]**

| Ator | Itens |
|---|---|
| Público | Início, Projetos, Acervo |
| Acadêmico | Início, Equipe, Meu Projeto, Notas, Observações, Projetos, Acervo, Dúvidas |
| Professor | Início, Projetos, Integrantes, Liderança, Acervo. **Sem "Dúvidas"** ([INC-10](06-inconsistencias.md#inc-10)) |
| Avaliador | Início, Projetos, Acervo, Projetos finalistas, Minhas avaliações |
| Administrador | Visão geral: Início, Equipes e projetos, Chamados · Edição: Preparar edição, Edições, Etapas, ODS e desafios, Critérios e rubricas · Pessoas: Usuários, Professores, Cursos e domínios, Avaliadores externos · Resultado: Avaliação final, Resultado |

## Matriz de permissões (o que cada ator pode fazer)

Legenda: ✔ pode · ✖ não pode · L só o Líder · C só professor de curso com vínculo ativo · A só na sua abrangência.

| Ação | Público | Acadêmico | Professor | Avaliador | Admin |
|---|---|---|---|---|---|
| Ver edição vigente, vitrine, acervo | ✔ | ✔ | ✔ | ✔ | ✔ |
| Painel do acadêmico (`/api/me/dashboard`) | ✖ | ✔ | ✖ | ✖ | ✖ |
| Criar equipe, convidar, responder pedidos de entrada | ✖ | L¹ | ✖ | ✖ | ✖ |
| Responder convite, pedir entrada, sair | ✖ | ✔ | ✖ | ✖ | ✖ |
| Transferir liderança | ✖ | L | ✖ | ✖ | Django admin |
| Pedir liderança (equipe sem líder ativo) | ✖ | ✔ | ✖ | ✖ | ✖ |
| Decidir pedido de liderança | ✖ | ✖ | C | ✖ | Django admin |
| Escolher desafio, categoria, dados do projeto | ✖ | L | ✖ | ✖ | ✖ |
| Enviar entrega | ✖ | L | ✖ | ✖ | ✖ |
| Ver comprovante de entrega | ✖ | ✔ (equipe) | ✖ | ✖ | ✔ |
| Ver notas e feedback do projeto | ✖ | ✔ (equipe) | ✖ | ✖ | ✔ |
| Registrar observação sobre integrante | ✖ | L | ✖ | ✖ | ✖ |
| Ler observações sobre integrantes | ✖ | ✖² | C | ✖ | ✔ |
| Avaliar entrega da etapa | ✖ | ✖ | C | ✖ | ✖ |
| Retificar nota de critério | ✖ | ✖ | ✖ | ✖ | ✔ |
| Avaliar finalista | ✖ | ✖ | ✖ | A | ✖ |
| Prorrogar / adiar prazo | ✖ | ✖ | ✖ | ✖ | ✔ |
| Desclassificar equipe | ✖ | ✖ | ✖ | ✖ | ✔ |
| Calcular resultado, finalistas, pódio, homologar | ✖ | ✖ | ✖ | ✖ | ✔ |
| Abrir chamado cadastral | ✖ | ✔ | ✔ (só API³) | ✖ | ✖ |
| Atender chamado | ✖ | ✖ | ✖ | ✖ | ✔ (ativo) |

1. Criar equipe é de qualquer acadêmico sem equipe; quem cria vira Líder.
2. O líder registra, mas não relê o que registrou ([INC-25](06-inconsistencias.md#inc-25)).
3. A API aceita professor; o front não oferece tela ([INC-10](06-inconsistencias.md#inc-10)).

## Dados sigilosos

| Dado | Quem não vê | Fonte |
|---|---|---|
| Nome do professor que avaliou | Acadêmico (vê nota e feedback sem autor, P-44) | **[DEC][IMP]** |
| Observações sobre integrantes | Acadêmicos (inclusive o avaliado) | RN-ACA-46, RN-PRO-09 |
| Notas internas e avaliações acadêmicas | Avaliador externo | RN-AVA-05 |
| Notas e pontuações | Público (vitrine e galeria mostram só colocação) | RN-PUB-06, RN-PUB-09 |

## Acesso depois do encerramento da edição

| Ator | Comportamento | Situação |
|---|---|---|
| Acadêmico | Painel, equipe e notas só existem para a edição `PUBLISHED`; após `CLOSED` só vê o acervo público | **[DEC]** comportamento aceito (DUV-010-1) |
| Avaliador | Login recusado (`reviewer_not_in_current_edition`) | Conforme RN-AVA-11 |
| Professor | Painel lista projetos da edição publicada; sem edição publicada, painel vazio **[INF]** | — |
| Administrador | Consulta tudo; nenhuma escrita (`edition_closed`) | Conforme RN-ADM-33 |
