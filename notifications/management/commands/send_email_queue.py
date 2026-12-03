# Worker: sends pending e-mails from the queue, started by cron or a systemd timer.
from django.core.management.base import BaseCommand

from notifications.services import send_queued_emails


class Command(BaseCommand):
    help = "Надсилає листи з черги (статус pending)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=100,
            help="Скільки листів надіслати за один запуск (за замовчуванням 100).",
        )

    def handle(self, *args, **options):
        sent, failed = send_queued_emails(limit=options["limit"])
        self.stdout.write(f"Надіслано: {sent}, не вдалося: {failed}.")
