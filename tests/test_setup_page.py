"""Tests for phone-based setup, with comitup and the display stubbed out."""
import re
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import weather_station as ws  # noqa: E402
from displays import SCREENS  # noqa: E402
from setup_page import identity, monitor, network, screens, settings, web  # noqa: E402


class TempConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for name, file in (("CONFIG_PATH", "config.ini"), ("CACHE_PATH", "cache.json"),
                           ("SHOWN_PATH", "shown"), ("SETUP_FLAG", "active"), ("LOCK_PATH", "lock")):
            patch = mock.patch.object(ws, name, self.tmp / file)
            patch.start()
            self.addCleanup(patch.stop)


class DeciderTests(unittest.TestCase):
    """What the panel shows as comitup's state changes. Times are in seconds."""

    def play(self, decider, steps, configured=True):
        """Feed (time, state) steps, treating every drawing as successful; return [(time, drawing)]."""
        drawn = []
        for now, state in steps:
            what = decider.next(state, configured, now)
            if what:
                drawn.append((now, what[0]))
                self.notice = what[1]
                decider.drawn(what)
        return drawn

    def test_normal_startup_draws_nothing(self):
        # comitup always passes through HOTSPOT before it joins a saved network
        steps = [(0, "HOTSPOT"), (2, "HOTSPOT"), (4, "CONNECTING"), (20, "CONNECTED"), (22, "CONNECTED")]
        self.assertEqual(self.play(monitor.Decider(), steps), [])

    def test_first_setup(self):
        d = monitor.Decider()
        self.assertEqual(self.play(d, [(0, "HOTSPOT"), (30, "HOTSPOT"), (60, "HOTSPOT")], configured=False), [(30, "join")])
        d.start_attempt("Home", 100)
        steps = [(101, "HOTSPOT"), (104, "CONNECTING"), (115, "CONNECTED"), (117, "CONNECTED")]
        self.assertEqual(self.play(d, steps), [(115, "forecast")])

    def test_new_place_waits_longer_than_a_normal_startup(self):
        steps = [(t, "HOTSPOT") for t in range(0, 121, 10)]
        self.assertEqual(self.play(monitor.Decider(), steps), [(monitor.setup_screen_delay(True), "join")])
        self.assertIn("Can't find your saved Wi-Fi", self.notice)

    def test_outage_keeps_the_forecast(self):
        steps = [(0, "CONNECTED"), (10, "HOTSPOT"), (500, "HOTSPOT"), (510, "CONNECTING"), (520, "HOTSPOT"), (9000, "HOTSPOT")]
        self.assertEqual(self.play(monitor.Decider(), steps), [])

    def test_wrong_password_says_so_once(self):
        d = monitor.Decider()
        self.play(d, [(0, "HOTSPOT"), (60, "HOTSPOT")])
        d.start_attempt("Home", 100)
        steps = [(102, "HOTSPOT"), (104, "CONNECTING"), (130, "HOTSPOT"), (132, "HOTSPOT"), (400, "CONNECTING"), (420, "HOTSPOT")]
        self.assertEqual(self.play(d, steps), [(130, "join")])
        self.assertIn("Couldn't join Home", self.notice)

    def test_connected_without_a_location(self):
        self.assertEqual(self.play(monitor.Decider(), [(0, "CONNECTED"), (2, "CONNECTED")], configured=False), [(0, "settings")])

    def test_saving_settings_redraws_once(self):
        d = monitor.Decider()
        d.redraw = True
        self.assertEqual(self.play(d, [(0, "CONNECTED"), (2, "CONNECTED")]), [(0, "forecast")])

    def test_setup_screen_left_from_before_a_restart_is_replaced(self):
        d = monitor.Decider(showing=("unknown", ""))
        self.assertEqual(self.play(d, [(0, "HOTSPOT"), (4, "CONNECTING"), (9, "CONNECTED")]), [(9, "forecast")])

    def test_comitup_not_answering(self):
        self.assertEqual(self.play(monitor.Decider(), [(0, None), (500, None)]), [])


class MonitorTests(TempConfig):
    def test_updates_are_held_until_the_forecast_is_back(self):
        settings.write({"zip": "08540"})
        ws.SHOWN_PATH.write_text(ws.SETUP_SHOWN)
        comitup = mock.Mock()
        m = monitor.Monitor(comitup)
        m.decider.offline_since = -1000
        with mock.patch.object(monitor, "draw", return_value=True) as draw:
            comitup.state.return_value = ("HOTSPOT", "")
            self.assertTrue(m.step())
            self.assertTrue(ws.SETUP_FLAG.exists())
            with mock.patch.object(ws, "run") as run:
                self.assertEqual(ws.main([]), 0)     # a scheduled update stays off the panel
                run.assert_not_called()
            comitup.state.return_value = ("CONNECTED", "Home")
            draw.return_value = False                # no internet yet: keep trying
            self.assertFalse(m.step())
            self.assertTrue(ws.SETUP_FLAG.exists())
            draw.return_value = True
            self.assertTrue(m.step())
            self.assertFalse(ws.SETUP_FLAG.exists())


