"""Bonus: Time-of-day (IST) & live Open-Meteo weather suggestions with graceful fallback."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import get_settings
from app.services.commerce import CITY_CENTERS


IST = timezone(timedelta(hours=5, minutes=30))
_WEATHER_CACHE_TTL_SEC = 600.0
_weather_cache: dict[str, tuple[float, tuple[str, str, list[str], float, str]]] = {}


def _time_bucket(now_ist: datetime) -> tuple[str, str, list[str]]:
    hour = now_ist.hour
    if 6 <= hour < 11:
        return "morning", "Good morning! Crisp breakfast picks ready fast.", ["idli dosa", "poha paratha", "filter coffee"]
    if 11 <= hour < 16:
        return "lunch", "Lunch rush hour — quick combos under 30 mins.", ["thali bowl", "biryani", "roti sabzi"]
    if 16 <= hour < 19:
        return "evening_snacks", "Chai-time cravings calling!", ["samosa chaat", "momos", "sandwich"]
    if 19 <= hour < 23:
        return "dinner", "Dinner vibes — cozy mains and starters.", ["north indian", "tandoori", "chinese noodles"]
    return "late_night", "Late-night munchies still open nearby.", ["biryani", "burger fries", "wrap"]


def _weather_code_label(code: int, temp_c: float) -> tuple[str, str, list[str]]:
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99):
        return "rainy", f"Rainy ({temp_c:.0f}°C) — perfect weather for hot soup, chai & spicy snacks!", ["spicy soup", "pakora", "hot momos"]
    if temp_c >= 31:
        return "hot", f"Warm outside ({temp_c:.0f}°C) — cool bowls, lassi & light meals.", ["curd rice", "salad bowl", "cold beverage"]
    if temp_c <= 19:
        return "cool", f"Pleasantly cool ({temp_c:.0f}°C) — comforting warm curries & biryanis.", ["spicy biryani", "hot curry", "soup"]
    return "pleasant", f"Nice weather ({temp_c:.0f}°C) — anything goes today!", ["bestseller", "chef special", "street food"]


async def get_contextual_suggestions(city: str, diet: str) -> dict[str, Any]:
    settings = get_settings()
    now_ist = datetime.now(IST)
    bucket, greeting, time_queries = _time_bucket(now_ist)

    city_key = (city or "bengaluru").strip().lower()
    lat, lng = CITY_CENTERS.get(city_key, CITY_CENTERS["bengaluru"])

    weather_state = "pleasant"
    weather_temp = 26.0
    weather_note = f"Great weather in {city} for a fresh meal."
    weather_queries = ["spicy", "quick bowl"]
    weather_source = "fallback"

    if settings.enable_live_weather:
        cached = _weather_cache.get(city_key)
        now_mono = time.monotonic()
        if cached and (now_mono - cached[0]) < _WEATHER_CACHE_TTL_SEC:
            weather_state, weather_note, weather_queries, weather_temp, weather_source = cached[1]
        else:
            try:
                async with httpx.AsyncClient(timeout=2.0) as client:
                    resp = await client.get(
                        "https://api.open-meteo.com/v1/forecast",
                        params={
                            "latitude": lat,
                            "longitude": lng,
                            "current": "temperature_2m,weather_code",
                        },
                    )
                    if resp.status_code == 200:
                        current = resp.json().get("current", {})
                        weather_temp = float(current.get("temperature_2m", 26.0))
                        w_code = int(current.get("weather_code", 0))
                        weather_state, weather_note, weather_queries = _weather_code_label(w_code, weather_temp)
                        weather_source = "open-meteo"
                        _weather_cache[city_key] = (
                            now_mono,
                            (weather_state, weather_note, weather_queries, weather_temp, weather_source),
                        )
            except Exception:
                pass

    diet_tag = "Jain-friendly " if diet == "jain" else ("veg " if diet == "veg" else "")
    chips = [
        f"Something {diet_tag}spicy under ₹300 in 30 mins",
        f"Best {time_queries[0]} for {bucket.replace('_', ' ')}",
        f"Kuch {weather_queries[0]} bhejo, budget ₹350",  # Hinglish prompt chip!
        "Group lunch options under ₹1,000",
    ]

    return {
        "ok": True,
        "city": city,
        "local_time_ist": now_ist.strftime("%I:%M %p IST"),
        "time_bucket": bucket,
        "greeting": greeting,
        "weather": {
            "condition": weather_state,
            "temperature_c": round(weather_temp, 1),
            "note": weather_note,
            "source": weather_source,
        },
        "suggested_prompts": chips,
    }
