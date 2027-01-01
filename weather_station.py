#!/usr/bin/env python3
"""Show current conditions, the hours ahead, and a multi-day forecast on an e-Paper display.

    python3 weather_station.py                          fetch weather and update the display
    python3 weather_station.py --deep-clean             cycle the panel black/white first (nightly)
    python3 weather_station.py --force                  update even during quiet hours
    python3 weather_station.py --preview out.png        render to a PNG instead of the display
    python3 weather_station.py --demo --preview out.png use bundled sample data; no network or hardware
    python3 weather_station.py --demo --screen inky_impression_5in7 --preview out.png   preview another screen
"""
import argparse
import configparser
import fcntl
import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import layouts
import weather_source
from displays import SCREENS, show
from locations import find_zip

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.ini"
SAMPLE_PATH = ROOT / "sample_data.json"
CACHE_PATH = ROOT / "last_forecast.json"     # last good forecast and its location, shown when offline
SHOWN_PATH = ROOT / ".last_display"          # fingerprint of the image on the panel
LOCK_PATH = ROOT / ".update.lock"
SETUP_FLAG = Path("/run/weather-setup/active")  # exists while setup_page has a QR code on the panel
SETUP_SHOWN = "setup screen"                 # SHOWN_PATH's content when that happens

# Callout thresholds when config.ini leaves them blank, in the configured units
DEFAULT_THRESHOLDS = {
    "imperial": {"wind": 15, "gusts": 25, "uv_index": 6, "temp_swing": 10},
    "metric": {"wind": 7, "gusts": 11, "uv_index": 6, "temp_swing": 6},
}

log = logging.getLogger("weather_station")


class StationError(Exception):
    """A problem the user can fix; the message says how."""


class FetchError(StationError):
    """The forecast couldn't be fetched; a cached one can stand in."""


def parse_hours(text, name):
    """Parse quiet_hours like "0-5" or "23-6" into (start, end), or None when blank."""
    text = text.strip()
    if not text:
        return None
    try:
        start, end = (int(part) for part in text.split("-"))
    except ValueError:
        raise StationError(f"{name} must look like 0-5 (start and end hour, 24-hour clock), or be blank.")
    if not (0 <= start <= 23 and 0 <= end <= 23):
        raise StationError(f"{name} hours must be between 0 and 23.")
    return start, end


def in_hours(hour, span):
    start, end = span
    return start <= hour < end if start <= end else hour >= start or hour < end


def load_config(path):
    if not path.exists():
        raise StationError(f"{path.name} not found. Run ./install.sh, or copy config.example.ini to config.ini and edit it.")
    parser = configparser.ConfigParser()
    parser.read(path)
    # Older configs keep the location under [openweather], beside an API key that's no longer used
    section = next((name for name in ("location", "openweather") if name in parser), None)
    if section is None:
        raise StationError(f"{path.name} has no [location] section. Compare it with config.example.ini.")
    location = parser[section]
    display = parser["display"] if "display" in parser else {}

    zip_code = location.get("zip", "").strip()
    if zip_code:
        place = find_zip(zip_code)
        if place is None:
            raise StationError(f"{zip_code} in {path.name} isn't a US ZIP code this station knows. "
                               "Correct it, or leave zip blank and set latitude and longitude.")
        lat, lon = place.lat, place.lon
    else:
        try:
            lat, lon = float(location["latitude"]), float(location["longitude"])
        except (KeyError, ValueError):
            raise StationError(f"Set zip in {path.name}, or latitude and longitude as decimal numbers, "
                               "e.g. 51.51 and -0.13.")
    units = location.get("units", "imperial").strip().lower()
    if units not in DEFAULT_THRESHOLDS:
        raise StationError(f"units in {path.name} must be imperial or metric.")

    thresholds = dict(DEFAULT_THRESHOLDS[units])
    for key in thresholds:
        value = display.get(key, "").strip()
        if value:
            try:
                thresholds[key] = float(value)
            except ValueError:
                raise StationError(f"{key} in {path.name} must be a number, or blank for the default.")
    try:
        evening_starts = int(display.get("evening_starts", "18").strip() or 18)
    except ValueError:
        raise StationError(f"evening_starts in {path.name} must be an hour from 0 to 23.")
    screen = display.get("screen", "waveshare_3in52").strip() or "waveshare_3in52"
    if screen not in SCREENS:
        raise StationError(f"screen in {path.name} must be one of: {', '.join(SCREENS)}.")
    rotate = display.get("rotate", "0").strip() or "0"
    if rotate not in ("0", "180"):
        raise StationError(f"rotate in {path.name} must be 0 or 180.")

    return {
        "lat": lat, "lon": lon, "units": units,
        "thresholds": thresholds,
        "quiet_hours": parse_hours(display.get("quiet_hours", ""), "quiet_hours"),
        "evening_starts": evening_starts,
        "screen": screen,
        "rotate": int(rotate),
    }


