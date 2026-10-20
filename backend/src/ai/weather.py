"""Open-Meteo forecast adapter. Never substitutes invented weather for missing dates."""

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from pydantic import ValidationError

from src.ai.utils.schemas import DailyWeather, WeatherContext
from src.ai.utils.snapshots import TripSnapshot

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 16
VARIABLES = {
    "temperature_2m_min": "temperature_min_c",
    "temperature_2m_max": "temperature_max_c",
    "precipitation_probability_max": "precipitation_probability_percent",
    "precipitation_sum": "precipitation_mm",
    "wind_speed_10m_max": "wind_speed_max_kmh",
}


async def get_weather(
    trip: TripSnapshot, now: datetime, client: httpx.AsyncClient
) -> WeatherContext:
    dates = [trip.arrival_date + timedelta(days=i) for i in range(trip.duration_days)]
    today = now.astimezone(ZoneInfo(trip.timezone)).date()
    start = max(trip.arrival_date, today)
    end = min(trip.departure_date, today + timedelta(days=FORECAST_DAYS - 1))
    result = WeatherContext(
        source="Open-Meteo", retrieved_at=now, timezone=trip.timezone
    )
    if start > end:
        result.missing_dates = dates
        result.warnings = [
            "The trip is outside the available forecast window; weather recommendations are provisional."
        ]
        return result

    params = {
        "latitude": str(trip.latitude),
        "longitude": str(trip.longitude),
        "timezone": trip.timezone,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": ",".join(VARIABLES),
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    response = None
    for attempt in range(3):
        try:
            response = await client.get(FORECAST_URL, params=params, timeout=15)
            response.raise_for_status()
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            retryable = isinstance(exc, httpx.TransportError) or (
                exc.response.status_code == 429 or exc.response.status_code >= 500
            )
            if not retryable or attempt == 2:
                result.missing_dates = dates
                result.warnings = [
                    "Weather could not be retrieved; the recommendation is provisional."
                ]
                return result
            await asyncio.sleep(0.25 * (2**attempt))

    try:
        payload = response.json()
        daily = payload["daily"]
        times = daily["time"]
        if not isinstance(times, list):
            raise TypeError("Expected daily dates")
        found = {}
        incomplete_fields = False
        for index, value in enumerate(times):
            fields = {}
            for api_name, field_name in VARIABLES.items():
                values = daily.get(api_name, [])
                fields[field_name] = (
                    values[index]
                    if isinstance(values, list) and index < len(values)
                    else None
                )
            try:
                day = DailyWeather(date=value, source_kind="forecast", **fields)
            except ValidationError:
                incomplete_fields = True
                continue
            # A day without temperatures cannot support even basic clothing advice.
            if day.temperature_min_c is None or day.temperature_max_c is None:
                incomplete_fields = True
                continue
            if start <= day.date <= end:
                found[day.date] = day
                incomplete_fields |= any(value is None for value in fields.values())
        result.daily = [found[d] for d in dates if d in found]
        result.missing_dates = [d for d in dates if d not in found]
        if incomplete_fields:
            result.warnings.append(
                "Some weather fields are unavailable; missing values are not treated as zero."
            )
        if result.missing_dates:
            result.warnings.append(
                "Forecast coverage is incomplete; the recommendation is provisional for uncovered dates."
            )
    except (ValueError, KeyError, TypeError, AttributeError):
        result.daily = []
        result.missing_dates = dates
        result.warnings = [
            "Weather returned an unusable response; the recommendation is provisional."
        ]
    return result
