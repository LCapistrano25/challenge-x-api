from django.core.management.base import BaseCommand

from apps.notifications.use_cases.send_reminders import send_reminders


class Command(BaseCommand):
    help = (
        "Cria os lembretes de prazo e de pendência no sistema. Agendar de hora em "
        "hora; repetir não repete nenhum aviso."
    )

    def handle(self, *args, **options):
        self.stdout.write(f"Lembretes criados: {send_reminders()}.")
