from abc import ABC, abstractmethod
from decimal import Decimal


class BaseVehicle(ABC):
    requires_hour = False

    @abstractmethod
    def calculate_trip_cost(self, minutes: int, hour: int | None = None) -> Decimal:
        """Возвращает стоимость поездки в рублях."""


class KickScooter(BaseVehicle):
    start_fee = Decimal("49.00")
    minute_rate = Decimal("8.00")

    def calculate_trip_cost(self, minutes: int, hour: int | None = None) -> Decimal:
        return self.start_fee + self.minute_rate * minutes


class RegularBike(BaseVehicle):
    block_minutes = 30
    block_rate = Decimal("75.00")

    def calculate_trip_cost(self, minutes: int, hour: int | None = None) -> Decimal:
        blocks = (minutes + self.block_minutes - 1) // self.block_minutes
        return self.block_rate * blocks


class ElectricBike(BaseVehicle):
    requires_hour = True
    day_start = 7
    night_start = 22
    day_rate = Decimal("12.00")
    night_rate = Decimal("7.00")

    def calculate_trip_cost(self, minutes: int, hour: int | None = None) -> Decimal:
        if hour is None:
            raise ValueError("Для электровелосипеда нужен час окончания поездки")
        rate = self.day_rate if self.day_start <= hour < self.night_start else self.night_rate
        return rate * minutes


TARIFFS = {
    "scooter": KickScooter,
    "bike": RegularBike,
    "ebike": ElectricBike,
}
