"""Waveshare 7.3" e-Paper HAT (F) (800x480, 7 inks), via the bundled waveshare_epd driver.

The image arrives as a palette image already in the panel's ink order (black, white, green, blue,
red, yellow, orange), so it's packed as-is; the driver's own getbuffer() would re-match every color.
This is not the 7.3" (E), a six-color panel with a different ink order.
"""

BLACK, WHITE = 0, 1


def pack(image):
    """Two pixels per byte, left pixel in the high four bits."""
    pixels = image.tobytes()
    return [left << 4 | right for left, right in zip(pixels[::2], pixels[1::2])]


def show(image, deep_clean=False):
    from waveshare_epd import epd7in3f

    epd = epd7in3f.EPD()
    if image.size != (epd.width, epd.height):
        raise RuntimeError(f"The image is {image.width}x{image.height}; this panel needs {epd.width}x{epd.height}.")
    try:
        epd.init()
        if deep_clean:
            # Every refresh already cycles all the inks, so one pass each of black and white is enough
            for ink in (BLACK, WHITE):
                epd.Clear(ink << 4 | ink)
        epd.display(pack(image))
    finally:
        epd.sleep()  # cuts panel power; leaving it powered can damage the display