def fetch_weather(cfg):
    cached, _ = load_cache(cfg)
    try:
        return weather_source.fetch(cfg["lat"], cfg["lon"], cfg["units"],
                                    previous_alerts=cached.get("alerts", []) if cached else [])
    except weather_source.SourceError as e:
        raise FetchError(str(e)) from None


def cache_key(cfg):
    """A cached forecast is only good for the place and units it was fetched for."""
    return [cfg["lat"], cfg["lon"], cfg["units"]]


def save_cache(cfg, data, fetched_at):
    tmp = CACHE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps({"fetched_at": fetched_at.timestamp(), "for": cache_key(cfg), "data": data}))
    os.replace(tmp, CACHE_PATH)  # atomic, so a power cut never leaves a half-written cache


def load_cache(cfg):
    try:
        cached = json.loads(CACHE_PATH.read_text())
        if cached["for"] != cache_key(cfg):
            return None, None
        return cached["data"], datetime.fromtimestamp(cached["fetched_at"], timezone.utc)
    except (OSError, ValueError, KeyError):
        return None, None


def local_hour(cfg, now):
    """The hour at the station's location, which may not be the Pi's own time zone. Before the first
    forecast for a location, the Pi's clock has to do."""
    data, _ = load_cache(cfg)
    try:
        return now.astimezone(ZoneInfo(data["timezone"])).hour
    except (TypeError, KeyError, ValueError, ZoneInfoNotFoundError):
        return now.astimezone().hour


def get_forecast(cfg, now):
    """Return (data, offline_since). Falls back to the cached forecast when a new one can't be fetched."""
    try:
        data = fetch_weather(cfg)
    except FetchError as e:
        data, fetched_at = load_cache(cfg)
        if data is None:
            raise
        log.warning("%s Showing the forecast from %s.", e, fetched_at.astimezone().strftime("%-m/%-d %-I:%M %p"))
        return data, fetched_at
    save_cache(cfg, data, now)
    return data, None


def fingerprint(image):
    return hashlib.sha256(image.tobytes()).hexdigest()


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preview", metavar="PNG", help="save the rendered screen to an image instead of the display")
    parser.add_argument("--demo", action="store_true", help="use sample_data.json instead of fetching a forecast")
    parser.add_argument("--deep-clean", action="store_true", help="cycle the panel black and white before drawing")
    parser.add_argument("--force", action="store_true", help="update even during quiet hours or when nothing changed")
    parser.add_argument("--screen", choices=SCREENS, help="render for this screen instead of the one in config.ini")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if SETUP_FLAG.exists() and not (args.force or args.preview):
        log.info("The setup screen is showing; leaving the display alone.")
        return 0

    # Cron can start a run while a slow one is still refreshing the panel; never drive it twice at once.
    # --force waits its turn instead, since someone asked for it.
    with open(LOCK_PATH, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX if args.force else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log.warning("Another update is still running; skipping this one.")
            return 0
        return run(args)


def run(args):
    # Fetch and render before touching the panel, so a failure never blanks the screen
    try:
        if args.demo:
            data = json.loads(SAMPLE_PATH.read_text())
            # The sample is a fixed moment, so the demo renders identically every time
            now = datetime.fromtimestamp(data["current"]["dt"], timezone.utc)
            screen = args.screen or "waveshare_3in52"
            image = layouts.render(screen, data, "imperial", DEFAULT_THRESHOLDS["imperial"], now)
            rotate = 0
        else:
            cfg = load_config(CONFIG_PATH)
            now = datetime.now(timezone.utc)
            quiet = cfg["quiet_hours"]
            if quiet and in_hours(local_hour(cfg, now), quiet) and not (args.force or args.deep_clean or args.preview):
                log.info("Quiet hours (%d:00-%d:00); leaving the display alone.", *quiet)
                return 0
            data, offline_since = get_forecast(cfg, now)
            screen = args.screen or cfg["screen"]
            image = layouts.render(screen, data, cfg["units"], cfg["thresholds"], now,
                                   evening_starts=cfg["evening_starts"], offline_since=offline_since)
            rotate = cfg["rotate"]
    except StationError as e:
        log.error("%s", e)
        return 1
    except (KeyError, IndexError, TypeError) as e:
        log.error("Unexpected forecast data format (missing %s).", e)
        return 1

    if args.preview:
        image.save(args.preview)
        log.info("Saved preview to %s", args.preview)
        return 0

    # While offline the screen often wouldn't change; skip the refresh flash when it's identical
    shown = fingerprint(image)
    if not (args.force or args.deep_clean) and SHOWN_PATH.exists() and SHOWN_PATH.read_text() == shown:
        log.info("Screen unchanged; skipping refresh.")
        return 0
    show(screen, image.rotate(180) if rotate == 180 else image, deep_clean=args.deep_clean)
    SHOWN_PATH.write_text(shown)
    log.info("Display updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
