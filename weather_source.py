"""Fetch the forecast from Open-Meteo and US weather alerts from the National Weather Service.

Neither needs an account or key. fetch() returns the same structure as OpenWeather's One Call API 3.0,
which the layouts, the cache, and sample_data.json are written against:

    timezone_offset, current{}, hourly[], daily[], alerts[]

Times are epoch seconds, precipitation is in mm, and pressure is in hPa, whatever the units setting.
"""
import logging
from datetime import datetime, timezone

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ALERTS_URL = "https://api.weather.gov/alerts/active"
USER_AGENT = "epaper-weather-station"  # weather.gov refuses requests without one

UNITS = {
    "imperial": {"temperature_unit": "fahrenheit", "wind_speed_unit": "mph"},
    "metric": {"temperature_unit": "celsius", "wind_speed_unit": "ms"},
}
CURRENT = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "dew_point_2m", "weather_code",
           "cloud_cover", "pressure_msl", "wind_speed_10m", "wind_gusts_10m", "wind_direction_10m")
HOURLY = ("temperature_2m", "precipitation_probability", "precipitation", "weather_code", "cloud_cover", "pressure_msl")
DAILY = ("weather_code", "temperature_2m_max", "temperature_2m_min", "sunrise", "sunset", "uv_index_max",
         "precipitation_probability_max", "precipitation_sum")

# WMO weather codes, as Open-Meteo reports them -> (OpenWeather condition id, description).
# The layouts choose icons by OpenWeather id: https://openweathermap.org/weather-conditions
CONDITIONS = {
    0: (800, "clear"), 1: (800, "mostly clear"), 2: (802, "partly cloudy"), 3: (804, "cloudy"),
    45: (741, "fog"), 48: (741, "freezing fog"),
    51: (300, "light drizzle"), 53: (301, "drizzle"), 55: (302, "heavy drizzle"),
    56: (511, "freezing drizzle"), 57: (511, "freezing drizzle"),
    61: (500, "light rain"), 63: (501, "rain"), 65: (502, "heavy rain"),
    66: (511, "freezing rain"), 67: (511, "freezing rain"),
    71: (600, "light snow"), 73: (601, "snow"), 75: (602, "heavy snow"), 77: (600, "snow grains"),
    80: (520, "light showers"), 81: (521, "showers"), 82: (522, "heavy showers"),
    85: (620, "snow showers"), 86: (622, "heavy snow showers"),
    95: (211, "thunderstorms"), 96: (211, "thunderstorms, hail"), 99: (212, "thunderstorms, hail"),
}
SEVERITY = {"Extreme": 0, "Severe": 1, "Moderate": 2, "Minor": 3}
NEW_MOON = 947182440        # 2000-01-06 18:14 UTC, a reference new moon
LUNAR_MONTH = 29.530588853 * 86400

log = logging.getLogger("weather_station")


class SourceError(Exception):
    """The forecast couldn't be fetched; the message says why."""


def moon_phase(ts):
    """0 and 1 are new moon, 0.5 full. Uses the mean lunar month, so it's within a day of the real phase."""
    return (ts - NEW_MOON) % LUNAR_MONTH / LUNAR_MONTH


def condition(code):
    condition_id, description = CONDITIONS.get(code, (804, "cloudy"))
    return [{"id": condition_id, "description": description}]


def rows(block):
    """Turn Open-Meteo's parallel arrays into one dict per time step."""
    return [dict(zip(block, values)) for values in zip(*block.values())]


