#!/usr/bin/env python3
"""Give each station its own name, hotspot, and hotspot password.

install.sh copies this file to a root-owned folder, and weather-identity.service runs it as root at every
startup. It only changes something the first time it runs on a Pi, which includes the first time an SD
card, or a copy of one, starts in a different Pi. It uses only the standard library.

A hostname you chose yourself is kept; only stock names and names made here are replaced.
"""
import hashlib
import json
import re
import secrets
import socket
from pathlib import Path

STOCK_NAMES = ("raspberrypi", "weather-station", "localhost", "")
PASSWORD_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # none that can be mistaken for each other


def unit_number(serial):
    """Four digits from the Pi's serial number, so a reflashed card gets the same name back."""
    return 1000 + int(hashlib.sha256(serial.encode()).hexdigest(), 16) % 9000


def is_replaceable(current, previous):
    """True for a stock name, or one made here for the Pi this card was in before."""
    return current in STOCK_NAMES or (previous is not None and current == f"weather-{previous}")


def update(root=Path("/"), set_live_hostname=socket.sethostname):
    """Returns the lines describing what changed. root lets the tests use a scratch folder."""
    serial_path = root / "proc/device-tree/serial-number"
    serial = serial_path.read_text().strip("\0\n ") if serial_path.exists() else ""
    if not serial:
        raise SystemExit("Can't read this Pi's serial number, so its name was left alone.")
    number = unit_number(serial)

    state_path = root / "var/lib/weather-station/identity.json"
    previous = json.loads(state_path.read_text())["number"] if state_path.exists() else None
    if previous == number:
        return []

    conf = root / "etc/comitup.conf"
    backup = conf.with_name("comitup.conf.bak-epaper-weather")
    if conf.exists() and not backup.exists():
        backup.write_text(conf.read_text())
    password = "".join(secrets.choice(PASSWORD_LETTERS) for _ in range(8))
    # Not the same as the hostname: comitup announces this name on the network too, and they would clash
    conf.write_text("# Written by ePaper-Weather-Station's setup_page/identity.py\n"
                    f"ap_name: Weather-Setup-{number}\nap_password: {password}\n")
    changes = [f"Hotspot: Weather-Setup-{number}"]

    hostname_path, hosts_path = root / "etc/hostname", root / "etc/hosts"
    current = hostname_path.read_text().strip() if hostname_path.exists() else ""
    if is_replaceable(current, previous):
        name = f"weather-{number}"
        hostname_path.write_text(name + "\n")
        hosts = hosts_path.read_text() if hosts_path.exists() else "127.0.0.1\tlocalhost\n"
        entry = f"127.0.1.1\t{name}"
        hosts, found = re.subn(r"^127\.0\.1\.1\s.*$", entry, hosts, flags=re.M)
        hosts_path.write_text(hosts if found else hosts.rstrip("\n") + f"\n{entry}\n")
        set_live_hostname(name)
        changes.append(f"Hostname: {name}")

    # Last, so an interrupted run starts over next time
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"number": number}))
    return changes


if __name__ == "__main__":
    for line in update():
        print(line)
