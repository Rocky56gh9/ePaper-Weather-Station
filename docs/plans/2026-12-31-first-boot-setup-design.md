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
4. The Pi sets its system time zone from the forecast response, because quiet hours and cron use the system clock.
5. The panel shows the settings address, then the first forecast.

## Changing settings later

- **Same Wi-Fi, new ZIP:** open `http://weather-123.local` from any phone or computer on the same network. It's the setup page with the saved values filled in. Saving redraws the screen. comitup's `web_service` option starts this page whenever the Pi is on normal Wi-Fi.
- **Moved to a new place:** no known network, so the QR screen returns with the old ZIP filled in, ready to change.
- The page never shows the saved Wi-Fi password. Anyone on the same network can open it, which is acceptable for a weather display.

## Rules

- A Wi-Fi outage while running never replaces the forecast with the setup screen. Only a startup with no known network does.
- A cached forecast belongs to one location. After a location change it is ignored.
- If alerts can't be fetched, unexpired alerts from the last fetch stay up.

## Build order

1. Test on a real Pi that comitup can list networks while running its own hotspot on one radio. If not, scan before starting the hotspot.
2. Waveshare 7.3" (F) driver and layout.
3. Open-Meteo, NWS alerts, and the generated summary; ZIP lookup.
4. Setup and settings page, QR screens, time zone.
5. Image build in GitHub Actions, and an Imager list with one entry per display.
6. Off-site test.

## Known limits

- Networks with a sign-in page (hotels, schools) won't work. The Pi Zero W and Zero 2 W only see 2.4 GHz.
- Open-Meteo's free tier is for non-commercial use, and NWS alerts cover the US only.
- The OS image needs occasional rebuilds.
