from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from rentals.billing_client import BillingError
from rentals.demo import run_demo_rentals


class Command(BaseCommand):
    help = "Создаёт три единицы транспорта и рассчитывает четыре демонстрационные поездки во Flask."

    def handle(self, *args, **options):
        try:
            for rental in run_demo_rentals():
                end = timezone.localtime(rental.ended_at, timezone.get_default_timezone())
                self.stdout.write(
                    f"{rental} · {rental.vehicle.get_vehicle_type_display()} · "
                    f"{end:%H:%M} · {rental.duration_minutes} мин · {rental.cost:.2f} ₽"
                )
        except BillingError as exc:
            raise CommandError(f"{exc} Повторите расчёт в меню или админке.") from exc
