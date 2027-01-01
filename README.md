# ePaper Weather Station

A small, always-on weather display you can mount anywhere. Every 15 minutes, a Raspberry Pi Zero fetches the forecast and draws it on an e-Paper screen (a Waveshare 3.52" or 7-color 7.3" HAT, a Pimoroni Inky wHAT, or the 7-color Pimoroni Inky Impression 5.7"): current conditions with icons, the days ahead, the hours ahead with temperature and rain, and any active weather warnings. E-paper holds its image with no power, so the screen stays readable between updates and through network outages.

<p>
  <img src="docs/preview.png" alt="Morning screen: partly cloudy, 48 degrees, rain likely this afternoon" width="49%">
  <img src="docs/preview-evening-alert.png" alt="Evening screen: thunderstorm with a severe thunderstorm warning banner" width="49%">
</p>

<p>
  <img src="docs/preview-inky.png" alt="The same screen on an Inky wHAT, with rain chance in red" width="49%">
  <img src="https://github.com/user-attachments/assets/b574e333-42d7-4eb8-a791-5b9926c1b199" alt="The original weather station mounted on a wall" width="49%">
</p>

<p>
  <img src="docs/preview-impression.png" alt="Inky Impression screen: details grid, 24-hour chart, and a 7-day outlook in color" width="49%">
  <img src="docs/preview-impression-evening-alert.png" alt="Inky Impression evening screen with a red severe thunderstorm warning banner" width="49%">
</p>

<p>
  <img src="docs/preview-waveshare-7in3f.png" alt="Waveshare 7.3-inch screen: a three-column details grid, 24-hour chart, and a 7-day outlook in color" width="60%">
</p>

No account or API key is needed. Forecasts come from [Open-Meteo](https://open-meteo.com) and US weather alerts from the [National Weather Service](https://www.weather.gov).

## What's on the screen

### Waveshare 3.52" and Inky wHAT

| Area | Shows |
| --- | --- |
| **Top left** | Current conditions icon, temperature, and feels-like. Before evening: today's high and low. After 6pm: tonight's low and overnight rain chance. |
| **Callouts** | Rain chance, wind, and UV, each shown only when it crosses a threshold you can set. On a calm day the line stays empty. |
| **Top right** | The next three days: icon, high, low, and rain chance when it's 10% or more. |
| **Middle** | The next 12 hours: a temperature line over shaded rain-chance bars, so you can see *when* it will rain, not only whether it will. |
| **Footer** | Sunrise and sunset, or "↓14° colder tomorrow" when tomorrow's high swings by 10° or more. A black banner replaces the footer for an active government weather alert, or when the station is offline. |

### Inky Impression 5.7" and Waveshare 7.3" (F)

The larger color screens have their own layout. It shows more of the forecast, and uses color to make it quicker to read.

| Area | Shows |
| --- | --- |
| **Top left** | Current conditions icon, temperature, feels-like, and description. Before evening: today's high and low. After 6pm: tonight's low. |
| **Top right** | A details grid: rain chance (on a blue badge from 20%) and amount, wind direction and speed with gusts (on an orange badge above your `wind` or `gusts` setting), UV index, humidity, pressure and its 3-hour trend, dew point with a comfort word, sunrise and sunset, and the moon phase. The wider Waveshare adds the length of the day. |
| **Middle** | The next **24 hours**: a temperature line, colored by temperature, over rain-chance bars, with the day name marking midnight. |
| **Lower** | The next **7 days**: icon, rain chance when it's 10% or more, and a bar from the low to the high on a scale shared across the week, so warm and cold spells stand out. |
| **Footer** | A sentence about the rest of the day, or tomorrow after 6pm ("Expect partly cloudy skies, with a chance of rain in the afternoon."), or "↓14° colder tomorrow" for a big swing. A red banner for active government weather alerts, with the alert's full name and when it ends; a black one when offline. |

On these panels, blue and green print dark, close to black, while yellow, orange, and red read as clearly colored. So the layout puts color into solid shapes (badges, bars, filled icons) rather than colored text, and each color has a fixed meaning:

| Color | Means |
| --- | --- |
| Blue, green, yellow, orange, red | Temperature, on a standard weather-map scale: 40°F and below, 41–59, 60–74, 75–84, 85 and up (metric: 4°C and below, 5–15, 16–23, 24–29, 30 and up). Used for the week's bars and the 24-hour line. |
| Blue | Rain: chart bars, the rain badge, and filled rain clouds |
| Yellow and orange | Sun: yellow discs with orange rays. A yellow bolt marks thunderstorms. |
| Red | Government weather alerts |
| Green, yellow, orange, red | The UV index badge: low, moderate, high, very high |

Every color is one of the panel's seven pure inks, so nothing is dithered. Colors look richer in bright, neutral light and at normal room temperature; this kind of panel loses saturation in the cold, roughly below 15°C / 60°F.

The station makes one forecast request and one alert request per update, about 200 a day in total. Open-Meteo is free for non-commercial use; see [its terms](https://open-meteo.com/en/terms) for anything else. Alerts cover the US only; elsewhere the banner stays off.

## What you need

| Part | Notes |
| --- | --- |
| Raspberry Pi Zero W or Zero 2 W | Any Pi with a 40-pin header and Wi-Fi works. |
| microSD card, 8 GB or larger | |
| A supported display (see below) | Plugs straight onto the GPIO header. |
| Case | Optional. The Adafruit Pi Zero case fits. |

### Supported displays

| Display | Resolution | Colors | `screen =` |
| --- | --- | --- | --- |
| [Waveshare 3.52" e-Paper HAT](https://www.waveshare.com/3.52inch-e-paper-hat.htm) | 360 × 240 | Black, white | `waveshare_3in52` |
| [Waveshare 7.3" e-Paper HAT (F)](https://www.waveshare.com/7.3inch-e-paper-hat-f.htm) | 800 × 480 | 7 colors | `waveshare_7in3f` |
| [Pimoroni Inky wHAT](https://shop.pimoroni.com/products/inky-what) | 400 × 300 | Black, white, and red or yellow (black-and-white also works) | `inky_what` |
| [Pimoroni Inky Impression 5.7"](https://shop.pimoroni.com/products/inky-impression-5-7) | 600 × 448 | 7 colors | `inky_impression_5in7` |

The Waveshare 7.3" also comes as a 6-color version, the (E). It needs a different driver and isn't supported yet, so check the letter on yours.

The Waveshare 3.52" and wHAT share one layout that scales to each screen; on the wHAT the extra height goes to the 12-hour chart, and on red or yellow boards the accent color marks rain, weather alerts, and big temperature swings. The Impression and the Waveshare 7.3" share the color layout (see above).

Color e-paper refreshes more slowly than black and white. Expect a longer flashing sequence on the wHAT, and about 30 seconds of color cycling on the 7-color screens. That's normal; it's how the panel sets each ink.

## Setup

### 1. Flash the SD card

1. In [Raspberry Pi Imager](https://www.raspberrypi.com/software/), choose **Raspberry Pi OS Lite**.
2. Open the OS customization settings. Set a hostname, username, and password, enter your Wi-Fi details, and enable SSH.
3. Write the card, put it in the Pi, attach the display, and power up. Give it a few minutes to join your network.

### 2. Install

SSH in, using the hostname you chose:

```sh
ssh your-username@your-hostname.local
```

Then run:

```sh
sudo apt install -y git
git clone https://github.com/Rocky56gh9/ePaper-Weather-Station.git
cd ePaper-Weather-Station
./install.sh
```

The installer:

- installs the Python packages from Raspberry Pi OS,
- asks which display is attached,
- enables SPI (and for Inky boards, I2C plus the `spi0-0cs` boot overlay, after backing up `config.txt`),
- installs Pimoroni's `inky` library into a project virtual environment when you use an Inky,
- asks for your ZIP code (or coordinates, outside the US) and units, and saves them to `config.ini`,
- schedules an update every 15 minutes and a deep clean at 1:10am,
- draws the first forecast.

If it just enabled SPI, it asks you to reboot first. The display then updates within 15 minutes.

Outside the US, enter coordinates instead of a ZIP code. To find them, right-click your location in Google Maps and click the numbers at the top of the menu to copy them.

### 3. Set up from a phone (optional)

This lets you change the location from a browser, and move the station to a new Wi-Fi network without a computer. It needs Raspberry Pi OS Bookworm or later.

```sh
./setup_page/install.sh
```

- **To change the location or units**, open `http://your-hostname.local` on the same Wi-Fi.
- **In a new place**, plug the station in. After about a minute without a Wi-Fi network it knows, the display shows two QR codes. Scan the first to join the station's own Wi-Fi, then the second to open the setup page. Your phone may warn that this Wi-Fi has no internet; stay connected. Choose your network, enter its password and your ZIP code, and the forecast appears in about two minutes.

<img src="docs/preview-setup.png" alt="Setup screen with two QR codes: join the station's Wi-Fi, then open the setup page" width="49%">

**More than one station:** each needs its own hostname. Choose different ones in Raspberry Pi Imager, such as `weather-kitchen` and `weather-office`. If you leave the stock `raspberrypi`, the installer renames the station to something like `weather-4821`, a number that belongs to that Pi. The settings page shows the station's name and location at the top. A copied SD card gets a new hotspot and password when it first starts in another Pi, and a new name unless you chose the name yourself.

A Wi-Fi outage never brings up the QR codes; the last forecast stays up. They appear only when the station starts and can't find a known network. It can't join networks that have a sign-in page, such as hotel Wi-Fi, and a Pi Zero only sees 2.4 GHz networks.

The hotspot and network switching are handled by [comitup](https://github.com/davesteele/comitup). Anyone on your Wi-Fi can open the settings page, but it never shows your Wi-Fi password. To try the page on your computer, run `pip install flask qrcode`, then `python3 -m setup_page --demo`.

## Settings

Edit `config.ini` with `nano config.ini`. Changes apply at the next update.

| Setting | Default | What it does |
| --- | --- | --- |
| `zip` | | US ZIP code. To move the station, change this line. |
| `latitude`, `longitude` | | Used only when `zip` is blank. |
| `screen` | `waveshare_3in52` | Which display is attached: `waveshare_3in52`, `waveshare_7in3f`, `inky_what`, or `inky_impression_5in7`. Rerun `./install.sh` after changing it. |
| `rotate` | `0` | `180` if the display is mounted upside down. |
| `units` | `imperial` | `imperial` (°F, mph) or `metric` (°C, m/s). |
| `quiet_hours` | `0-5` | Hours to leave the display alone, as start-end on a 24-hour clock, in the location's time zone. `23-6` works too. Leave blank to update around the clock. |
| `evening_starts` | `18` | Hour the top-left panel switches from today to tonight. |
| `wind`, `gusts` | 15 / 25 mph (7 / 11 m/s) | Show a wind callout at or above these speeds (on 7-color screens, the wind turns orange). |
| `uv_index` | `6` | Show a UV callout at or above this index. |
| `temp_swing` | 10°F (6°C) | Show "colder/warmer tomorrow" when tomorrow's high differs from today's by this much. |

## Using it

`install.sh` schedules the updates for you, so there's nothing to start by hand. Run these from the project folder (`cd ~/ePaper-Weather-Station`):

| Task | Command |
| --- | --- |
| Update the display now, even in quiet hours | `.venv/bin/python weather_station.py --force` |
| Clear ghosting manually | `.venv/bin/python weather_station.py --deep-clean` |
| View logs | `journalctl -t epaper-weather` |
| See the schedule | `crontab -l` (two lines ending in `# epaper-weather-station`) |
| Get the latest version | `git pull` |

**Which Python to use:** on an Inky display, the installer usually puts Pimoroni's `inky` library in a project virtual environment, `.venv`, and the commands above use its Python. If your project folder has no `.venv` (a Waveshare display, or an Inky whose library was already installed system-wide), use `python3` instead. `crontab -l` shows which one the schedule uses.

**When the network is down**, the station redraws its last good forecast under an **OFFLINE** banner that shows when that forecast was fetched. The hourly chart and day names stay correct as time passes, and it skips refreshes that wouldn't change anything.

**The nightly deep clean** cycles every pixel black and white twice to clear any faint ghosting, then draws the forecast. The 7-color screens already run a full cleaning cycle on every refresh, so their deep clean is a single pass, about two minutes in all. It runs at 1:10am even during quiet hours. Every regular update also does a full-screen refresh, so ghosting rarely builds up.

## Customizing the layout

Try layout changes on your computer first. No Pi needed:

```sh
pip install pillow requests flask qrcode
python3 weather_station.py --demo --preview preview.png
```

`--demo` renders a fixed moment from `sample_data.json`, and `--preview` saves the screen as a PNG. Add `--screen inky_what`, `--screen waveshare_7in3f`, or `--screen inky_impression_5in7` to preview another screen. Impression previews use the ink colors Pimoroni measured on a real panel, so they look as muted as the screen will.

Each screen is a profile in `displays/__init__.py` that names its size and layout:

| Layout | Screens | Notes |
| --- | --- | --- |
| `layouts/compact.py` | Waveshare 3.52", Inky wHAT | Positions written for 360 × 240 and scaled. Three palette colors: white, black, and an accent that black-and-white screens draw as black. |
| `layouts/impression.py` | Inky Impression 5.7", Waveshare 7.3" (F) | Positions written for a height of 448 and scaled; a wider screen gets a third details column. Seven palette colors in the panel's own ink order, so the driver sends them unchanged. |

Shared code (fonts, icons, the forecast resolved against the current time) is in `layouts/common.py`, and the wording of the summary sentence is in `layouts/summary.py`. To support a new screen, add a driver in `displays/`, a profile in `displays/__init__.py`, and either reuse a layout or write a new one. Icons come from the [Weather Icons](https://erikflowers.github.io/weather-icons/) font, where each icon is a character.

Run the tests after changes:

```sh
python3 -m unittest discover tests
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| ``isn't a US ZIP code this station knows`` | Check `zip` in `config.ini`. For a very new ZIP code, leave it blank and set `latitude` and `longitude`. |
| `No such file or directory: '/dev/spidev0.0'` | SPI is off. Run `sudo raspi-config nonint do_spi 0`, then reboot. |
| Display never changes | Check `journalctl -t epaper-weather` for errors, and confirm you're outside your quiet hours. Then check that the HAT is fully seated on all 40 pins. |
| The settings page doesn't open, or the QR codes don't appear | Check `journalctl -u weather-setup -u comitup`. |
| Your phone says it can't join the station's Wi-Fi | Scan the second code anyway; the phone may have joined. If the page doesn't open, choose the network in your phone's Wi-Fi settings and type the password shown on the display. |
| `config.ini not found` | Run `./install.sh`, or `cp config.example.ini config.ini` and edit it. |
| `No module named 'inky'` | You ran the station with the system `python3`, but `inky` is installed in the project's `.venv`. Use `.venv/bin/python weather_station.py` instead (see [Using it](#using-it)). |
| Inky: `Chip Select: (line 8, GPIO8) currently claimed by spi0 CS0` | Add `dtoverlay=spi0-0cs` to `/boot/firmware/config.txt` (or `/boot/config.txt` on older systems) and reboot. `install.sh` does this for you. |
| Inky: `No EEPROM detected!` | Check that I2C is on (`sudo raspi-config nonint do_i2c 0`) and the board is fully seated, then reboot. |
| `Found a 800x480 Inky, but screen = inky_impression_5in7 draws 600x448` | The board is a different Inky Impression size than `screen` says. Only the 5.7" is supported so far. |

## Project layout

```
weather_station.py   settings, caching, scheduling rules, and the display driver calls
weather_source.py    fetches the forecast and alerts
setup_page/          optional phone-based setup: QR screens, hotspot, and settings page
locations.py         ZIP code lookup, from data/us_zips.csv.gz
layouts/             one layout per screen family, plus shared drawing code
displays/            one driver per supported screen, and the screen profiles
install.sh           one-time setup on the Pi
config.example.ini   settings template (config.ini is created from it and git-ignored)
sample_data.json     fixed sample forecast for --demo and the tests
tests/               behavior tests; no hardware or network needed
waveshare_epd/       Waveshare's display drivers, unmodified (MIT, see file headers)
fonts/               DejaVu Sans and Weather Icons (free licenses, see fonts/LICENSE-*)
```

## License

MIT. See [LICENSE](LICENSE). The bundled Waveshare drivers and fonts keep their own licenses. ZIP code data is from [GeoNames](https://www.geonames.org), licensed under CC BY 4.0. Weather data is from [Open-Meteo](https://open-meteo.com), licensed under CC BY 4.0.