class SettingsTests(TempConfig):
    def test_write_keeps_everything_else(self):
        example = settings.EXAMPLE_PATH.read_text()
        ws.CONFIG_PATH.write_text(example.replace("screen = waveshare_3in52", "screen = waveshare_7in3f"))
        self.assertFalse(settings.is_complete())
        settings.write({"zip": "98101", "latitude": "", "longitude": "", "units": "metric"})
        self.assertTrue(settings.is_complete())
        self.assertEqual(settings.screen(), ("waveshare_7in3f", 0))
        self.assertEqual(settings.read()["units"], "metric")
        self.assertEqual(ws.CONFIG_PATH.read_text().count("#"), example.count("#"))
        self.assertEqual(ws.CONFIG_PATH.stat().st_mode & 0o777, 0o600)

    def test_older_config_gains_a_location(self):
        ws.CONFIG_PATH.write_text("[openweather]\napi_key = x\nlatitude = 1\nlongitude = 2\n[display]\nwind = 20\n")
        self.assertEqual(settings.read()["latitude"], "1")
        settings.write({"zip": "08540", "units": "imperial"})
        cfg = ws.load_config(ws.CONFIG_PATH)
        self.assertEqual((cfg["lat"], cfg["thresholds"]["wind"]), (40.3666, 20))

    def test_quiet_hours_follow_the_location(self):
        settings.write({"zip": "98101"})
        cfg = ws.load_config(ws.CONFIG_PATH)
        now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        ws.save_cache(cfg, {"timezone": "America/Los_Angeles"}, now)
        self.assertEqual(ws.local_hour(cfg, now), 4)


class PageTests(TempConfig):
    def setUp(self):
        super().setUp()
        self.comitup, self.monitor = mock.Mock(), mock.Mock()
        self.comitup.state.return_value = ("HOTSPOT", "")
        self.comitup.networks.return_value = [{"ssid": "Home <2>", "locked": True}, {"ssid": "Cafe", "locked": False}]
        self.client = web.create_app(self.comitup, self.monitor).test_client()

    def save(self, **form):
        return self.client.post("/save", data={"zip": "08540", "units": "imperial", **form})

    def test_first_setup(self):
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("Home &lt;2&gt;", page)
        response = self.save(ssid="Home <2>", password="correct horse")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Princeton, NJ", response.get_data(as_text=True))
        self.monitor.join_network.assert_called_once_with("Home <2>", "correct horse")
        self.assertEqual(ws.load_config(ws.CONFIG_PATH)["lat"], 40.3666)

    def test_mistakes_change_nothing(self):
        for form in ({"ssid": ""}, {"ssid": "Home <2>"}, {"ssid": "Home <2>", "password": "short"},
                     {"ssid": "Cafe", "zip": "00000"}, {"ssid": "Cafe", "zip": ""},
                     {"ssid": "Cafe", "zip": "", "latitude": "nan", "longitude": "0"}):
            response = self.save(**form)
            self.assertEqual(response.status_code, 400, form)
            self.assertIn('role="alert"', response.get_data(as_text=True))
        self.monitor.join_network.assert_not_called()
        self.assertFalse(ws.CONFIG_PATH.exists())

    def test_password_is_never_sent_back(self):
        response = self.save(ssid="Home <2>", password="correct horse", zip="00000")
        self.assertNotIn("correct horse", response.get_data(as_text=True))

    def test_changing_location_later(self):
        self.comitup.state.return_value = ("CONNECTED", "Home")
        self.assertNotIn('name="password"', self.client.get("/").get_data(as_text=True))
        self.assertEqual(self.save(zip="98101").status_code, 200)
        self.monitor.settings_changed.assert_called_once()
        self.monitor.join_network.assert_not_called()

    def test_page_says_which_station_it_is(self):
        self.comitup.state.return_value = ("CONNECTED", "Home")
        settings.write({"zip": "98101"})
        with mock.patch.object(network, "station_name", return_value="weather-kitchen"):
            page = self.client.get("/").get_data(as_text=True)
            self.assertIn("<strong>weather-kitchen</strong>, showing Seattle, WA", page)
            # After a mistake, it still names the saved location, not the one just typed
            self.assertIn("showing Seattle, WA", self.save(zip="00000").get_data(as_text=True))
            self.assertIn("weather-kitchen", self.save(zip="08540").get_data(as_text=True))
        settings.write({"zip": "", "latitude": "51.51", "longitude": "-0.13"})
        self.assertIn("showing 51.51, -0.13", self.client.get("/").get_data(as_text=True))

    def test_outside_the_us(self):
        self.assertEqual(self.save(ssid="Cafe", zip="", latitude="51.51", longitude="-0.13", units="metric").status_code, 200)
        cfg = ws.load_config(ws.CONFIG_PATH)
        self.assertEqual((cfg["lat"], cfg["units"]), (51.51, "metric"))

    def test_phone_connectivity_checks_open_the_page(self):
        for path in ("/hotspot-detect.html", "/generate_204"):
            response = self.client.get(path)
            self.assertEqual((response.status_code, response.location), (302, "http://10.41.0.1/"))

    def test_other_websites_cannot_submit(self):
        response = self.client.post("/save", data={"zip": "98101"}, headers={"Origin": "http://example.com"})
        self.assertEqual(response.status_code, 403)

    def test_zip_lookup(self):
        self.assertEqual(self.client.get("/zip/08540").json, {"place": "Princeton, NJ"})
        self.assertEqual(self.client.get("/zip/00000").json, {"place": None})


