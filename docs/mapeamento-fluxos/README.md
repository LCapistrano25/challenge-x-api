# Desafio X: mapeamento de fluxos de ponta a ponta

Mapeamento da plataforma Desafio X (API Django + front React): atores, fluxos, integração front-back, regras de negócio, estados, rastreabilidade e inconsistências. Serve de base para histórias de usuário, cenários de teste e automação com Cypress.

## Referência congelada

| Fonte | Versão usada |
|---|---|
| `challenge-x-api` | branch `developer`, commit `d48605b` (02/12/2026) |
| `challenge-x-frontend` | branch `developer`, commit `c00364d` (02/12/2026) |
| Documento de Requisitos | revisão 09 (02/12/2026), "Alinhamento às decisões D-01 a D-10" |
| Decisões do repositório | `docs/decisoes-regulamento.md`, `docs/api/api-pendencias.md`, `docs/casos-atipicos.md` |
| Contrato | `docs/api/openapi.yaml` da API (132 operações) |

A homologação não foi consultada. Todo o comportamento descrito vem do código e dos documentos acima.

## Materiais para leitura fora do GitHub

| Arquivo | Uso |
|---|---|
| [`Desafio-X-Mapeamento-de-Fluxos.docx`](Desafio-X-Mapeamento-de-Fluxos.docx) | Documento Word com todo o conteúdo, os diagramas renderizados e sumário (no Word, clique com o botão direito no sumário → Atualizar campo para numerar as páginas) |
| [`excalidraw/`](excalidraw/README.md) | Diagramas editáveis no Excalidraw: arquitetura, fluxos de ponta a ponta, resultado e pódio, estados e atores |

## Hierarquia de fontes (decisão confirmada)

1. **Decisões registradas no repositório da API** (D-01 a D-10, P-xx, A/P/S dos casos atípicos). São as mais recentes e prevalecem.
2. **Documento de Requisitos, revisão 09**, que já incorpora essas decisões.
3. **Código**: é o que o sistema faz. Quando diverge de 1 ou 2, a divergência vira inconsistência.

## Como ler cada afirmação

| Marca | Significado |
|---|---|
| **[REQ]** | Está no Documento de Requisitos (revisão 09) |
| **[IMP]** | Está implementado no código (com caminho do arquivo) |
| **[DEC]** | Decisão confirmada no repositório (código D-xx, P-xx, Ax, Px, Sx) |
| **[INF]** | Inferência minha, não confirmada por fonte |

| Situação | Significado |
|---|---|
| ✅ Implementado | Código atende ao requisito |
| 🟡 Parcial | Atende em parte ou depende de processo externo |
| ⚠️ Divergente | Código faz diferente do requisito |
| ❌ Não implementado | Requisito vigente sem implementação |
| ➖ Fora do escopo | Requisito removido ou adiado por decisão |

Os códigos seguem a revisão 09: `RF01`…`RF57`, `RN-ADM-xx`, `RN-ACA-xx`, `RN-PRO-xx`, `RN-AVA-xx`, `RN-PUB-xx`. Nenhum código foi renumerado aqui.

## Índice

| Documento | Conteúdo |
|---|---|
| [01-visao-geral-e-arquitetura.md](01-visao-geral-e-arquitetura.md) | Contexto, arquitetura do back e do front, camadas, autenticação |
| [02-atores-e-permissoes.md](02-atores-e-permissoes.md) | Atores, autenticação, telas, permissões e o que cada um vê |
| [03-maquinas-de-estado.md](03-maquinas-de-estado.md) | Estados de edição, equipe, convite, projeto, avaliação, nota, resultado e chamado |
| [fluxos/](fluxos/) | Os 11 fluxos de ponta a ponta, com diagramas de sequência |
| [04-integracoes-front-back.md](04-integracoes-front-back.md) | As 132 operações da API e quem as consome no front |
| [05-matriz-rastreabilidade.md](05-matriz-rastreabilidade.md) | RF01 a RF57 → endpoint → tela → situação |
| [06-inconsistencias.md](06-inconsistencias.md) | Divergências e defeitos, com evidência e sugestão |
| [07-decisoes-e-duvidas.md](07-decisoes-e-duvidas.md) | Decisões confirmadas e dúvidas resolvidas |
| [08-historias-de-usuario.md](08-historias-de-usuario.md) | Histórias de usuário por ator, com critérios de aceite |
| [09-cenarios-de-teste.md](09-cenarios-de-teste.md) | Cenários de teste (Gherkin) como base para o Cypress |

### Fluxos

| # | Fluxo | Atores principais |
|---|---|---|
| 01 | [Preparação da edição](fluxos/01-preparacao-da-edicao.md) | Administrador |
| 02 | [Entrada do acadêmico e do professor](fluxos/02-entrada-na-plataforma.md) | Acadêmico, Professor |
| 03 | [Formação de equipes](fluxos/03-formacao-de-equipes.md) | Acadêmico, Sistema |
| 04 | [Cadastro do projeto](fluxos/04-cadastro-do-projeto.md) | Líder |
| 05 | [Entregas das etapas](fluxos/05-entregas.md) | Líder, Administrador |
| 06 | [Avaliação acadêmica](fluxos/06-avaliacao-academica.md) | Professor, Administrador, Sistema |
| 07 | [Gestão de integrantes e liderança](fluxos/07-integrantes-e-lideranca.md) | Líder, Integrante, Professor |
| 08 | [Resultado, finalistas e pódio](fluxos/08-resultado-finalistas-podio.md) | Administrador |
| 09 | [Avaliação externa](fluxos/09-avaliacao-externa.md) | Avaliador Externo |
| 10 | [Divulgação pública](fluxos/10-divulgacao-publica.md) | Público |
| 11 | [Encerramento da edição](fluxos/11-encerramento.md) | Administrador |

Fluxos de apoio (chamados, notificações, cadastros) estão no [fluxo 02](fluxos/02-entrada-na-plataforma.md) e na [matriz](05-matriz-rastreabilidade.md).

## Visão de ponta a ponta

```mermaid
flowchart LR
    F01["01 Preparação<br/>(SETUP → PUBLISHED)"] --> F02["02 Entrada<br/>(login + cadastro)"]
    F02 --> F03["03 Formação<br/>de equipes"]
    F03 --> F04["04 Projeto<br/>(desafio, categoria, dados)"]
    F04 --> F05["05 Entregas<br/>por etapa"]
    F05 --> F06["06 Avaliação<br/>acadêmica"]
    F03 -.-> F07["07 Integrantes<br/>e liderança"]
    F06 --> F08["08 Resultado<br/>e finalistas"]
    F08 --> F09["09 Avaliação<br/>externa"]
    F09 --> F08b["08 Pódio e<br/>homologação"]
    F08b --> F11["11 Encerramento<br/>(CLOSED)"]
    F04 -.-> F10["10 Vitrine<br/>pública"]
    F11 --> F10b["10 Acervo e<br/>galeria"]
```

## Segurança

O documento de acessos da homologação traz uma senha comum em texto. Ela não foi reproduzida em nenhum arquivo desta documentação (ver [INC-20](06-inconsistencias.md#inc-20)).
