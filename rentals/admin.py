from django.contrib import admin, messages

from rentals.billing_client import BillingError
from rentals.models import RentSession, Transport
from rentals.services import VehicleUnavailable, finish_rental, start_rental

admin.site.site_header = "Прокат транспорта"
admin.site.site_title = "Прокат транспорта"
admin.site.index_title = "Управление прокатом"


@admin.register(Transport)
class TransportAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "vehicle_type", "is_available")
    list_filter = ("vehicle_type", "is_available")
    search_fields = ("serial_number",)
    actions = ("start_selected",)

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("vehicle_type", "is_available")
        return ("is_available",)

    def has_start_rental_permission(self, request):
        return self.has_change_permission(request) and request.user.has_perm("rentals.add_rentsession")

    @admin.action(description="Начать поездку", permissions=["start_rental"])
    def start_selected(self, request, queryset):
        for vehicle in queryset:
            try:
                rental = start_rental(vehicle.pk)
            except VehicleUnavailable as exc:
                self.message_user(request, f"{vehicle.serial_number}. {exc}", level=messages.ERROR)
            else:
                self.message_user(request, f"{rental} начата. Транспорт {vehicle.serial_number}.")


@admin.register(RentSession)
class RentSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "vehicle", "started_at", "ended_at", "minutes", "cost", "status")
    list_filter = ("vehicle__vehicle_type", "started_at")
    list_select_related = ("vehicle",)
    search_fields = ("vehicle__serial_number",)
    readonly_fields = ("vehicle", "started_at", "ended_at", "minutes", "cost", "status")
    actions = ("finish_selected",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Минуты")
    def minutes(self, obj):
        return obj.duration_minutes

    @admin.display(description="Статус")
    def status(self, obj):
        return obj.status

    @admin.action(description="Завершить / повторить расчёт", permissions=["change"])
    def finish_selected(self, request, queryset):
        for rental in queryset:
            try:
                completed = finish_rental(rental.pk)
            except BillingError as exc:
                self.message_user(
                    request, f"{rental}. {exc} Повторите расчёт позже.", level=messages.ERROR
                )
            except ValueError as exc:
                self.message_user(request, f"{rental}. {exc}", level=messages.ERROR)
            else:
                self.message_user(request, f"{completed}. Итоговая стоимость {completed.cost} ₽.")
