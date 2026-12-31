"""A one-sentence description of a day, written from its hourly forecast:

    Expect partly cloudy skies, with a chance of rain in the afternoon.
"""
# (first hour, name); each part of the day runs until the next one starts
PARTS = ((0, "before dawn"), (6, "in the morning"), (12, "in the afternoon"), (18, "in the evening"))
DAYTIME = range(6, 21)      # hours that decide how the sky is described
WET_CHANCE = 0.3            # an hour counts as wet from this chance of precipitation


def likelihood(pop, kind):
    """How sure the sentence sounds about rain or snow, given its highest hourly chance (0 to 1)."""
    if pop < 0.6:
        return f"a chance of {kind}"
    return kind


def sky_words(clouds):
    """Average cloud cover in percent -> an adjective that reads correctly before "skies"."""
    for limit, words in ((15, "clear"), (40, "mostly clear"), (70, "partly cloudy"), (90, "mostly cloudy")):
        if clouds < limit:
            return words
    return "cloudy"


def precipitation(hour):
    """What falls during a wet hour, or None if its condition code is dry (possible at lower chances)."""
    code = hour["weather"][0]["id"]
    if code < 300:
        return "thunderstorms"
    if code < 400:
        return "drizzle"
    if code == 511:
        return "freezing rain"
    if 520 <= code < 600:
        return "showers"
    if code < 600:
        return "rain"
    if code < 700:
        return "snow"
    return None


# When a day has several kinds, name the one that matters most
PRIORITY = ("thunderstorms", "freezing rain", "snow", "rain", "showers", "drizzle")


def timing(wet, all_parts):
    """wet and all_parts are indexes into PARTS: when it's wet, and what's left of the day."""
    if len(wet) > 2 and len(wet) >= len(all_parts) - 1:
        return "through much of the day"
    names = [PARTS[i][1] for i in wet]
    if len(names) == 1:
        return names[0]
    # "in the morning and afternoon", without repeating "in the"
    rest = [name.replace("in the ", "") if names[0].startswith("in the ") else name for name in names[1:]]
    return ", ".join([names[0]] + rest[:-1]) + " and " + rest[-1]


def summarize(hours, local):
    """Describe one day. hours are that day's remaining One Call hourly entries; local maps epoch
    seconds to a local datetime. Returns "" when there are no hours to describe."""
    if not hours:
        return ""

    def part_of(hour):
        return max(i for i, (start, _) in enumerate(PARTS) if start <= local(hour["dt"]).hour)

    daytime = [h for h in hours if local(h["dt"]).hour in DAYTIME] or hours
    foggy = sum(700 <= h["weather"][0]["id"] < 800 for h in daytime)
    if foggy > len(daytime) / 2:
        sky = "fog"
    else:
        sky = sky_words(sum(h.get("clouds", 0) for h in daytime) / len(daytime)) + " skies"

    wet = [h for h in hours if h.get("pop", 0) >= WET_CHANCE]
    if not wet:
        return f"Expect {sky}."
    kinds = {precipitation(h) for h in wet} - {None}
    kind = next((k for k in PRIORITY if k in kinds), "precipitation")
    # Time and likelihood describe the named kind, not lighter precipitation around it
    named = [h for h in wet if precipitation(h) == kind] or wet
    when = timing(sorted({part_of(h) for h in named}), sorted({part_of(h) for h in hours}))
    return f"Expect {sky}, with {likelihood(max(h['pop'] for h in named), kind)} {when}."
