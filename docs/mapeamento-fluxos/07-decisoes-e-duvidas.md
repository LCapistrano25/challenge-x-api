# 07. Decisões e dúvidas

## Decisões confirmadas do repositório da API **[DEC]**

Fonte: `docs/decisoes-regulamento.md`, `docs/api/api-pendencias.md`, `docs/casos-atipicos.md`. A revisão 09 do Documento de Requisitos foi alinhada a elas.

| Código | Decisão | Onde aparece |
|---|---|---|
| D-01 | Finalistas: 3 por curso. Pódio único: 1º a 3º por categoria na edição inteira | [Fluxo 08](fluxos/08-resultado-finalistas-podio.md) |
| D-02 | Critério vale 10 por padrão e funciona como peso; nota proporcional; média entre professores | [Fluxo 06](fluxos/06-avaliacao-academica.md) |
| D-03 | Uma ODS principal por desafio | [Fluxo 01](fluxos/01-preparacao-da-edicao.md) |
| D-04 | Sistema não calcula pontos do aluno na disciplina | [Fluxo 08](fluxos/08-resultado-finalistas-podio.md) |
| D-05 | Desclassificação marca equipe e projeto; exclusão de integrante por terceiros fora do MVP | [Fluxo 07](fluxos/07-integrantes-e-lideranca.md) |
| D-06 | Categoria obrigatória para o projeto completo | [Fluxo 04](fluxos/04-cadastro-do-projeto.md) |
| D-07 | Certificados adiados | [Fluxo 11](fluxos/11-encerramento.md) |
| D-09 | Notificação no painel; e-mail real a definir; carga oficial de desafios no backlog | [Fluxo 02](fluxos/02-entrada-na-plataforma.md) |
| D-10 | Sem papel de Coordenador | [02](02-atores-e-permissoes.md) |
| P-04 | Professor escolhe os cursos uma vez; vínculo ativo na hora | [Fluxo 02](fluxos/02-entrada-na-plataforma.md) |
| P-19 | Prazo de avaliação próprio (`evaluation_ends_at`) | [Fluxo 06](fluxos/06-avaliacao-academica.md) |
| P-24 | Ex-líder continua membro ativo | [Fluxo 07](fluxos/07-integrantes-e-lideranca.md) |
| P-25 | Desafio invalidado se o curso fica sem representante | [Fluxo 04](fluxos/04-cadastro-do-projeto.md) |
| P-29, P-30 | Fluxo do resultado: calcular → finalistas → avaliação externa → pódio → homologar | [Fluxo 08](fluxos/08-resultado-finalistas-podio.md) |
| P-41 | Edição vigente = a única `PUBLISHED` | todos |
| P-44 | Feedback ao aluno sem nome do professor | [Fluxo 06](fluxos/06-avaliacao-academica.md) |
| A1, A2 | Adiamento geral (antes de vencer) e prorrogação por equipe | [Fluxo 05](fluxos/05-entregas.md) |
| A3, P7 | Avaliação finalizada imutável; sem reabertura | [Fluxo 06](fluxos/06-avaliacao-academica.md) |
| A5, A6 | Encerramento irreversível; reverter desclassificação e trocar líder só no Django admin | [Fluxo 11](fluxos/11-encerramento.md) |
| S1 | Janela de 48h na formação | [Fluxo 07](fluxos/07-integrantes-e-lideranca.md) |
| S9 | Pendentes cancelados no fim da formação | [Fluxo 03](fluxos/03-formacao-de-equipes.md) |

## Dúvidas da análise e como foram resolvidas

| DUV | Assunto | Resolução | Fonte |
|---|---|---|---|
| 001 | Hierarquia de fontes | Decisões do repositório prevalecem (mais recentes) | Usuário |
| 002 | Fórmula da nota | D-02 | Repositório + revisão 09 |
| 003 | Finalistas, pódio, homologação | D-01, P-29, P-30, #230 | Repositório + revisão 09 |
| 004 | RF02, RF10, RF16 | RF02 vale; RF10 fora (só atualização via RF54); RF16 fora, auditoria = históricos próprios | Revisão 09 |
| 005 | Agendamento dos comandos | Registrado como risco ([INC-02](06-inconsistencias.md#inc-02)) | Usuário (recomendada) |
| 006 | Convites obrigatórios na criação | Regra oficial | Revisão 09 |
| 007-1 | Líder desativado | Limitação conhecida, resolvida pelo Django admin (S2) | Usuário (recomendada) |
| 007-2 | Pedir liderança exige desafio | Regra oficial | Revisão 09 |
| 008 | Vínculo professor–curso | P-04 | Revisão 09 |
| 009 | Alteração de avaliação | Finalizada imutável | Revisão 09 |
| 010-1 | Aluno após encerramento | Só acervo público | Usuário (recomendada) |
| 010-2 | Avaliador após encerramento | Não acessa | Revisão 09 (RN-AVA-11) |
| 010-3 | RF35 | É o `/acervo` público | Usuário (recomendada) |
| 011, 012 | Pontos do aluno; certificados | Fora do escopo; adiados | Revisão 09 |
| 013 | Vitrine | Esperar fim da formação + título e resumo → código diverge ([INC-07](06-inconsistencias.md#inc-07)) | Revisão 09 |
| 014 | Django admin | Canal administrativo secundário | Repositório |
| 015 | Janela de 48h | Regra oficial | Revisão 09 |
| 016 | Situação da equipe | Inconsistência leve do documento ([INC-16](06-inconsistencias.md#inc-16)) | Usuário (recomendada) |
| 017 | Chamados do professor | Lacuna de front ([INC-10](06-inconsistencias.md#inc-10)) | Revisão 09 (RF57) |
| 018 | Homologar com externa pendente | Aceito | Revisão 09 |
| 019 | Pré-carga | Regra vale; implementação pendente ([INC-05](06-inconsistencias.md#inc-05)) | Revisão 09 + #130 |
| 020 | Etapas nos exemplos | Edição 2026/2 da homologação: Formação → Ideação (3) → Protótipo (4) → Pitch (3) → Apresentação final | Usuário (recomendada) |
| 021 | Referência | Congelada em `d48605b` / `c00364d`; homologação não consultada | Usuário (recomendada) |
| 022 | Citação | Códigos da revisão 09 | Revisão 09 |
| 023 | UC01 | Virou UC00 (página real) | Revisão 09 |
| 024 | Recuperação de acesso | Fora do escopo | Usuário (recomendada) |
| 025 | Entrega | Pasta `docs/mapeamento-fluxos/` com histórias e cenários de teste | Usuário (recomendada) |

## Dúvidas que continuam abertas

Nenhuma que bloqueie esta documentação. Pontos que pedem decisão do time de produto, sem impedir o uso deste material:

1. **RN-ADM-29**: "a desclassificação ocorre no início da edição" é restrição ou exemplo? ([INC-24](06-inconsistencias.md#inc-24))
2. **Encerrar sem homologar** deve ser bloqueado? ([INC-26](06-inconsistencias.md#inc-26))
3. **Onde e com que frequência** rodam `classify_team_status` e `apply_zero_scores` em produção? ([INC-02](06-inconsistencias.md#inc-02))
