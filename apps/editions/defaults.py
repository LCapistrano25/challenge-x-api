"""Cadastro inicial de toda edição nova, copiado do regulamento (Art. 2, 22 e 24).

Os textos não se corrigem aqui: o admin ajusta ou apaga em cada edição.
"""

# Nome e faixa dos níveis do Quadro 1, na ordem dos textos de cada critério.
_LEVELS = (
    "Insatisfatório (0 a 2,5)",
    "Regular (2,6 a 5,0)",
    "Bom (5,1 a 7,4)",
    "Excelente (7,5 a 10)",
)


def _rubric(*texts: str) -> str:
    return "\n".join(
        f"{level}: {text}" for level, text in zip(_LEVELS, texts, strict=True)
    )


_OFF_TOPIC = "Não atendeu à temática proposta."
_PARTIAL = "Elaborou o projeto parcialmente."

DEFAULT_CATEGORIES: tuple[str, ...] = (
    "A) Protótipos e Artefatos",
    "B) Processos, Protocolos, Metodologias e Ferramentas",
)

# (nome, tiebreak_order, rubrica)
DEFAULT_CRITERIA: tuple[tuple[str, int | None, str], ...] = (
    (
        "Observância das regras propostas",
        1,
        _rubric(
            "Não obedeceu às regras.",
            "Apresentou proposta fora das regras (deficiência no padrão).",
            "Atendeu a proposta, porém superficialmente e, incompleta.",
            "Atendeu a proposta de forma adequada, completa.",
        ),
    ),
    (
        "Aplicabilidade do Projeto",
        None,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não resultou em ação aplicável.",
            "O projeto possui aplicação prática.",
        ),
    ),
    (
        "Responsabilidade Social junto à comunidade externa",
        None,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não resultou em atender às necessidades da "
            "comunidade.",
            "O projeto atende às necessidades da comunidade.",
        ),
    ),
    (
        "Clareza e objetividade dos resultados",
        2,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não apresenta clareza e objetividade dos "
            "resultados.",
            "O projeto apresenta clareza e objetividade dos resultados.",
        ),
    ),
    (
        "Potencial de Inovação",
        None,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não apresenta capacidade de contribuir para "
            "inovação de produtos, serviços, processos, negócios ou gestão.",
            "O projeto apresenta capacidade de contribuir para inovação de produtos, "
            "serviços, processos, negócios ou gestão.",
        ),
    ),
    (
        "Criatividade na Solução do Problema",
        None,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não apresenta contribuição criativa por meio do "
            "uso de métodos eficientes e confiáveis para resolver o problema.",
            "O projeto apresenta contribuição criativa por meio do uso de métodos "
            "eficientes e confiáveis para resolver o problema.",
        ),
    ),
    (
        "Potencial técnico-científico",
        None,
        _rubric(
            _OFF_TOPIC,
            _PARTIAL,
            "Elaborou o projeto, mas não atende ao método científico, técnicas e "
            "instrumentos de pesquisa, de maneira coerente e coesa.",
            "O projeto atende ao método científico, técnicas e instrumentos de "
            "pesquisa, de maneira coerente e coesa.",
        ),
    ),
)
