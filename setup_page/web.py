"""The setup page: Wi-Fi and location over the hotspot, or location alone once on normal Wi-Fi."""
from urllib.parse import urlsplit

from flask import Flask, jsonify, redirect, render_template, request

from locations import find_zip

from . import network, settings


def place_name(place):
    return ", ".join(part for part in (place.city, place.state) if part)


def describe_location(values):
    """The saved location, for telling stations apart: "Princeton, NJ", or coordinates, or ""."""
    place = find_zip(values["zip"])
    if place:
        return place_name(place)
    return f"{values['latitude']}, {values['longitude']}" if values["latitude"] else ""


def check_location(form):
    """(values for config.ini, None) or (None, what to fix)."""
    units = form.get("units")
    if units not in ("imperial", "metric"):
        units = "imperial"
    zip_code = form.get("zip", "").strip()
    if zip_code:
        place = find_zip(zip_code)
        if place is None:
            return None, f"{zip_code} isn't a US ZIP code. Check the number."
        return {"zip": place.zip, "latitude": "", "longitude": "", "units": units}, None
    try:
        lat, lon = float(form.get("latitude", "")), float(form.get("longitude", ""))
    except ValueError:
        return None, "Enter your ZIP code."
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, "Latitude runs from -90 to 90, and longitude from -180 to 180."
    return {"zip": "", "latitude": lat, "longitude": lon, "units": units}, None


def check_wifi(form, networks):
    """What to fix, or None."""
    ssid, password = form.get("ssid", ""), form.get("password", "")
    if not ssid:
        return "Choose your Wi-Fi network."
    if password and not 8 <= len(password.encode()) <= 63:
        return "Wi-Fi passwords have 8 to 63 characters."
    if not password and any(n["ssid"] == ssid and n["locked"] for n in networks):
        return f"Enter the password for {ssid}."
    return None


def create_app(comitup, monitor):
    app = Flask(__name__)

    def setting_up():
        """True on the hotspot, where the page also asks for Wi-Fi."""
        return comitup.state()[0] == "HOTSPOT"

    def page(values, setup, error=None, status=200):
        networks = comitup.networks() if setup else []
        place = find_zip(values.get("zip", ""))
        return render_template("page.html", setup=setup, networks=networks, values=values, error=error,
                               station=network.station_name(), location=describe_location(settings.read()),
                               place=place_name(place) if place else ""), status

    @app.after_request
    def no_caching(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return page(settings.read(), setting_up())

    @app.get("/networks")
    def networks():
        return jsonify(comitup.networks())

    @app.get("/zip/<code>")
    def zip_lookup(code):
        place = find_zip(code)
        return jsonify(place=place_name(place) if place else None)

    @app.post("/save")
    def save():
        # Refuse forms submitted from other websites
        origin = request.headers.get("Origin")
        if origin and origin != "null" and urlsplit(origin).netloc != request.host:
            return "Open the station's own page to change its settings.", 403

        setup = setting_up()
        values, error = check_location(request.form)
        if setup and not error:
            error = check_wifi(request.form, comitup.networks())
        if error:
            return page(dict(request.form, password=""), setup, error, 400)

        settings.write(values)
        if setup:
            monitor.join_network(request.form["ssid"], request.form.get("password", ""))
        else:
            monitor.settings_changed()
        place = find_zip(values["zip"])
        return render_template("done.html", setup=setup, station=network.station_name(), ssid=request.form.get("ssid", ""),
                               place=place_name(place) if place else "your location",
                               address=network.settings_address())

    @app.errorhandler(404)
    def elsewhere(_):
        # Phones test for internet access with a page of their own; sending them here opens the setup page
        return redirect(network.HOTSPOT_ADDRESS + "/" if setting_up() else "/")

    return app
