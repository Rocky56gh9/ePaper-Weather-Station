"""Draw the setup screens. Black and white only, so one design works on every panel.

    python3 -m setup_page.screens join                       hotspot and page QR codes
    python3 -m setup_page.screens join --notice "..."        with a line about what went wrong
    python3 -m setup_page.screens settings                   on Wi-Fi, but no location set yet
    add --preview out.png [--screen NAME] to save an image instead, with example details
"""
import argparse
import fcntl
import logging
import sys

import weather_station as ws
from displays import SCREENS, show
from layouts import compact, impression

from . import network, settings


def canvas(screen):
    """(canvas, black ink, white ink). Units are 1/240 of the height, or 1/360 of the width if that's tighter."""
    profile = SCREENS[screen]
    width, height = profile.size
    if profile.layout == "compact":
        c, black, white = compact.Canvas(width, height), compact.BLACK, compact.WHITE
    else:
        c, black, white = impression.ImpressionCanvas(width, height), impression.BLACK, impression.WHITE
    c.scale = min(width / 360, height / 240)
    return c, black, white


def draw_qr(c, text, center_x, top, size, ink):
    """A QR code up to size pixels wide, centered on center_x. The blank screen around it is its margin."""
    import qrcode

    code = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_L)
    code.add_data(text)
    code.make(fit=True)
    matrix = code.get_matrix()
    module = size // len(matrix)  # whole pixels, so every module is the same size
    left = round(center_x - module * len(matrix) / 2)
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                x0, y0 = left + x * module, top + y * module
                c.draw.rectangle((x0, y0, x0 + module - 1, y0 + module - 1), fill=ink)


def wifi_code(name, password):
    """The text phones recognize as "join this network"."""
    def escape(text):
        return "".join("\\" + ch if ch in '\\;,:"' else ch for ch in text)
    if not password:
        return f"WIFI:T:nopass;S:{escape(name)};;"
    return f"WIFI:T:WPA;S:{escape(name)};P:{escape(password)};;"


def heading(c, ink, title, line):
    c.centered(title, c.width / 2, 5, "bold", 17, fill=ink)
    c.centered(c.fit(line, "regular", 11, c.width - c.px(12)), c.width / 2, 27, "regular", 11, fill=ink)


def footer(c, ink, text):
    y = c.height / c.scale - 18
    c.centered(c.fit(text, "regular", 11, c.width - c.px(12)), c.width / 2, y, "regular", 11, fill=ink)


def render_join(screen, name, password, later, notice=""):
    c, black, _ = canvas(screen)
    heading(c, black, "Set up your weather station", notice or 'Scan both codes, in order. A "no internet" warning is normal.')
    columns = (
        ("1. Scan to join", wifi_code(name, password), (name, f"Password: {password}" if password else "No password")),
        ("2. Then scan this", network.HOTSPOT_ADDRESS, ("Or type this in your browser:", "10.41.0.1")),
    )
    for i, (title, code, lines) in enumerate(columns):
        x = c.width * (1 + 2 * i) / 4
        c.centered(title, x, 46, "bold", 14, fill=black)
        draw_qr(c, code, x, c.px(68), c.px(116), black)
        for j, line in enumerate(lines):
            c.centered(line, x, 188 + 14 * j, "bold" if (i, j) in ((0, 0), (1, 1)) else "regular", 11, fill=black)
    footer(c, black, f"Later, change settings at {later}")
    return c.image


def render_settings(screen, address, ip):
    c, black, _ = canvas(screen)
    heading(c, black, "Connected. One more step", "On the same Wi-Fi, scan this to set your location.")
    draw_qr(c, address, c.width / 2, c.px(50), c.px(130), black)
    c.centered(address, c.width / 2, 188, "bold", 13, fill=black)
    if ip:
        footer(c, black, f"If that doesn't open, try http://{ip}")
    return c.image


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", choices=("join", "settings"))
    parser.add_argument("--notice", default="")
    parser.add_argument("--preview", metavar="PNG")
    parser.add_argument("--screen", choices=SCREENS)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    screen, rotate = settings.screen()
    screen = args.screen or screen
    if args.name == "join":
        details = ("Weather-Setup-4821", "abcd2345", "http://weather-4821.local") if args.preview else (
            *network.Comitup().hotspot(), network.settings_address())
        image = render_join(screen, *details, notice=args.notice)
    else:
        details = ("http://weather-4821.local", "192.168.1.23") if args.preview else (
            network.settings_address(), network.ip_address())
        image = render_settings(screen, *details)
    if args.preview:
        image.save(args.preview)
        return 0

    with open(ws.LOCK_PATH, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # wait for a forecast update to finish with the panel
        ws.SHOWN_PATH.write_text(ws.SETUP_SHOWN)
        show(screen, image.rotate(180) if rotate == 180 else image)
    return 0


if __name__ == "__main__":
    sys.exit(main())
