"""python3 -m setup_page           the service, on port 80 (see install.sh)
python3 -m setup_page --demo    try the page on any computer at http://localhost:8080; changes nothing
"""
import logging
import sys

from .monitor import Monitor
from .network import Comitup
from .web import create_app


class DemoComitup:
    """Acts like a station waiting to be set up, then like one on Wi-Fi once a network is joined."""

    def __init__(self):
        self.joined = ""

    def state(self):
        return ("CONNECTED", self.joined) if self.joined else ("HOTSPOT", "Weather-Setup-4821")

    def networks(self):
        return [{"ssid": "Maple Street", "locked": True}, {"ssid": "Library Guest", "locked": False}]

    def connect(self, ssid, password):
        self.joined = ssid


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if "--demo" in sys.argv[1:]:
        import tempfile
        from pathlib import Path

        import weather_station as ws
        ws.CONFIG_PATH = Path(tempfile.mkdtemp()) / "config.ini"
        comitup = DemoComitup()
        create_app(comitup, Monitor(comitup)).run(host="127.0.0.1", port=8080)
        return
    logging.getLogger("werkzeug").setLevel(logging.WARNING)  # no log line per page view
    comitup = Comitup()
    monitor = Monitor(comitup)
    monitor.start()
    create_app(comitup, monitor).run(host="0.0.0.0", port=80, threaded=True)


main()
