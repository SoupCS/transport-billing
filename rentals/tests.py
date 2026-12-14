from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from rentals.billing_client import BillingError
from rentals.models import RentSession, Transport
from rentals.services import VehicleUnavailable, finish_rental, start_rental


@override_settings(TIME_ZONE="Asia/Novosibirsk")
class RentalTests(TestCase):
    def setUp(self):
        self.vehicle = Transport.objects.create(serial_number="EB01", vehicle_type=Transport.Type.EBIKE)
        self.start = datetime(2026, 1, 15, 14, 59, tzinfo=timezone.utc)

    def test_network_retry_preserves_end_time_and_old_repeat_keeps_new_rental_busy(self):
        rental = start_rental(self.vehicle.pk, started_at=self.start)
        with self.assertRaises(VehicleUnavailable):
            start_rental(self.vehicle.pk)

        end = self.start + timedelta(minutes=1, microseconds=1)
        with patch("rentals.services.get_cost", side_effect=BillingError):
            with self.assertRaises(BillingError):
                finish_rental(rental.pk, ended_at=end)
        rental.refresh_from_db()
        self.vehicle.refresh_from_db()
        self.assertEqual(rental.ended_at, end)
        self.assertIsNone(rental.cost)
        self.assertFalse(self.vehicle.is_available)

        with patch("rentals.services.get_cost", return_value=Decimal("14.00")) as billing:
            completed = finish_rental(rental.pk, ended_at=end + timedelta(hours=12))
        billing.assert_called_once_with("ebike", 2, 22)
        self.assertEqual((completed.ended_at, completed.cost), (end, Decimal("14.00")))
        self.vehicle.refresh_from_db()
        self.assertTrue(self.vehicle.is_available)

        start_rental(self.vehicle.pk)
        with patch("rentals.services.get_cost") as billing:
            self.assertEqual(finish_rental(rental.pk).cost, Decimal("14.00"))
        billing.assert_not_called()
        self.vehicle.refresh_from_db()
        self.assertFalse(self.vehicle.is_available)

    def test_end_before_start_is_rejected(self):
        rental = start_rental(self.vehicle.pk, started_at=self.start)
        with patch("rentals.services.get_cost") as billing:
            with self.assertRaises(ValueError):
                finish_rental(rental.pk, ended_at=self.start - timedelta(seconds=1))
        billing.assert_not_called()
        rental.refresh_from_db()
        self.assertIsNone(rental.ended_at)

    def test_admin_start_and_finish_actions(self):
        user = get_user_model().objects.create_superuser(username="operator")
        self.client.force_login(user)
        self.client.post(
            reverse("admin:rentals_transport_changelist"),
            {"action": "start_selected", "_selected_action": self.vehicle.pk, "index": 0},
        )
        rental = RentSession.objects.get(vehicle=self.vehicle)
        self.vehicle.refresh_from_db()
        self.assertFalse(self.vehicle.is_available)

        with patch("rentals.services.get_cost", return_value=Decimal("7.00")):
            response = self.client.post(
                reverse("admin:rentals_rentsession_changelist"),
                {"action": "finish_selected", "_selected_action": rental.pk, "index": 0},
                follow=True,
            )
        self.assertContains(response, "Итоговая стоимость 7.00 ₽")
        rental.refresh_from_db()
        self.vehicle.refresh_from_db()
        self.assertEqual(rental.cost, Decimal("7.00"))
        self.assertTrue(self.vehicle.is_available)


class CustomerRentalTests(TestCase):
    def test_catalog_start_finish_and_session_isolation(self):
        first = Transport.objects.create(serial_number="SC01", vehicle_type=Transport.Type.SCOOTER)
        second = Transport.objects.create(serial_number="BK01", vehicle_type=Transport.Type.BIKE)
        catalog = reverse("rentals:catalog")
        self.assertContains(self.client.get(catalog), "49 ₽ за старт")

        start = reverse("rentals:customer_start", args=[first.pk])
        self.assertRedirects(self.client.post(start), f"{catalog}#current-ride")
        rental = RentSession.objects.get(vehicle=first)
        finish = reverse("rentals:customer_finish", args=[rental.pk])
        self.assertContains(self.client.get(catalog), "Завершить поездку")
        self.client.post(reverse("rentals:customer_start", args=[second.pk]))
        self.assertFalse(RentSession.objects.filter(vehicle=second).exists())

        other = Client()
        self.assertNotContains(other.get(catalog), "SC01")
        self.assertEqual(other.post(finish).status_code, 404)
        progress = reverse("rentals:customer_progress", args=[rental.pk])
        self.assertEqual(other.get(progress).status_code, 404)

        later = rental.started_at + timedelta(minutes=1, seconds=5)
        with patch("rentals.customer.timezone.now", return_value=later):
            with patch("rentals.services.get_cost", return_value=Decimal("65.00")) as billing:
                response = self.client.get(progress)
        self.assertEqual(response.json(), {"state": "active", "cost": "65.00", "elapsed": 65})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(billing.call_args.args[:2], ("scooter", 2))
        rental.refresh_from_db()
        self.assertIsNone(rental.ended_at)
        self.assertIsNone(rental.cost)

        with patch("rentals.services.get_cost", side_effect=BillingError):
            self.assertRedirects(self.client.post(finish), f"{catalog}#current-ride")
        rental.refresh_from_db()
        end = rental.ended_at
        self.assertIsNotNone(end)
        self.assertContains(self.client.get(catalog), "Повторить расчёт")
        self.assertEqual(self.client.get(progress).json(), {"state": "pending"})

        with patch("rentals.services.get_cost", return_value=Decimal("57.00")):
            self.assertRedirects(self.client.post(finish), f"{catalog}#my-rides")
        rental.refresh_from_db()
        self.assertEqual(rental.ended_at, end)
        self.assertEqual(rental.cost, Decimal("57.00"))
        self.assertEqual(self.client.get(progress).json(), {"state": "closed"})
        self.assertContains(self.client.get(catalog), "57,00 ₽")
        self.assertNotContains(other.get(catalog), "57,00 ₽")
