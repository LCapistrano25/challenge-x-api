from django.db import migrations

# Demais ODS da Agenda 2030, para as 17 virem sem cadastro manual.
# Texto do portal ONU Brasil (https://brasil.un.org/pt-br/sdgs).
SDGS = [
    (
        4,
        "Educação de Qualidade",
        "Assegurar a educação inclusiva e equitativa e de qualidade, e promover "
        "oportunidades de aprendizagem ao longo da vida para todas e todos.",
    ),
    (
        5,
        "Igualdade de Gênero",
        "Alcançar a igualdade de gênero e empoderar todas as mulheres e meninas.",
    ),
    (
        6,
        "Água Potável e Saneamento",
        "Assegurar a disponibilidade e gestão sustentável da água e saneamento "
        "para todas e todos.",
    ),
    (
        7,
        "Energia Limpa e Acessível",
        "Assegurar o acesso confiável, sustentável, moderno e a preço acessível "
        "à energia para todas e todos.",
    ),
    (
        8,
        "Trabalho Decente e Crescimento Econômico",
        "Promover o crescimento econômico sustentado, inclusivo e sustentável, "
        "emprego pleno e produtivo e trabalho decente para todas e todos.",
    ),
    (
        10,
        "Redução das Desigualdades",
        "Reduzir a desigualdade dentro dos países e entre eles.",
    ),
    (
        11,
        "Cidades e Comunidades Sustentáveis",
        "Tornar as cidades e os assentamentos humanos inclusivos, seguros, "
        "resilientes e sustentáveis.",
    ),
    (
        12,
        "Consumo e Produção Responsáveis",
        "Assegurar padrões de produção e de consumo sustentáveis.",
    ),
    (
        13,
        "Ação Contra a Mudança Global do Clima",
        "Tomar medidas urgentes para combater a mudança climática e seus impactos.",
    ),
    (
        14,
        "Vida na Água",
        "Conservação e uso sustentável dos oceanos, dos mares e dos recursos "
        "marinhos para o desenvolvimento sustentável.",
    ),
    (
        15,
        "Vida Terrestre",
        "Proteger, recuperar e promover o uso sustentável dos ecossistemas "
        "terrestres, gerir de forma sustentável as florestas, combater a "
        "desertificação, deter e reverter a degradação da terra e deter a perda "
        "de biodiversidade.",
    ),
    (
        17,
        "Parcerias e Meios de Implementação",
        "Fortalecer os meios de implementação e revitalizar a parceria global "
        "para o desenvolvimento sustentável.",
    ),
]


def seed(apps, schema_editor):
    Sdg = apps.get_model("core", "Sdg")
    for number, title, description in SDGS:
        Sdg.objects.get_or_create(
            number=number, defaults={"title": title, "description": description}
        )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_sdg_title_length"),
    ]

    operations = [
        # A reversão não apaga nada: as ODS podem já estar em uso ou editadas.
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
