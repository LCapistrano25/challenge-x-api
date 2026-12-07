from django.core.management.base import BaseCommand

from apps.editions.enums import EditionStatus
from apps.editions.models import Edition
from apps.evaluations.selectors import list_assignment_rows
from apps.evaluations.use_cases.draw_evaluators import draw_evaluators


class Command(BaseCommand):
    help = (
        "Sorteia os avaliadores dos projetos depois do fim da formação (RF37). "
        "Agendar de hora em hora; repetir não muda nada."
    )

    def handle(self, *args, **options):
        created = 0
        for edition in Edition.objects.filter(status=EditionStatus.PUBLISHED):
            created += draw_evaluators(edition=edition)
            for row in list_assignment_rows(edition):
                if row["missing"]:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Projeto {row['project'].pk} ({row['title']}): faltam "
                            f"{row['missing']} avaliador(es) de {row['course'].name}."
                        )
                    )
        self.stdout.write(f"Avaliadores sorteados: {created}.")