def convert(raw, alerts):
    """Open-Meteo response -> One Call structure."""
    now = raw["current"]
    current = {
        "dt": now["time"], "temp": now["temperature_2m"], "feels_like": now["apparent_temperature"],
        "humidity": now["relative_humidity_2m"], "dew_point": now["dew_point_2m"], "clouds": now["cloud_cover"],
        "pressure": now["pressure_msl"], "wind_speed": now["wind_speed_10m"], "wind_gust": now["wind_gusts_10m"],
        "wind_deg": now["wind_direction_10m"], "weather": condition(now["weather_code"]),
    }

    # Open-Meteo's precipitation covers the hour *before* each timestamp; One Call's covers the hour
    # after it. So each hour takes its rain from the next row, and the last row is dropped.
    steps = rows(raw["hourly"])
    hourly = [{
        "dt": h["time"], "temp": h["temperature_2m"], "pressure": h["pressure_msl"], "clouds": h["cloud_cover"],
        "weather": condition(h["weather_code"]),
        "pop": (after["precipitation_probability"] or 0) / 100, "rain": {"1h": after["precipitation"] or 0},
    } for h, after in zip(steps, steps[1:]) if h["temperature_2m"] is not None]

    daily = [{
        "dt": d["time"] + 12 * 3600,  # noon, as One Call does, so a clock change can't shift the date
        "sunrise": d["sunrise"], "sunset": d["sunset"], "moon_phase": moon_phase(d["time"] + 12 * 3600),
        "temp": {"min": d["temperature_2m_min"], "max": d["temperature_2m_max"]},
        "weather": condition(d["weather_code"]), "uvi": d["uv_index_max"] or 0,
        "pop": (d["precipitation_probability_max"] or 0) / 100, "rain": d["precipitation_sum"] or 0,
    } for d in rows(raw["daily"]) if d["temperature_2m_max"] is not None]

    return {"timezone": raw["timezone"], "timezone_offset": raw["utc_offset_seconds"],
            "current": current, "hourly": hourly, "daily": daily, "alerts": alerts}


def epoch(text):
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


def parse_alerts(features):
    """weather.gov alerts, most severe first, with repeats of the same event merged."""
    alerts = {}
    for p in sorted((f["properties"] for f in features), key=lambda p: SEVERITY.get(p.get("severity"), 4)):
        start = p.get("onset") or p.get("effective")
        end = p.get("ends") or p.get("expires")
        if not (start and end):
            continue
        start, end = epoch(start), epoch(end)
        if p["event"] in alerts:
            seen = alerts[p["event"]]
            seen["start"], seen["end"] = min(seen["start"], start), max(seen["end"], end)
        else:
            alerts[p["event"]] = {"event": p["event"], "start": start, "end": end}
    return list(alerts.values())


def fetch_alerts(lat, lon):
    """Active US weather alerts, [] outside the US, or None if weather.gov couldn't answer."""
    try:
        resp = requests.get(ALERTS_URL, params={"point": f"{lat:.4f},{lon:.4f}", "status": "actual"},
                            headers={"User-Agent": USER_AGENT}, timeout=30)
        if resp.status_code in (400, 404):  # "out of bounds": weather.gov only covers the US
            return []
        resp.raise_for_status()
        return parse_alerts(resp.json()["features"])
    except (requests.RequestException, ValueError, KeyError, TypeError) as e:
        log.warning("Could not get weather alerts (%s).", type(e).__name__)
        return None


def fetch(lat, lon, units, previous_alerts=()):
    """Return the forecast in One Call structure. previous_alerts stand in if weather.gov is unreachable;
    the layouts drop any that have expired."""
    params = dict(UNITS[units], latitude=lat, longitude=lon, timezone="auto", timeformat="unixtime", forecast_days=8,
                  current=",".join(CURRENT), hourly=",".join(HOURLY), daily=",".join(DAILY))
    try:
        resp = requests.get(FORECAST_URL, params=params, timeout=30)
    except requests.RequestException as e:
        raise SourceError(f"Could not reach Open-Meteo ({type(e).__name__}). Check the network connection.") from None
    if resp.status_code != 200:
        raise SourceError(f"Open-Meteo returned HTTP {resp.status_code}.")
    alerts = fetch_alerts(lat, lon)
    try:
        return convert(resp.json(), list(previous_alerts) if alerts is None else alerts)
    except (ValueError, KeyError, TypeError) as e:
        raise SourceError(f"Open-Meteo sent a forecast in an unexpected format ({type(e).__name__}: {e}).") from None
