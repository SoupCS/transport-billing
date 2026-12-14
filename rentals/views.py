import json

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe

from rentals.billing_client import BillingError, calculation_payload, get_cost
from rentals.demo import BIKE_DEMO_END_HOUR, BIKE_DEMO_MINUTES, run_demo_rentals
from rentals.forms import QuoteForm, VehicleForm
from rentals.models import RentSession, Transport
from rentals.reporting import write_rentals_csv
from rentals.services import VehicleUnavailable, finish_rental, start_rental

VIEW_PERMISSIONS = ("rentals.view_transport", "rentals.view_rentsession")
START_PERMISSIONS = ("rentals.change_transport", "rentals.add_rentsession")
DEMO_PERMISSIONS = (*START_PERMISSIONS, "rentals.add_transport", "rentals.change_rentsession")


def operator_view(view):
    authorise = permission_required(VIEW_PERMISSIONS, raise_exception=True)
    return staff_member_required(authorise(view), login_url="admin:login")


def redirect_to_section(section):
    return redirect(f"{reverse('rentals:dashboard')}#{section}")


def render_dashboard(request, *, vehicle_form=None, quote_form=None, quote=None, status=200):
    vehicles = list(Transport.objects.all())
    rentals = RentSession.objects.select_related("vehicle")
    open_rentals = list(rentals.filter(cost__isnull=True))
    recent_rentals = rentals.filter(cost__isnull=False).order_by("-pk")[:12]
    pending_count = sum(rental.ended_at is not None for rental in open_rentals)
    notices = {"transport": [], "trips": [], "general": []}
    for message in messages.get_messages(request):
        notices.get(message.extra_tags, notices["general"]).append(message)

    return render(
        request,
        "rentals/dashboard.html",
        {
            "vehicles": vehicles,
            "available_count": sum(vehicle.is_available for vehicle in vehicles),
            "rentals": [*open_rentals, *recent_rentals],
            "active_count": len(open_rentals) - pending_count,
            "pending_count": pending_count,
            "notices": notices,
            "vehicle_form": vehicle_form if vehicle_form is not None else VehicleForm(prefix="vehicle"),
            "quote_form": quote_form if quote_form is not None else QuoteForm(
                prefix="quote",
                initial={
                    "vehicle_type": Transport.Type.BIKE,
                    "minutes": BIKE_DEMO_MINUTES,
                    "hour": BIKE_DEMO_END_HOUR,
                },
            ),
            "quote": quote,
            "time_zone": settings.TIME_ZONE,
        },
        status=status,
    )


@operator_view
@require_safe
def dashboard(request):
    return render_dashboard(request)


@operator_view
@permission_required("rentals.add_transport", raise_exception=True)
@require_POST
def add_vehicle(request):
    form = VehicleForm(request.POST, prefix="vehicle")
    if not form.is_valid():
        return render_dashboard(request, vehicle_form=form, status=400)

    try:
        with transaction.atomic():
            vehicle = form.save()
    except IntegrityError:
        form.add_error("serial_number", "Этот серийный номер уже используется.")
        return render_dashboard(request, vehicle_form=form, status=400)

    messages.success(request, f"Транспорт {vehicle.serial_number} добавлен.", extra_tags="transport")
    return redirect_to_section("transport")


@operator_view
@permission_required(START_PERMISSIONS, raise_exception=True)
@require_POST
def start(request, vehicle_id):
    try:
        rental = start_rental(vehicle_id)
    except VehicleUnavailable as exc:
        messages.error(request, str(exc), extra_tags="transport")
        return redirect_to_section("transport")
    messages.success(request, f"{rental} начата.", extra_tags="trips")
    return redirect_to_section(f"trip-{rental.pk}")


@operator_view
@permission_required("rentals.change_rentsession", raise_exception=True)
@require_POST
def finish(request, rental_id):
    try:
        rental = finish_rental(rental_id)
    except RentSession.DoesNotExist as exc:
        raise Http404("Поездка отсутствует.") from exc
    except BillingError:
        messages.error(
            request,
            "Сервис расчёта не вернул сумму. Время окончания сохранено. "
            "Нажмите «Повторить расчёт», когда сервис снова будет доступен.",
            extra_tags="trips",
        )
    except ValueError as exc:
        messages.error(request, str(exc), extra_tags="trips")
    else:
        messages.success(request, f"{rental} закрыта.", extra_tags="trips")
    return redirect_to_section(f"trip-{rental_id}")


@operator_view
@permission_required(DEMO_PERMISSIONS, raise_exception=True)
@require_POST
def run_demo(request):
    try:
        list(run_demo_rentals())
    except BillingError:
        messages.error(
            request,
            "Демонстрация остановилась. Когда сервис расчёта снова заработает, "
            "нажмите «Повторить расчёт» у поездки, которая ожидает суммы.",
            extra_tags="trips",
        )
    else:
        messages.success(request, "Четыре контрольные поездки добавлены в журнал.", extra_tags="trips")
    return redirect_to_section("trips")


@operator_view
@require_POST
def calculate_quote(request):
    form = QuoteForm(request.POST, prefix="quote")
    if not form.is_valid():
        return render_dashboard(request, quote_form=form, status=400)

    values = form.cleaned_data
    try:
        cost = get_cost(**values)
    except BillingError:
        form.add_error(None, "Сервис расчёта не вернул стоимость. Попробуйте ещё раз позже.")
        return render_dashboard(request, quote_form=form, status=502)

    quote = {
        "cost": cost,
        "request": json.dumps(calculation_payload(**values), indent=2),
        "response": json.dumps({"cost": format(cost, ".2f"), "currency": "RUB"}, indent=2),
    }
    return render_dashboard(request, quote_form=form, quote=quote)


@operator_view
@require_safe
def export_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="rentals.csv"'
    response.write("\ufeff")
    write_rentals_csv(response)
    return response
