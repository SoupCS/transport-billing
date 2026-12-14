from datetime import timedelta

from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class Transport(models.Model):
    class Type(models.TextChoices):
        SCOOTER = "scooter", "Электросамокат"
        BIKE = "bike", "Велосипед"
        EBIKE = "ebike", "Электровелосипед"

    serial_number = models.CharField("Серийный номер", max_length=64, unique=True)
    vehicle_type = models.CharField("Тип", max_length=16, choices=Type.choices)
    is_available = models.BooleanField("Доступен", default=True, editable=False)

    class Meta:
        verbose_name = "единица транспорта"
        verbose_name_plural = "транспорт"
        ordering = ("serial_number",)

    def __str__(self):
        return f"{self.serial_number} · {self.get_vehicle_type_display()}"


class RentSession(models.Model):
    vehicle = models.ForeignKey(
        Transport, verbose_name="Транспорт", on_delete=models.PROTECT, related_name="rentals"
    )
    customer_id = models.UUIDField(null=True, editable=False, db_index=True)
    started_at = models.DateTimeField("Начало", default=timezone.now)
    ended_at = models.DateTimeField("Окончание", null=True, blank=True)
    cost = models.DecimalField("Стоимость, ₽", max_digits=14, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "поездка"
        verbose_name_plural = "поездки"
        ordering = ("-started_at", "-pk")
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle"], condition=Q(cost__isnull=True), name="one_open_rental_per_vehicle"
            ),
            models.UniqueConstraint(
                fields=["customer_id"],
                condition=Q(cost__isnull=True, customer_id__isnull=False),
                name="one_open_rental_per_customer",
            ),
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("started_at")),
                name="rental_end_at_or_after_start",
            ),
            models.CheckConstraint(
                condition=Q(cost__isnull=True) | Q(cost__gte=0, ended_at__isnull=False),
                name="rental_cost_requires_end",
            ),
        ]

    @property
    def duration_minutes(self):
        if self.ended_at is None:
            return None
        return self.duration_at(self.ended_at)

    def duration_at(self, at):
        elapsed = at - self.started_at
        whole_minutes, remainder = divmod(elapsed, timedelta(minutes=1))
        return max(1, whole_minutes + bool(remainder))

    @property
    def status(self):
        if self.cost is not None:
            return "Закрыта"
        if self.ended_at is not None:
            return "Ожидает расчёта"
        return "В пути"

    def __str__(self):
        return f"Поездка №{self.pk}"
