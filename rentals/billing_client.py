import json
import re
from decimal import Decimal
from http.client import HTTPException
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings


class BillingError(Exception):
    pass


def calculation_payload(vehicle_type, minutes, hour):
    payload = {"vehicle_type": vehicle_type, "minutes": minutes}
    if hour is not None:
        payload["hour"] = hour
    return payload


def get_cost(vehicle_type, minutes, hour):
    payload = calculation_payload(vehicle_type, minutes, hour)
    request = Request(
        settings.BILLING_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.BILLING_TIMEOUT) as response:
            body = response.read(4097)
    except (URLError, OSError, HTTPException) as exc:
        raise BillingError("Биллинг недоступен или отклонил запрос.") from exc

    try:
        if len(body) > 4096:
            raise ValueError("Ответ биллинга слишком большой")
        result = json.loads(body)
    except ValueError as exc:
        raise BillingError("Биллинг вернул некорректный JSON.") from exc

    if not isinstance(result, dict) or result.get("currency") != "RUB":
        raise BillingError("Биллинг вернул некорректную валюту.")
    cost = result.get("cost")
    if not isinstance(cost, str) or not re.fullmatch(r"[0-9]{1,12}\.[0-9]{2}", cost):
        raise BillingError("Биллинг вернул некорректную стоимость.")
    return Decimal(cost)