class ScreenTests(unittest.TestCase):
    def test_every_display_gets_black_and_white_screens(self):
        for name, profile in SCREENS.items():
            for image in (screens.render_join(name, "Weather-123", "abcd2345", "http://weather.local", notice="x" * 200),
                          screens.render_settings(name, "http://weather.local", "192.168.1.23")):
                self.assertEqual(image.size, profile.size)
                self.assertLessEqual({ink for _, ink in image.getcolors()}, {0, 1})

    def test_wifi_code_escapes(self):
        self.assertEqual(screens.wifi_code("a;b", "p:w"), "WIFI:T:WPA;S:a\\;b;P:p\\:w;;")

    def test_settings_address(self):
        for hostname in ("weather", "weather.local", "weather.lan"):
            with mock.patch.object(network.socket, "gethostname", return_value=hostname):
                self.assertEqual(network.settings_address(), "http://weather.local")

    def test_address_uses_the_name_avahi_announces(self):
        with mock.patch.object(network, "bus_call", return_value="weather-2"):
            self.assertEqual(network.settings_address(), "http://weather-2.local")

    def test_nmcli_fallback(self):
        out = mock.Mock(stdout="WPA2:Home\\: upstairs\n--:\n:Cafe\nWPA2:Cafe\n")
        with mock.patch.object(network.subprocess, "run", return_value=out):
            self.assertEqual(network.nmcli_networks(), [{"ssid": "Home: upstairs", "locked": True},
                                                        {"ssid": "Cafe", "locked": False}])


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for folder in ("etc", "proc/device-tree"):
            (self.root / folder).mkdir(parents=True)
        (self.root / "etc/hosts").write_text("127.0.0.1\tlocalhost\n127.0.1.1\traspberrypi\n")

    def start(self, serial, hostname=None):
        """One startup in the Pi with this serial number; returns (hostname, comitup.conf, what changed)."""
        (self.root / "proc/device-tree/serial-number").write_text(serial + "\0")
        if hostname:
            (self.root / "etc/hostname").write_text(hostname + "\n")
        self.live = []
        changes = identity.update(self.root, self.live.append)
        return (self.root / "etc/hostname").read_text().strip(), (self.root / "etc/comitup.conf").read_text(), changes

    def test_stock_name_is_replaced_once(self):
        number = identity.unit_number("aaaa")
        name, conf, changes = self.start("aaaa", "raspberrypi")
        self.assertEqual((name, self.live), (f"weather-{number}", [f"weather-{number}"]))
        self.assertIn(f"127.0.1.1\tweather-{number}\n", (self.root / "etc/hosts").read_text())
        self.assertRegex(conf, rf"(?m)^ap_name: Weather-Setup-{number}\nap_password: [a-z2-9]{{8}}$")
        self.assertEqual(self.start("aaaa"), (name, conf, []))  # later startups change nothing

    def test_chosen_name_is_kept(self):
        self.assertEqual(self.start("aaaa", "weather")[0], "weather")
        self.assertEqual(self.start("bbbb")[0], "weather")

    def test_copied_card_gets_its_own_identity(self):
        name, conf, _ = self.start("aaaa", "raspberrypi")
        other_name, other_conf, _ = self.start("bbbb")
        self.assertNotEqual(name, other_name)
        password = re.compile("ap_password: (.*)")
        self.assertNotEqual(password.search(conf).group(1), password.search(other_conf).group(1))

    def test_names_are_stable_and_spread_out(self):
        numbers = [identity.unit_number(f"{i:016x}") for i in range(50)]
        self.assertEqual(numbers, [identity.unit_number(f"{i:016x}") for i in range(50)])
        self.assertGreater(len(set(numbers)), 45)
        self.assertTrue(all(1000 <= n <= 9999 for n in numbers))

    def test_no_serial_changes_nothing(self):
        with self.assertRaises(SystemExit):
            identity.update(self.root)
        self.assertFalse((self.root / "etc/comitup.conf").exists())


if __name__ == "__main__":
    unittest.main()
