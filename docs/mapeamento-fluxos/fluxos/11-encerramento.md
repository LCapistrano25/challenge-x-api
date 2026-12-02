# Fluxo 11: Encerramento da edição

| Item | Descrição |
|---|---|
| Objetivo | Encerrar a edição de forma irreversível e liberar o acervo |
| Ator | Administrador |
| Pré-condições | Edição `PUBLISHED`; resultado homologado (recomendado; `close_edition.py` não exige) |
| Pós-condição | Edição `CLOSED`; projetos `COMPLETED`; nenhuma escrita; acervo e galeria públicos |
| Requisitos | RF47 (encerrar), RF17 (adiado) · RN-ADM-08, 30, 33 · RN-ACA-36 · RN-AVA-11 · RN-PUB-08 |

## Sequência

```mermaid
sequenceDiagram
    autonumber
    actor ADM as Administrador
    participant FE as Front (/admin/edicoes/:editionId)
    participant API as API
    participant DB as PostgreSQL

    ADM->>FE: Encerrar edição
    FE->>API: POST /api/admin/editions/{id}/close
    alt não está PUBLISHED
        API-->>FE: 409 edition_not_published / edition_already_closed
    else ok
        API->>DB: status = CLOSED
        API->>DB: projetos (exceto DISQUALIFIED) → COMPLETED
        API-->>FE: 200
    end
    Note over API,DB: A partir daqui: qualquer escrita → edition_closed<br/>avaliador não loga, aluno perde o painel,<br/>acervo e galeria passam a mostrar a edição
```

## Efeitos

| Quem | Efeito | Fonte |
|---|---|---|
| Todos | Nenhum dado da edição muda, nem pelo admin (`edition_closed`); encerramento irreversível | RN-ADM-33, A5 |
| Acadêmico | Painel, equipe e notas deixam de aparecer (só existem para `PUBLISHED`); vê o acervo público | `get_student_dashboard.py` **[IMP]**, DUV-010-1 |
| Avaliador | Login recusado | RN-AVA-11 |
| Professor | Painel só lista edição publicada | `GET /api/teacher/projects` **[IMP]** |
| Público | Edição aparece no acervo e na galeria, se homologada | RN-PUB-08 |
| Comprovantes | Continuam consultáveis | OpenAPI `projectsGetReceipt` |

## Certificados (RF17) ➖

Adiados por D-07: models `CertificateTemplate` e `Certificate` existem, sem rota nem tela. A descrição do `close` ainda cita "exceto emissão de certificados". Este fluxo termina sem certificados.

## Situação dos requisitos

| Req. | Situação | Observação |
|---|---|---|
| RF47 (encerrar) | ✅ | — |
| RF17 | ➖ | Adiado (D-07) |
| RN-ACA-36 | ✅ | Dados preservados; consulta pelo aluno só pelo acervo (decisão DUV-010-1) |
| RN-AVA-11 | 🟡 | Ver [INC-09](../06-inconsistencias.md#inc-09) |

**[IMP]** `apps/editions/use_cases/close_edition.py` não confere se o resultado foi homologado. Uma edição encerrada sem homologação não aparece no acervo (RN-PUB-08) e não há como homologar depois (`edition_closed`). Registrado como [INC-26](../06-inconsistencias.md#inc-26).
