from unittest import TestCase

from billing.app import app


class BillingApiTests(TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_tariffs_and_time_boundaries(self):
        cases = [
            ("scooter", 1, None, "57.00"),
            ("bike", 30, None, "75.00"),
            ("bike", 31, None, "150.00"),
            ("bike", 60, None, "150.00"),
            ("bike", 61, None, "225.00"),
            ("ebike", 12, 6, "84.00"),
            ("ebike", 12, 7, "144.00"),
            ("ebike", 12, 21, "144.00"),
            ("ebike", 12, 22, "84.00"),
        ]
        for vehicle_type, minutes, hour, cost in cases:
            with self.subTest(vehicle_type=vehicle_type, minutes=minutes, hour=hour):
                payload = {"vehicle_type": vehicle_type, "minutes": minutes}
                if hour is not None:
                    payload["hour"] = hour
                response = self.client.post("/api/calculate", json=payload)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json, {"cost": cost, "currency": "RUB"})

    def test_validation(self):
        cases = [
            ({"vehicle_type": []}, "unknown_vehicle_type"),
            ({"vehicle_type": "bus"}, "unknown_vehicle_type"),
            ({"vehicle_type": "bike", "minutes": True}, "invalid_minutes"),
            ({"vehicle_type": "bike", "minutes": 0}, "invalid_minutes"),
            ({"vehicle_type": "bike", "minutes": 1.5}, "invalid_minutes"),
            ({"vehicle_type": "ebike", "minutes": 1}, "invalid_hour"),
            ({"vehicle_type": "ebike", "minutes": 1, "hour": 24}, "invalid_hour"),
            ({"vehicle_type": "bike", "minutes": 1, "hour": None}, "invalid_hour"),
        ]
        for payload, error in cases:
            with self.subTest(payload=payload):
                response = self.client.post("/api/calculate", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json["error"], error)

        response = self.client.post("/api/calculate", data="[", content_type="application/json")
        self.assertEqual((response.status_code, response.json["error"]), (400, "invalid_json"))
        response = self.client.post("/api/calculate", data="ignored")
        self.assertEqual(response.status_code, 415)
        response = self.client.post("/api/calculate", json={"padding": "0" * 4096})
        self.assertEqual(response.status_code, 413)
