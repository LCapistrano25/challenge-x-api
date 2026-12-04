# Fluxo 10: Divulgação pública

| Item | Descrição |
|---|---|
| Objetivo | Expor a edição vigente, a vitrine de projetos, o acervo de edições encerradas e a galeria de vencedores |
| Ator | Público (sem login); qualquer usuário logado também acessa |
| Requisitos | RF34, RF35, RF44, RF45, RF46 · RN-PUB-01 a 09 · RN-ACA-47, 48 |

## Sequência

```mermaid
sequenceDiagram
    autonumber
    actor V as Visitante
    participant FE as Front (área pública)
    participant API as API

    V->>FE: /
    FE->>API: GET /api/public/editions/current
    API-->>FE: edição PUBLISHED: cronograma (phase_status), ODS, desafios, regulation_url
    V->>FE: baixar edital
    FE->>API: GET /api/public/editions/{id}/regulation/{token}
    V->>FE: /projetos
    FE->>API: GET /api/public/projects (filtros)
    FE->>API: GET /api/courses
    V->>FE: /projetos/:projectId
    FE->>API: GET /api/public/projects/{pid}
    V->>FE: /acervo
    FE->>API: GET /api/public/editions
    API-->>FE: edições CLOSED
    FE->>API: GET /api/public/editions/{id}/winners
    API-->>FE: pódio por categoria (só CLOSED e homologadas, sem notas)
```

## Regras

| Regra | Fonte |
|---|---|
| Acesso livre, somente leitura | RN-PUB-01 |
| Página inicial só com edição `PUBLISHED`; `phase_status` calculado pelas datas | RN-PUB-02, RN-PUB-04 |
| Edital: só edição `PUBLISHED` ou `CLOSED`, pela URL com token | RN-PUB-03, P-43 |
| Nunca expõe entregas, notas, feedbacks ou observações | RN-PUB-06 |
| Desclassificado não aparece (detalhe → 404) | RN-ADM-29 |
| **Vitrine da edição atual: só projetos com título e resumo, de equipes não desclassificadas, depois do fim da formação** | RN-PUB-07 rev. 09 |
| Acervo: só edições `CLOSED` com resultado homologado | RN-PUB-08 |
| Galeria: 1º a 3º por categoria na edição inteira, sem notas | RN-PUB-09, D-01 |
| Notícias e canal de dúvidas públicos não estão modelados | P-35 |

## Diferença entre requisito e código na vitrine

```mermaid
flowchart LR
    subgraph REQ["RN-PUB-07 (revisão 09)"]
        R1["fim da formação"] --> R2["título e resumo"] --> R3["equipe não desclassificada"]
    end
    subgraph IMP["public/selectors.py (código)"]
        I1["projeto com desafio"] --> I3["equipe não desclassificada"]
    end
```

O código exibe o projeto assim que ele tem desafio, mesmo sem título e durante a formação ([INC-07](../06-inconsistencias.md#inc-07)).

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF44 | ✅ | Notícias e canal de dúvidas fora do modelo (P-35); a revisão 09 já os retirou do texto |
| RF45 | ⚠️ | Regra de visibilidade diverge ([INC-07](../06-inconsistencias.md#inc-07)) |
| RF46 | ✅ | — |
| RF34 | ✅ | Atendido pela vitrine pública `/projetos` |
| RF35 | ✅ | Atendido pelo acervo público `/acervo` (DUV-010-3) |
| Termos e privacidade | ❌ | Rotas `/termos` e `/privacidade` são placeholder ([INC-18](../06-inconsistencias.md#inc-18)) |
