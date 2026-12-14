from django.db import transaction
from django.utils import timezone

from rentals.billing_client import BillingError, get_cost
from rentals.models import RentSession, Transport


class VehicleUnavailable(Exception):
    pass


@transaction.atomic
def start_rental(vehicle_id, *, started_at=None, customer_id=None):
    claimed = Transport.objects.filter(pk=vehicle_id, is_available=True).update(is_available=False)
    if not claimed:
        raise VehicleUnavailable("Транспорт уже занят или отсутствует.")
    return RentSession.objects.create(
        vehicle_id=vehicle_id, started_at=started_at or timezone.now(), customer_id=customer_id
    )


def calculate_rental_cost(rental, at):
    hour = timezone.localtime(at, timezone.get_default_timezone()).hour
    return get_cost(rental.vehicle.vehicle_type, rental.duration_at(at), hour)


def finish_rental(rental_id, *, ended_at=None):
    ended_at = ended_at or timezone.now()

    # Фиксируем конец один раз. Сетевой запрос идёт после записи, вне транзакции.
    RentSession.objects.filter(
        pk=rental_id, ended_at__isnull=True, started_at__lte=ended_at
    ).update(ended_at=ended_at)
    rental = RentSession.objects.select_related("vehicle").get(pk=rental_id)
    if rental.cost is not None:
        return rental
    if rental.ended_at is None:
        raise ValueError("Окончание поездки раньше начала.")

    try:
        cost = calculate_rental_cost(rental, rental.ended_at)
    except BillingError:
        rental.refresh_from_db(fields=["cost"])
        if rental.cost is not None:
            return rental
        raise

    with transaction.atomic():
        saved = RentSession.objects.filter(pk=rental_id, cost__isnull=True).update(cost=cost)
        if saved:
            Transport.objects.filter(pk=rental.vehicle_id).update(is_available=True)

    rental.refresh_from_db(fields=["cost"])
    return rental
