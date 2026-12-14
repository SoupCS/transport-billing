from datetime import datetime, timedelta
from uuid import uuid4

from django.utils import timezone

from rentals.billing_client import BillingError
from rentals.models import Transport
from rentals.services import finish_rental, start_rental

BIKE_DEMO_MINUTES = 31
BIKE_DEMO_END_HOUR = 13


def run_demo_rentals():
    suffix = uuid4().hex[:8].upper()
    vehicles = {
        kind: Transport.objects.create(serial_number=f"DEMO-{kind.upper()}-{suffix}", vehicle_type=kind)
        for kind in Transport.Type.values
    }
    local_zone = timezone.get_default_timezone()
    rides = [
        (Transport.Type.SCOOTER, 12, timedelta(seconds=35)),
        (Transport.Type.BIKE, BIKE_DEMO_END_HOUR, timedelta(minutes=BIKE_DEMO_MINUTES)),
        (Transport.Type.EBIKE, 14, timedelta(minutes=12)),
        (Transport.Type.EBIKE, 23, timedelta(minutes=12)),
    ]
    for kind, hour, duration in rides:
        end = datetime(2026, 1, 15, hour, 0, tzinfo=local_zone)
        rental = start_rental(vehicles[kind].pk, started_at=end - duration)
        try:
            completed = finish_rental(rental.pk, ended_at=end)
        except BillingError as exc:
            raise BillingError(f"{rental}. {exc}") from exc
        yield completed
