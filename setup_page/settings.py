"""Read and write config.ini for the setup page, keeping its comments and other settings."""
import configparser
import os
import re

import weather_station as ws
from displays import SCREENS
from locations import find_zip

EXAMPLE_PATH = ws.ROOT / "config.example.ini"


def read():
    """The settings the page edits, as text. Works on incomplete configs."""
    parser = configparser.ConfigParser()
    parser.read([EXAMPLE_PATH, ws.CONFIG_PATH])
    location = parser["location"]
    zip_code = location.get("zip", "").strip()
    values = {
        "zip": zip_code if find_zip(zip_code) else "",
        "latitude": location.get("latitude", "").strip(), "longitude": location.get("longitude", "").strip(),
        "units": location.get("units", "imperial").strip().lower(),
    }
    if not values["zip"] and not values["latitude"] and "openweather" in parser:  # an older config
        for key in ("latitude", "longitude", "units"):
            values[key] = parser["openweather"].get(key, values[key]).strip()
    return values


def screen():
    """(screen name, rotation) for drawing, even before a location is set."""
    parser = configparser.ConfigParser()
    parser.read([EXAMPLE_PATH, ws.CONFIG_PATH])
    name, rotate = parser["display"]["screen"].strip(), parser["display"].get("rotate", "0").strip()
    return (name if name in SCREENS else "waveshare_3in52"), (180 if rotate == "180" else 0)


def is_complete():
    try:
        ws.load_config(ws.CONFIG_PATH)
        return True
    except ws.StationError:
        return False


def write(values):
    """Set keys in the [location] section, leaving every other line alone."""
    path = ws.CONFIG_PATH if ws.CONFIG_PATH.exists() else EXAMPLE_PATH
    lines = path.read_text().splitlines()
    if "[location]" not in lines:
        first = next((i for i, line in enumerate(lines) if line.startswith("[")), len(lines))
        lines[first:first] = ["[location]", ""]
    start = lines.index("[location]") + 1
    for key, value in values.items():
        end = next((i for i in range(start, len(lines)) if lines[i].startswith("[")), len(lines))
        at = next((i for i in range(start, end) if re.match(rf"{key}\s*=", lines[i])), None)
        if at is None:
            lines.insert(start, f"{key} = {value}")
        else:
            lines[at] = f"{key} = {value}"
    tmp = ws.CONFIG_PATH.with_suffix(".tmp")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, ws.CONFIG_PATH)  # atomic, so a power cut never leaves half a config
