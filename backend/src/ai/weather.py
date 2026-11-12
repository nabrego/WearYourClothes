"""Open-Meteo weather for a trip: a forecast where one exists, otherwise typical weather.

Dates inside the 16-day forecast window use the forecast. Dates beyond it, or dates the
forecast could not cover, are estimated from what was actually observed at the location
on the same calendar dates in recent years (Open-Meteo's historical archive). Estimates
are marked ``seasonal_estimate`` and summarize real observations; nothing is invented.
Dates neither source can cover are left missing.
"""

import asyncio
from datetime import date, datetime, timedelta
from statistics import fmean
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from pydantic import ValidationError

from src.ai.utils.schemas import DailyWeather, WeatherContext
from src.ai.utils.snapshots import TripSnapshot

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_DAYS = 16
VARIABLES = {
    "temperature_2m_min": "temperature_min_c",
    "temperature_2m_max": "temperature_max_c",
    "precipitation_probability_max": "precipitation_probability_percent",
    "precipitation_sum": "precipitation_mm",
    "wind_speed_10m_max": "wind_speed_max_kmh",
}
# The archive has no precipitation probability; it is derived from observed amounts.
ARCHIVE_VARIABLES = {
    name: field
    for name, field in VARIABLES.items()
    if name != "precipitation_probability_max"
}
UNITS = {
    "temperature_unit": "celsius",
    "wind_speed_unit": "kmh",
    "precipitation_unit": "mm",
}

# Typical weather: the same calendar dates, plus or minus a few days to smooth out
# one-off events, over the most recent years the archive has published.
TYPICAL_YEARS = 10
TYPICAL_WINDOW_DAYS = 3
ARCHIVE_LAG_DAYS = 7
# A day counts as wet for the derived probability at or above this amount.
WET_DAY_MM = 1.0
# Fewer usable observations than this is too thin to call typical.
MIN_TYPICAL_SAMPLES = 10


async def _get_daily(
    client: httpx.AsyncClient, url: str, params: dict[str, str]
) -> dict[str, Any] | None:
    """Fetch the ``daily`` block, retrying transient failures. None if unavailable."""
    for attempt in range(3):
        try:
            response = await client.get(url, params=params, timeout=15)
            response.raise_for_status()
            daily = response.json()["daily"]
            if not isinstance(daily, dict) or not isinstance(daily.get("time"), list):
                return None
            return daily
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            retryable = isinstance(exc, httpx.TransportError) or (
                exc.response.status_code == 429 or exc.response.status_code >= 500
            )
            if not retryable or attempt == 2:
                return None
            await asyncio.sleep(0.25 * (2**attempt))
        except (ValueError, KeyError, TypeError):
            return None
    return None


def _column(daily: dict[str, Any], name: str, index: int) -> Any:
    values = daily.get(name, [])
    return values[index] if isinstance(values, list) and index < len(values) else None


async def _forecast(
    trip: TripSnapshot, dates: list[date], today: date, client: httpx.AsyncClient
) -> tuple[dict[date, DailyWeather], list[str]]:
    start = max(trip.arrival_date, today)
    end = min(trip.departure_date, today + timedelta(days=FORECAST_DAYS - 1))
    if start > end:
        return {}, []

    daily = await _get_daily(
        client,
        FORECAST_URL,
        {
            "latitude": str(trip.latitude),
            "longitude": str(trip.longitude),
            "timezone": trip.timezone,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": ",".join(VARIABLES),
            **UNITS,
        },
    )
    if daily is None:
        return {}, ["The weather forecast could not be retrieved."]

    found: dict[date, DailyWeather] = {}
    incomplete_fields = False
    for index, value in enumerate(daily["time"]):
        fields = {
            field: _column(daily, name, index) for name, field in VARIABLES.items()
        }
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
    warnings = []
    if incomplete_fields:
        warnings.append(
            "Some weather fields are unavailable; missing values are not treated as zero."
        )
    return found, warnings


def _same_date_in(day: date, year: int) -> date:
    try:
        return day.replace(year=year)
    except ValueError:  # 29 February in a year without one
        return day.replace(year=year, day=28)


