#!/usr/bin/env bash
# Can this Pi list nearby Wi-Fi networks while it runs its own hotspot? The planned setup page needs to.
#
# Wi-Fi (and SSH) drops for about a minute, so run it detached, then reconnect and read the log:
#   sudo systemd-run --unit=hotspot-test bash "$PWD/tools/hotspot_scan_test.sh"
#   cat /var/tmp/hotspot-scan.log
# If the Pi doesn't come back within a few minutes, power-cycle it; the test hotspot never starts by itself.
exec >/var/tmp/hotspot-scan.log 2>&1
set -u
name=hotspot-scan-test
original="$(nmcli -g GENERAL.CONNECTION device show wlan0)"

restore() {
    nmcli connection delete "$name"
    nmcli connection up "$original"
    echo "== Finished"
}
trap restore EXIT

tr -d '\0' </proc/device-tree/model; echo
echo "== Networks seen normally"
nmcli -f SSID,CHAN,SIGNAL device wifi list ifname wlan0 --rescan yes

echo "== Starting hotspot"
nmcli device wifi hotspot ifname wlan0 con-name "$name" ssid Weather-test password weather-test || exit 1
nmcli connection modify "$name" connection.autoconnect no
sleep 10

echo "== Networks seen while the hotspot runs (NetworkManager)"
nmcli -f SSID,CHAN,SIGNAL device wifi list ifname wlan0 --rescan yes
echo "== Networks seen while the hotspot runs (iw)"
iw dev wlan0 scan ap-force | grep -E "SSID:|failed"
