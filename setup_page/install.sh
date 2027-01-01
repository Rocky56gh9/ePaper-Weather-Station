#!/usr/bin/env bash
# Add phone-based setup to a station that install.sh has already set up. Safe to re-run.
# Needs Raspberry Pi OS Bookworm or later. Saved Wi-Fi networks are kept.
set -euo pipefail

DIR="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$DIR"
[ -f config.ini ] || { echo "Run ./install.sh first." >&2; exit 1; }
[ "$(id -u)" -ne 0 ] || { echo "Run this as your normal user, not with sudo." >&2; exit 1; }
python="$(command -v python3)"
[ -x .venv/bin/python ] && python="$DIR/.venv/bin/python"

echo "==> Installing comitup, Flask, and the QR code library"
# Masked while it installs, so it doesn't start with its default, password-free hotspot
sudo systemctl mask --quiet comitup.service
trap 'sudo systemctl unmask --quiet comitup.service' EXIT
sudo apt-get update -qq
sudo apt-get install -y comitup python3-dbus python3-flask python3-qrcode

echo "==> Naming this station and its hotspot"
# A root-owned copy, so nothing running as your user can change what runs as root at startup
sudo install -D -m 644 setup_page/identity.py /usr/local/lib/weather-station/identity.py
sudo tee /etc/systemd/system/weather-identity.service >/dev/null <<EOF
[Unit]
Description=Give this weather station its own name and hotspot
After=cloud-init-local.service
Before=NetworkManager.service avahi-daemon.service comitup.service weather-setup.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/python3 -I /usr/local/lib/weather-station/identity.py

[Install]
WantedBy=multi-user.target
EOF
old_name="$(hostname)"
sudo /usr/bin/python3 -I /usr/local/lib/weather-station/identity.py
[ "$(hostname)" = "$old_name" ] || sudo systemctl restart avahi-daemon.service

echo "==> Installing the setup page service"
groups=()
for group in spi gpio i2c; do
    getent group "$group" >/dev/null && groups+=("$group")
done
sudo tee /etc/systemd/system/weather-setup.service >/dev/null <<EOF
[Unit]
Description=Weather station setup page
Wants=comitup.service
After=comitup.service

[Service]
User=$(id -un)
SupplementaryGroups=${groups[*]}
WorkingDirectory=$DIR
ExecStart="$python" -m setup_page
AmbientCapabilities=CAP_NET_BIND_SERVICE
RuntimeDirectory=weather-setup
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
# comitup starts and stops its own web page by this name; weather-setup.service replaces that page
sudo tee /etc/systemd/system/comitup-web.service >/dev/null <<EOF
[Unit]
Description=Replaced by weather-setup.service

[Service]
Type=oneshot
ExecStart=/bin/true
EOF

trap - EXIT
sudo systemctl unmask --quiet comitup.service
sudo systemctl daemon-reload
sudo systemctl enable --quiet weather-identity.service comitup.service weather-setup.service
echo "==> Starting. If this is an SSH session over Wi-Fi, it may pause for a few seconds."
sudo systemctl restart comitup.service weather-setup.service

echo
echo "Done. Change settings any time at http://$(hostname).local"
if [ "$(hostname)" != "$old_name" ]; then
    echo "This station is now called $(hostname). Use that name for SSH too: ssh $(id -un)@$(hostname).local"
fi
echo "With no known Wi-Fi at startup, the display shows QR codes for setting up a new network."
echo "Logs: journalctl -u weather-setup -u comitup"
