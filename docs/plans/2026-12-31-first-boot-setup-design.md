# First-boot setup: design

Approved 2026-12-31. Goal: flash a card, scan a QR code, enter Wi-Fi and a ZIP code, see a forecast. No SSH, no keyboard, no API key.

## Decisions

| Question | Decision | Why |
| --- | --- | --- |
| How the software gets on the Pi | A prebuilt SD card image, one per display | Waveshare panels can't be detected, and the Pi needs the right driver before it can draw the setup QR code. So the display is chosen when flashing. |
| First display | Waveshare 7.3" (F), 7 colors, 800x480 | The (E) is a different panel: 6 colors, different ink order. It needs its own driver. |
| Joining Wi-Fi | [comitup](https://github.com/davesteele/comitup) runs the hotspot and captive portal; our page replaces its page | It already handles reconnecting, multiple networks, and falling back to the hotspot. |
| Location | ZIP code, looked up in a bundled table | The phone has no internet while on the Pi's hotspot. IP location can be the wrong city, and browsers block GPS on non-HTTPS pages. |
| Weather | Open-Meteo, plus National Weather Service alerts | Neither needs a key. |
| Daily summary | Written by the station from the hourly forecast | OpenWeather's text was ungrammatical ("a day of partly cloudy with rain"). |

## Setup flow

1. With no known Wi-Fi in range at startup, the panel shows a QR code that joins the hotspot, and a second one that opens the setup page. Black and white only, so one design works on every panel.
2. The page asks for Wi-Fi network, password, and ZIP code. It shows the place name ("Princeton, NJ") as the ZIP is typed.
3. The hotspot closes and the Pi joins the network. On failure, the QR screen returns and says why.
4. The panel goes straight to the forecast. The settings address is on the QR screen and the page's confirmation, which avoids an extra 30-second refresh.

Quiet hours use the time zone in the forecast response, so the page needs no root access to change the system clock.

## Changing settings later

- **Same Wi-Fi, new ZIP:** open `http://<hostname>.local` from any phone or computer on the same network. It's the setup page with the saved values filled in. Saving redraws the screen. One unprivileged service, `weather-setup`, serves the page in both cases and draws the QR screens.
- **Moved to a new place:** no known network, so the QR screen returns with the old ZIP filled in, ready to change.
- The page never shows the saved Wi-Fi password. Anyone on the same network can open it, which is acceptable for a weather display.

## More than one station

- `weather-identity.service` runs `identity.py` as root at startup. It derives a number from the Pi's serial, then sets the hotspot (`Weather-Setup-4821`), a random hotspot password, and, if the hostname is a stock one, the hostname (`weather-4821`). A reflashed card gets the same name back; a card moved to or copied for another Pi gets a new identity.
- The image must ship without `/var/lib/weather-station/identity.json`, so every card does this on first startup.
- A hostname the user chose is kept. If two stations share one, Avahi renames the second, and the page and screens show the name Avahi actually announces.
- The hotspot and hostname must differ, because comitup also announces the hotspot name as a `.local` address.

## Rules

- A Wi-Fi outage while running never replaces the forecast with the setup screen. Only a startup with no known network does.
- A cached forecast belongs to one location. After a location change it is ignored.
- comitup passes through its hotspot state on every normal startup, so the QR screen waits 60 seconds (15 before first setup).
- Drawing runs in its own process, so the panel's GPIO pins are free for scheduled updates.
- If alerts can't be fetched, unexpired alerts from the last fetch stay up.

## Build order

1. Done 2026-12-31: a Pi Zero 2 W can list networks while running its own hotspot (`tools/hotspot_scan_test.sh`).
2. Done, confirmed on the panel: Waveshare 7.3" (F) driver and layout.
3. Done: Open-Meteo, NWS alerts, and the generated summary; ZIP lookup.
4. Rehearsed on a Pi Zero 2 W with `tools/rehearse_setup.sh`: the QR screen appears, and a phone reaches the setup page. The page did not open by itself, so the screen now asks for both scans. Per-station names are written, not yet run on a Pi.
5. Move the nightly deep clean off the system clock, which the image can't know the time zone for. Then the image build in GitHub Actions, and an Imager list with one entry per display.
6. Off-site test.

## Known limits

- Networks with a sign-in page (hotels, schools) won't work. The Pi Zero W and Zero 2 W only see 2.4 GHz.
- Open-Meteo's free tier is for non-commercial use, and NWS alerts cover the US only.
- The OS image needs occasional rebuilds.
