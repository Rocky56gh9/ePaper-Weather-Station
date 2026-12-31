"""US ZIP code lookup from a bundled table, so it works with no internet (as during first-time setup)."""
import csv
import gzip
import re
from collections import namedtuple
from pathlib import Path

ZIP_PATH = Path(__file__).resolve().parent / "data" / "us_zips.csv.gz"

Place = namedtuple("Place", "zip city state lat lon")


def find_zip(text):
    """Return the Place for a ZIP code ("08540" or "08540-1234"), or None if there's no such ZIP."""
    match = re.fullmatch(r"(\d{5})(-\d{4})?", text.strip())
    if not match:
        return None
    with gzip.open(ZIP_PATH, "rt", encoding="utf-8", newline="") as f:
        for code, city, state, lat, lon in csv.reader(f):
            if code == match.group(1):
                return Place(code, city, state, float(lat), float(lon))
    return None


if __name__ == "__main__":
    import sys
    place = find_zip(sys.argv[1]) if len(sys.argv) == 2 else None
    if place is None:
        sys.exit("No such ZIP code.")
    print(", ".join(part for part in (place.city, place.state) if part))
