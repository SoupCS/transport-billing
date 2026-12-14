from uuid import uuid4

from django.contrib import messages
from django.db import IntegrityError
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from billing.tariffs import RegularBike, ElectricBike, KickScooter
from rentals.billing_client import BillingError
from rentals.models import RentSession, Transport
from rentals.services import VehicleUnavailable, calculate_rental_cost, finish_rental, start_rental

SESSION_KEY = "rental_customer_id"


def rubles(amount):
    return format(amount.normalize(), "f").replace(".", ",")


TARIFF_LABELS = {
    Transport.Type.SCOOTER: (
        f"{rubles(KickScooter.start_fee)} ₽ за старт",
        f"Затем {rubles(KickScooter.minute_rate)} ₽ за минуту",
    ),
    Transport.Type.BIKE: (
        f"{rubles(RegularBike.block_rate)} ₽ за {RegularBike.block_minutes} минут",
        "Оплачивается каждый начатый блок",
    ),
    Transport.Type.EBIKE: (
        f"{rubles(ElectricBike.day_rate)} ₽/мин днём",
        f"{rubles(ElectricBike.night_rate)} ₽/мин ночью. Ставка по часу окончания",
    ),
}


def elapsed_seconds(rental, at):
    return max(0, int((at - rental.started_at).total_seconds()))


def customer_redirect(section="my-rides"):
    return redirect(f"{reverse('rentals:catalog')}#{section}")


@never_cache
@require_safe
def catalog(request):
    customer_id = request.session.get(SESSION_KEY)
    if customer_id is None:
        customer_id = request.session[SESSION_KEY] = str(uuid4())

    rides = RentSession.objects.filter(customer_id=customer_id).select_related("vehicle")
    fleet = [
        (vehicle, TARIFF_LABELS[vehicle.vehicle_type])
        for vehicle in Transport.objects.filter(is_available=True)
    ]
    active = rides.filter(cost__isnull=True).first()
    elapsed = elapsed_seconds(active, active.ended_at or timezone.now()) if active else 0
    hours, remaining = divmod(elapsed, 3600)
    minutes, seconds = divmod(remaining, 60)
    return render(request, "rentals/catalog.html", {
        "fleet": fleet,
        "active": active,
        "elapsed_seconds": elapsed,
        "elapsed_display": f"{hours:02d}:{minutes:02d}:{seconds:02d}",
        "completed": rides.filter(cost__isnull=False).order_by("-ended_at")[:12],
        "day_start": ElectricBike.day_start,
        "night_start": ElectricBike.night_start,
    })


@require_POST
def start(request, vehicle_id):
    customer_id = request.session.get(SESSION_KEY)
    if customer_id is None:
        return customer_redirect("catalog")
    active = RentSession.objects.filter(customer_id=customer_id, cost__isnull=True)
    if active.exists():
        messages.error(request, "Сначала завершите текущую поездку.")
        return customer_redirect("current-ride")

    try:
        start_rental(vehicle_id, customer_id=customer_id)
    except VehicleUnavailable:
        messages.error(request, "Этот транспорт уже занят. Выберите другой.")
        return customer_redirect("catalog")
    except IntegrityError:
        if not active.exists():
            raise
        messages.error(request, "Сначала завершите текущую поездку.")
    return customer_redirect("current-ride")


@require_POST
def finish(request, rental_id):
    customer_id = request.session.get(SESSION_KEY)
    if customer_id is None:
        return customer_redirect()
    rental = get_object_or_404(RentSession, pk=rental_id, customer_id=customer_id)
    try:
        finish_rental(rental.pk)
    except BillingError:
        messages.error(request, "Время окончания сохранено. Повторите расчёт чуть позже.")
        return customer_redirect("current-ride")
    except ValueError as exc:
        messages.error(request, str(exc))
        return customer_redirect("current-ride")
    return customer_redirect()


@never_cache
@require_safe
def progress(request, rental_id):
    customer_id = request.session.get(SESSION_KEY)
    if customer_id is None:
        raise Http404
    rental = get_object_or_404(
        RentSession.objects.select_related("vehicle"), pk=rental_id, customer_id=customer_id
    )
    if rental.ended_at is not None:
        return JsonResponse({"state": "closed" if rental.cost is not None else "pending"})

    now = timezone.now()
    try:
        cost = calculate_rental_cost(rental, now)
    except BillingError:
        return JsonResponse({"state": "active", "cost": None}, status=503)
    return JsonResponse({"state": "active", "cost": str(cost), "elapsed": elapsed_seconds(rental, now)})
