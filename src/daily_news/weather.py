from __future__ import annotations

import requests

API = "https://api.open-meteo.com/v1/forecast"

# Mã thời tiết WMO -> tiếng Việt
CODES = {
    0: "trời quang", 1: "ít mây", 2: "có mây", 3: "nhiều mây", 45: "sương mù", 48: "sương mù",
    51: "mưa phùn nhẹ", 53: "mưa phùn", 55: "mưa phùn dày", 61: "mưa nhẹ", 63: "mưa vừa", 65: "mưa to",
    66: "mưa lạnh", 67: "mưa lạnh", 71: "tuyết nhẹ", 73: "tuyết", 75: "tuyết dày", 77: "hạt tuyết",
    80: "mưa rào nhẹ", 81: "mưa rào", 82: "mưa rào lớn", 85: "mưa tuyết", 86: "mưa tuyết lớn",
    95: "dông", 96: "dông kèm mưa đá", 99: "dông kèm mưa đá lớn",
}


def fetch_city(city: dict, http=requests) -> dict:
    resp = http.get(
        API,
        params={
            "latitude": city["lat"],
            "longitude": city["lon"],
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 1,
        },
        timeout=20,
    )
    resp.raise_for_status()
    d = resp.json()
    cur, day = d["current"], d["daily"]
    rain = day["precipitation_probability_max"][0]
    return {
        "city": city["name"],
        "temp": f"{round(cur['temperature_2m'])}°C",
        "desc": CODES.get(cur["weather_code"], "không rõ"),
        "range": f"{round(day['temperature_2m_min'][0])}–{round(day['temperature_2m_max'][0])}°C",
        "rain": f"{rain}%" if rain is not None else "?",
    }


def fetch_weather(cities: list[dict], http=requests) -> tuple[list[dict], list[str]]:
    out, errors = [], []
    for c in cities:
        try:
            out.append(fetch_city(c, http))
        except Exception as exc:
            errors.append(f"Thời tiết {c['name']}: {type(exc).__name__}: {exc}")
            out.append({"city": c["name"], "temp": "chưa có số liệu", "desc": "", "range": "", "rain": ""})
    return out, errors
