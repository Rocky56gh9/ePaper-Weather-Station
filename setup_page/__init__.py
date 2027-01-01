"""Phone-based setup: a QR code on the e-Paper, a Wi-Fi hotspot, and a web page.

comitup (https://github.com/davesteele/comitup) runs the hotspot and joins networks. This package runs
beside it as one unprivileged service, `python -m setup_page`:

    monitor.py   follows comitup's state and decides what the panel should show
    screens.py   draws the QR screens; runs as its own process, so the panel's pins are released after
    web.py       the page, for first setup over the hotspot and for later changes over normal Wi-Fi
    network.py   talks to comitup
    settings.py  reads and writes config.ini
    identity.py  gives each Pi its own name, hotspot, and password; the only part that runs as root
"""
