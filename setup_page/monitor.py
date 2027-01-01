"""Decide what the panel shows, from comitup's state. Decider holds the rules; Monitor acts on them."""
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

import weather_station as ws

from . import settings

POLL_SECONDS = 2
RETRY_SECONDS = 30       # after a drawing or fetching failure, such as DNS not being ready yet
ATTEMPT_SECONDS = 90     # a join attempt still at the hotspot after this long has failed

log = logging.getLogger("setup_page")


def setup_screen_delay(configured):
    """Seconds without Wi-Fi after startup before the QR codes replace the forecast.

    Too short, and a normal startup flashes the QR codes before Wi-Fi connects. Too long, and someone
    setting up in a new place waits in front of an old forecast.
    """
    return 60 if configured else 15


class Decider:
    """The rules, without side effects. next() returns what to draw now:
    ("join", notice), ("settings", ""), ("forecast", ""), or None to leave the panel alone."""

    def __init__(self, showing=None):
        self.showing = showing       # the setup screen on the panel, or None for a forecast
        self.been_online = False     # since startup
        self.offline_since = None
        self.attempt = None          # (network, when) the page asked comitup to join
        self.attempt_seen = False    # comitup has started on it
        self.redraw = False

    def start_attempt(self, ssid, now):
        self.attempt, self.attempt_seen = (ssid, now), False

    def next(self, state, configured, now):
        if state == "CONNECTED":
            if self.attempt and not self.attempt_seen and now - self.attempt[1] < ATTEMPT_SECONDS:
                return None  # still on the old network; comitup hasn't acted on the request yet
            self.been_online, self.offline_since, self.attempt = True, None, None
            if not configured:
                return None if self.showing == ("settings", "") else ("settings", "")
            return ("forecast", "") if self.showing or self.redraw else None

        if state == "CONNECTING" and self.attempt:
            self.attempt_seen = True
        if state != "HOTSPOT":
            return None  # joining, or comitup isn't answering
        if self.offline_since is None:
            self.offline_since = now

        if self.attempt:
            ssid, started = self.attempt
            if not self.attempt_seen and now - started < ATTEMPT_SECONDS:
                return None
            short = ssid if len(ssid) <= 18 else ssid[:17] + "…"
            wanted = ("join", f"Couldn't join {short}. Check the password and try again.")
        elif self.been_online:
            return None  # an outage; the forecast stays up, marked OFFLINE by the regular updates
        elif now - self.offline_since < setup_screen_delay(configured):
            return None
        elif self.showing and self.showing[0] == "join":
            return None  # keep an earlier "couldn't join" message
        else:
            wanted = ("join", "Can't find your saved Wi-Fi. Scan to set up here." if configured else "")
        return None if self.showing == wanted else wanted

    def drawn(self, what):
        self.showing = None if what[0] == "forecast" else what
        if what[0] == "forecast":
            self.redraw = False


class Monitor(threading.Thread):
    def __init__(self, comitup):
        super().__init__(daemon=True)
        self.comitup = comitup
        try:
            left_over = ws.SHOWN_PATH.read_text() == ws.SETUP_SHOWN  # still on the panel from before a restart
        except OSError:
            left_over = False
        self.decider = Decider(showing=("unknown", "") if left_over else None)
        self.lock = threading.Lock()

    def join_network(self, ssid, password):
        """Called by the page. Waits a moment so the page's answer reaches the phone before the hotspot closes."""
        with self.lock:
            self.decider.start_attempt(ssid, time.monotonic())
        threading.Timer(3, self.comitup.connect, (ssid, password)).start()

    def settings_changed(self):
        with self.lock:
            self.decider.redraw = True

    def run(self):
        while True:
            try:
                time.sleep(POLL_SECONDS if self.step() else RETRY_SECONDS)
            except Exception:
                log.exception("Setup monitor error; carrying on")
                time.sleep(RETRY_SECONDS)

    def step(self):
        """One round. False means something needs a retry after a pause."""
        state, _ = self.comitup.state()
        with self.lock:
            what = self.decider.next(state, settings.is_complete(), time.monotonic())
        if what is None:
            return True
        log.info("Drawing: %s %s", *what)
        if what[0] != "forecast":
            hold_updates(True)
        if not draw(what):
            return False
        if what[0] == "forecast":
            hold_updates(False)
        with self.lock:
            self.decider.drawn(what)
        return True


def hold_updates(hold):
    """While a setup screen is up, scheduled forecast updates leave the panel alone."""
    flag = Path(ws.SETUP_FLAG)
    if hold:
        flag.touch()
    elif flag.exists():
        flag.unlink()


def draw(what):
    """Draw in a separate process, so the panel's GPIO pins are free for the next scheduled update."""
    if what[0] == "forecast":
        command = [sys.executable, str(ws.ROOT / "weather_station.py"), "--force"]
    else:
        command = [sys.executable, "-m", "setup_page.screens", what[0], "--notice", what[1]]
    try:
        return subprocess.run(command, cwd=ws.ROOT, timeout=300).returncode == 0
    except subprocess.TimeoutExpired:
        log.error("Drawing took too long. Is the display connected?")
        return False
