#!/usr/bin/env bash
# Rehearse setting up in a new place, at home. Hides your saved Wi-Fi so the station can't find it, which
# brings up the QR codes. Run it detached, because SSH drops:
#   sudo systemd-run --unit=rehearsal bash "$PWD/tools/rehearse_setup.sh"
#   cat /var/tmp/rehearsal.log
# If you haven't joined a network through the page within 15 minutes, your saved Wi-Fi comes back.
exec >/var/tmp/rehearsal.log 2>&1
set -u
minutes=15

connected() { [ "$(nmcli -g GENERAL.STATE device show wlan0 | cut -d' ' -f1)" = 100 ] &&
              [ "$(nmcli -g 802-11-wireless.mode connection show "$(nmcli -g GENERAL.CONNECTION device show wlan0)")" != ap ]; }

connected || { echo "Not on Wi-Fi now, so there's nothing to hide."; exit 1; }
name="$(nmcli -g GENERAL.CONNECTION device show wlan0)"
uuid="$(nmcli -g connection.uuid connection show "$name")"
ssid="$(nmcli -g 802-11-wireless.ssid connection show "$uuid")"

restore() {
    if connected; then
        echo "$(date +%T) Joined a network through the page. Removing the hidden copy of the old one."
        nmcli connection delete "$uuid"
    else
        echo "$(date +%T) Restoring $ssid."
        nmcli connection modify "$uuid" 802-11-wireless.ssid "$ssid"
        systemctl restart comitup weather-setup
    fi
}

echo "$(date +%T) Hiding $ssid"
nmcli connection modify "$uuid" 802-11-wireless.ssid "hidden-for-rehearsal" || exit 1
trap restore EXIT
nmcli connection down "$uuid"
systemctl restart comitup weather-setup
sleep 60  # let the hotspot come up, so the check below can't mistake the old connection for a new one
for _ in $(seq $((minutes * 6 - 6))); do
    connected && break
    sleep 10
done
