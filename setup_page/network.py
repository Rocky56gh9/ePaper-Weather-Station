"""The little this package needs from comitup, over D-Bus."""
import logging
import re
import socket
import subprocess
import threading
from pathlib import Path

HOTSPOT_ADDRESS = "http://10.41.0.1"  # fixed by comitup
COMITUP_CONF = Path("/etc/comitup.conf")
BUS_NAME, BUS_PATH = "com.github.davesteele.comitup", "/com/github/davesteele/comitup"

log = logging.getLogger("setup_page")


bus_lock = threading.Lock()  # the web server and the monitor share one bus connection


def bus_call(name, path, interface, method, *args):
    import dbus
    with bus_lock:
        # Look the service up every time, so a restart of it doesn't leave a dead reference
        service = dbus.SystemBus().get_object(name, path, introspect=False)
        return getattr(dbus.Interface(service, interface), method)(*args, timeout=20)


class Comitup:
    def call(self, method, *args):
        return bus_call(BUS_NAME, BUS_PATH, BUS_NAME, method, *args)

    def state(self):
        """("HOTSPOT" | "CONNECTING" | "CONNECTED", network name), or (None, "") if comitup isn't answering."""
        try:
            state, connection = self.call("state")
            return str(state), str(connection)
        except Exception as e:  # dbus's exceptions can't be named without importing dbus
            log.warning("comitup isn't answering (%s).", type(e).__name__)
            return None, ""

    def networks(self):
        """[{"ssid", "locked"}], strongest first."""
        try:
            found = [{"ssid": str(p["ssid"]), "locked": str(p["security"]) == "encrypted"}
                     for p in self.call("access_points")]
        except Exception as e:
            log.warning("comitup couldn't list networks (%s).", type(e).__name__)
            found = []
        return found or nmcli_networks()

    def connect(self, ssid, password):
        self.call("connect", ssid, password)

    def hotspot(self):
        """(name, password) of this station's own hotspot."""
        return str(self.call("get_info")["apname"]), hotspot_password()


def hotspot_password():
    match = re.search(r"^\s*ap_password\s*[:=]\s*(\S+)", COMITUP_CONF.read_text(), re.M)
    return match.group(1) if match else ""


def nmcli_networks():
    """NetworkManager's list, for when comitup's scan comes back empty."""
    try:
        out = subprocess.run(["nmcli", "-t", "-f", "SECURITY,SSID", "device", "wifi", "list"],
                             capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    found = {}
    for line in out.splitlines():
        security, _, ssid = line.partition(":")
        ssid = re.sub(r"\\(.)", r"\1", ssid)  # nmcli escapes colons and backslashes
        if ssid:
            found.setdefault(ssid, {"ssid": ssid, "locked": security not in ("", "--")})
    return list(found.values())


def station_name():
    """This station's name on the network. Avahi, which announces it, adds a number ("weather-2") when
    another device already has the name, so ask it rather than trusting the hostname."""
    try:
        return str(bus_call("org.freedesktop.Avahi", "/", "org.freedesktop.Avahi.Server", "GetHostName"))
    except Exception as e:  # dbus's exceptions can't be named without importing dbus
        log.warning("Avahi isn't answering (%s); using the hostname.", type(e).__name__)
        return socket.gethostname().split(".")[0]


def settings_address():
    """Where the page is once the station is on normal Wi-Fi."""
    return f"http://{station_name()}.local"


def ip_address():
    """This machine's address on the network, for phones that can't open .local names."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # sends nothing; it only picks the outgoing interface
            return s.getsockname()[0]
        except OSError:
            return ""