def _sample_dates(day: date, latest: date) -> list[date]:
    samples = []
    for years_back in range(1, TYPICAL_YEARS + 1):
        anchor = _same_date_in(day, day.year - years_back)
        for offset in range(-TYPICAL_WINDOW_DAYS, TYPICAL_WINDOW_DAYS + 1):
            sample = anchor + timedelta(days=offset)
            if sample <= latest:
                samples.append(sample)
    return samples


async def _typical(
    trip: TripSnapshot, dates: list[date], today: date, client: httpx.AsyncClient
) -> tuple[dict[date, DailyWeather], list[str]]:
    latest = today - timedelta(days=ARCHIVE_LAG_DAYS)
    samples = {day: _sample_dates(day, latest) for day in dates}
    every_sample = [sample for group in samples.values() for sample in group]
    if not every_sample:
        return {}, []

    daily = await _get_daily(
        client,
        ARCHIVE_URL,
        {
            "latitude": str(trip.latitude),
            "longitude": str(trip.longitude),
            "timezone": trip.timezone,
            "start_date": min(every_sample).isoformat(),
            "end_date": max(every_sample).isoformat(),
            "daily": ",".join(ARCHIVE_VARIABLES),
            **UNITS,
        },
    )
    if daily is None:
        return {}, ["Typical weather for the trip dates could not be retrieved."]

    observed: dict[date, dict[str, float]] = {}
    for index, value in enumerate(daily["time"]):
        try:
            day = date.fromisoformat(value)
        except (TypeError, ValueError):
            continue
        observed[day] = {
            field: float(reading)
            for name, field in ARCHIVE_VARIABLES.items()
            if isinstance(reading := _column(daily, name, index), int | float)
        }

    estimates: dict[date, DailyWeather] = {}
    for day, group in samples.items():
        rows = [observed[sample] for sample in group if sample in observed]
        lows = [row["temperature_min_c"] for row in rows if "temperature_min_c" in row]
        highs = [row["temperature_max_c"] for row in rows if "temperature_max_c" in row]
        if min(len(lows), len(highs)) < MIN_TYPICAL_SAMPLES:
            continue
        rain = [row["precipitation_mm"] for row in rows if "precipitation_mm" in row]
        wind = [
            row["wind_speed_max_kmh"] for row in rows if "wind_speed_max_kmh" in row
        ]
        try:
            estimates[day] = DailyWeather(
                date=day,
                source_kind="seasonal_estimate",
                temperature_min_c=round(fmean(lows), 1),
                temperature_max_c=round(fmean(highs), 1),
                precipitation_probability_percent=(
                    round(100 * sum(mm >= WET_DAY_MM for mm in rain) / len(rain))
                    if rain
                    else None
                ),
                precipitation_mm=round(fmean(rain), 1) if rain else None,
                wind_speed_max_kmh=round(fmean(wind), 1) if wind else None,
            )
        except ValidationError:
            continue
    return estimates, []


async def get_weather(
    trip: TripSnapshot, now: datetime, client: httpx.AsyncClient
) -> WeatherContext:
    dates = [trip.arrival_date + timedelta(days=i) for i in range(trip.duration_days)]
    today = now.astimezone(ZoneInfo(trip.timezone)).date()

    forecast, warnings = await _forecast(trip, dates, today, client)
    uncovered = [day for day in dates if day not in forecast]
    typical: dict[date, DailyWeather] = {}
    if uncovered:
        typical, typical_warnings = await _typical(trip, uncovered, today, client)
        warnings.extend(typical_warnings)

    covered = forecast | typical
    result = WeatherContext(
        source="Open-Meteo forecast and historical archive"
        if typical
        else "Open-Meteo",
        retrieved_at=now,
        timezone=trip.timezone,
        daily=[covered[day] for day in dates if day in covered],
        missing_dates=[day for day in dates if day not in covered],
        warnings=warnings,
    )
    if result.missing_dates:
        result.warnings.append(
            "Weather is unavailable for some trip dates; the recommendation is provisional for them."
        )
    return result
