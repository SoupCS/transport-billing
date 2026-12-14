from flask import Flask, jsonify, request

from billing.tariffs import TARIFFS

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
# Верхняя граница покрывает весь диапазон дат, представимый datetime.
MAX_MINUTES = 5_300_000_000


def error(code, message, status=400):
    return jsonify(error=code, message=message), status


@app.errorhandler(413)
def payload_too_large(_error):
    return error("payload_too_large", "Тело запроса превышает 4096 байт.", 413)


@app.post("/api/calculate")
def calculate():
    if not request.is_json:
        return error("unsupported_media_type", "Отправьте JSON.", 415)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error("invalid_json", "Ожидается корректный JSON-объект.")

    vehicle_type = payload.get("vehicle_type")
    if not isinstance(vehicle_type, str) or vehicle_type not in TARIFFS:
        return error("unknown_vehicle_type", "Указан неизвестный тип транспорта.")

    minutes = payload.get("minutes")
    if type(minutes) is not int or not 1 <= minutes <= MAX_MINUTES:
        return error("invalid_minutes", f"Минуты должны быть целым числом от 1 до {MAX_MINUTES}.")

    tariff = TARIFFS[vehicle_type]()
    hour = payload.get("hour")
    if tariff.requires_hour or "hour" in payload:
        if type(hour) is not int or not 0 <= hour <= 23:
            return error("invalid_hour", "Час должен быть целым числом от 0 до 23.")

    cost = tariff.calculate_trip_cost(minutes, hour)
    return jsonify(cost=format(cost, ".2f"), currency="RUB")
