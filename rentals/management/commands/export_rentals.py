from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from rentals.reporting import write_rentals_csv


class Command(BaseCommand):
    help = "Выгружает список поездок в новый CSV-файл."

    def add_arguments(self, parser):
        parser.add_argument("output", type=Path, help="Путь к новому CSV-файлу")

    def handle(self, *args, **options):
        path = options["output"]
        try:
            with path.open("x", encoding="utf-8-sig", newline="") as output:
                write_rentals_csv(output)
        except OSError as exc:
            raise CommandError(f"Не удалось записать {path}. {exc}") from exc
        self.stdout.write(f"Поездки выгружены в {path}.")
