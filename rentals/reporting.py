import csv

from django.utils import timezone

from rentals.models import RentSession


def write_rentals_csv(output):
    writer = csv.writer(output)
    writer.writerow(
        ["Поездка", "Серийный номер", "Тип", "Начало", "Окончание", "Минуты", "Стоимость, ₽", "Статус"]
    )
    zone = timezone.get_default_timezone()
    rentals = RentSession.objects.select_related("vehicle").order_by("pk")
    for rental in rentals.iterator():
        serial = rental.vehicle.serial_number
        if serial.lstrip().startswith(("=", "+", "-", "@")):
            serial = "'" + serial
        ended_at = (
            timezone.localtime(rental.ended_at, zone).isoformat(timespec="seconds")
            if rental.ended_at is not None
            else ""
        )
        writer.writerow(
            [
                rental.pk,
                serial,
                rental.vehicle.get_vehicle_type_display(),
                timezone.localtime(rental.started_at, zone).isoformat(timespec="seconds"),
                ended_at,
                rental.duration_minutes,
                format(rental.cost, ".2f") if rental.cost is not None else "",
                rental.status,
            ]
        )
