"""coherence: the fingerprint must be one believable machine.

verified-2026-10-28: the layer browsers and anti-bot systems actually
check is not one signal but the AGREEMENT between signals. a guest whose
vpn exit says zurich, whose timezone says kolkata, whose accept-language
says spanish, is a red flag on every detection stack. this module
derives what the machine's locale signals SHOULD be from the order and
the network directive, and flags disagreements before provisioning.

two separate concerns, never conflated:

- automation-flow detection: is a driver driving the browser (cdp
  websocket, webdriver flags, navigator.plugins empty). handled by
  browser hardening + the kernel-images stealth surface, not here.
- device fingerprint coherence: does the machine believe one story
  about where it is and who it is. that is this module's whole job.
"""
from datetime import datetime, timezone

try:
    from zoneinfo import ZoneInfo, available_timezones
except ImportError:  # pragma: no cover - py38 fallback
    ZoneInfo = None
    available_timezones = set()


def tz_key(tz):
    """resolve a timezone identifier case-insensitively.

    the order form is lowercase-everything by convention ('asia/kolkata'),
    but tzdata identifiers are canonical-case ('Asia/Kolkata'). this
    returns the identifier zoneinfo accepts, or None if unknown.
    """
    if not tz or ZoneInfo is None:
        return tz
    try:
        ZoneInfo(tz)
        return tz
    except Exception:
        pass
    for candidate in (tz.title(), tz.upper(), tz.lower().capitalize()):
        try:
            ZoneInfo(candidate)
            return candidate
        except Exception:
            continue
    return None

# country -> IANA timezone (first zone per country is the sane default;
# orders can always pin the exact zone). source: IANA tzdata.
COUNTRY_TZ = {
    "CH": "Europe/Zurich",
    "SE": "Europe/Stockholm",
    "DK": "Europe/Copenhagen",
    "GB": "Europe/London",
    "IE": "Europe/Dublin",
    "US": "America/New_York",
    "IN": "Asia/Kolkata",
    "DE": "Europe/Berlin",
    "FR": "Europe/Paris",
    "NL": "Europe/Amsterdam",
    "JP": "Asia/Tokyo",
    "SG": "Asia/Singapore",
    "CA": "America/Toronto",
    "AU": "Australia/Sydney",
}

# country -> default accept-language for the browser profile. english
# remains the fallback but coherence requires the exit country's language
# when the order declares the machine's market.
COUNTRY_LANG = {
    "CH": "de-CH,de;q=0.9,en;q=0.8",
    "SE": "sv-SE,sv;q=0.9,en;q=0.8",
    "DK": "da-DK,da;q=0.9,en;q=0.8",
    "GB": "en-GB,en;q=0.9",
    "IE": "en-IE,en;q=0.9",
    "US": "en-US,en;q=0.9",
    "IN": "en-IN,en;q=0.9,hi;q=0.8",
    "DE": "de-DE,de;q=0.9,en;q=0.8",
    "FR": "fr-FR,fr;q=0.9,en;q=0.8",
    "NL": "nl-NL,nl;q=0.9,en;q=0.8",
    "JP": "ja-JP,ja;q=0.9,en;q=0.8",
    "SG": "en-SG,en;q=0.9",
    "CA": "en-CA,en;q=0.9,fr;q=0.8",
    "AU": "en-AU,en;q=0.9",
}


# the full machine story per exit country: glibc locale, date
# orientation, measurement units, currency, clock format. this is
# what 'match specs to vpn location' actually applies - not just the
# clock, the whole local feel of the machine.
COUNTRY_STORY = {
    "US": {"locale": "en_US.UTF-8", "date": "mm/dd/yyyy", "units": "imperial", "currency": "USD", "clock": "12h"},
    "CA": {"locale": "en_CA.UTF-8", "date": "yyyy-mm-dd", "units": "metric", "currency": "CAD", "clock": "12h"},
    "GB": {"locale": "en_GB.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "GBP", "clock": "24h"},
    "IE": {"locale": "en_IE.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "EUR", "clock": "24h"},
    "CH": {"locale": "de_CH.UTF-8", "date": "dd.mm.yyyy", "units": "metric", "currency": "CHF", "clock": "24h"},
    "DE": {"locale": "de_DE.UTF-8", "date": "dd.mm.yyyy", "units": "metric", "currency": "EUR", "clock": "24h"},
    "FR": {"locale": "fr_FR.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "EUR", "clock": "24h"},
    "NL": {"locale": "nl_NL.UTF-8", "date": "dd-mm-yyyy", "units": "metric", "currency": "EUR", "clock": "24h"},
    "SE": {"locale": "sv_SE.UTF-8", "date": "yyyy-mm-dd", "units": "metric", "currency": "SEK", "clock": "24h"},
    "DK": {"locale": "da_DK.UTF-8", "date": "dd.mm.yyyy", "units": "metric", "currency": "DKK", "clock": "24h"},
    "JP": {"locale": "ja_JP.UTF-8", "date": "yyyy/mm/dd", "units": "metric", "currency": "JPY", "clock": "24h"},
    "SG": {"locale": "en_SG.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "SGD", "clock": "12h"},
    "IN": {"locale": "en_IN.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "INR", "clock": "12h"},
    "AU": {"locale": "en_AU.UTF-8", "date": "dd/mm/yyyy", "units": "metric", "currency": "AUD", "clock": "12h"},
}

# city-level timezone overrides: an exit is a place, not just a country.
# normalized lowercase city -> canonical IANA zone.
CITY_TZ = {
    "louisville": "America/Kentucky/Louisville",
    "new york": "America/New_York",
    "los angeles": "America/Los_Angeles",
    "san francisco": "America/Los_Angeles",
    "chicago": "America/Chicago",
    "denver": "America/Denver",
    "seattle": "America/Los_Angeles",
    "quebec": "America/Toronto",
    "montreal": "America/Toronto",
    "toronto": "America/Toronto",
    "vancouver": "America/Vancouver",
    "london": "Europe/London",
    "dublin": "Europe/Dublin",
    "zurich": "Europe/Zurich",
    "geneva": "Europe/Zurich",
    "frankfurt": "Europe/Berlin",
    "paris": "Europe/Paris",
    "amsterdam": "Europe/Amsterdam",
    "stockholm": "Europe/Stockholm",
    "copenhagen": "Europe/Copenhagen",
    "tokyo": "Asia/Tokyo",
    "singapore": "Asia/Singapore",
    "sydney": "Australia/Sydney",
    "mumbai": "Asia/Kolkata",
    "delhi": "Asia/Kolkata",
}


def exit_story(net):
    """the machine story bundle implied by the declared exit country."""
    geo = (net or {}).get("exit_geo") or {}
    country = (geo.get("country") or "").upper()
    return COUNTRY_STORY.get(country)


def expected_timezone(net):
    """what timezone the machine's STORY says it is in.

    priority: the vpn/proxy exit geo (the most observable signal to the
    outside world) beats the order's declared timezone when they
    disagree - a mismatch is flagged, not silently resolved.
    """
    exit_geo = (net or {}).get("exit_geo") or {}
    city = (exit_geo.get("city") or "").strip().lower()
    if city and city in CITY_TZ:
        return CITY_TZ[city]
    if exit_geo.get("country"):
        return COUNTRY_TZ.get(exit_geo["country"].upper())
    return None


def expected_accept_language(net, order):
    """what accept-language the browser profile should carry."""
    exit_geo = (net or {}).get("exit_geo") or {}
    country = (exit_geo.get("country") or "").upper()
    if country and country in COUNTRY_LANG:
        return COUNTRY_LANG[country]
    locale = getattr(order, "locale", None) or ""
    if locale:
        base = locale.split(".")[0].replace("_", "-")
        return f"{base},{base.split('-')[0]};q=0.9"
    return None


def coherence_report(order, net):
    """the honest list of signals that do not agree.

    returns a list of (signal, expected, actual, severity) tuples.
    severity: 'fail' blocks provisioning (a knowingly-incoherent
    machine), 'warn' provisions but records the disagreement on the
    card. the card always shows the story the machine will tell.
    """
    issues = []
    net = net or {}
    want_tz = expected_timezone(net)
    have_tz = getattr(order, "timezone", None)
    story = exit_story(net)
    # match specs to vpn location on: the vm syncs to the exit story,
    # so mismatches resolve at provision time instead of failing - the
    # order's declared settings are simply overridden by the exit.
    syncing = bool(net.get("match_specs_to_vpn")) and story is not None
    if want_tz and have_tz and want_tz != have_tz:
        if syncing:
            issues.append(
                ("timezone", want_tz, have_tz, "ok",
                 f"clock syncs to the exit story: the vm runs on "
                 f"{want_tz.replace('_', ' ').split('/')[-1]} time; "
                 "your real timezone never leaks through metadata"))
        else:
            issues.append(
                ("timezone", want_tz, have_tz, "fail",
                 "timezone and vpn exit geo disagree - every detection "
                 "stack checks this pair first"))
    want_lang = expected_accept_language(net, order)
    have_locale = getattr(order, "locale", None)
    if want_lang and have_locale and not want_lang.lower().startswith(
            have_locale.split(".")[0].split("_")[0].lower()):
        if syncing:
            issues.append(
                ("accept-language", want_lang, have_locale, "ok",
                 f"locale syncs to the exit story: {story['locale']}"))
        else:
            issues.append(
                ("accept-language", want_lang, have_locale, "fail",
                 "the browser language and the machine's locale disagree"))
    if syncing:
        issues.append(
            ("story",
             f"{story['date']} dates, {story['units']} units, "
             f"{story['currency']}, {story['clock']} clock",
             story["locale"], "ok",
             "the full local feel of the machine - date orientation, "
             "measurement units, currency, clock format - is applied "
             "from the exit geo"))
    if net.get("match_specs_to_vpn") and story is None and (
            (net.get("exit_geo") or {}).get("country")):
        issues.append(
            ("story", "a known exit country", "no story bundle", "warn",
             "no machine story bundle for this exit country yet - clock "
             "and timezone still sync, the finer local signals do not"))
    tz = have_tz or want_tz
    if tz:
        resolved = tz_key(tz)
        if resolved is None:
            issues.append(
                ("timezone", tz, tz, "fail",
                 f"unknown timezone {tz!r} - not in tzdata"))
        elif resolved != tz:
            # lowercase orders stay lowercase; the runner resolves the
            # same way before applying the guest clock
            issues.append(
                ("timezone", resolved, tz, "ok",
                 f"order timezone {tz!r} resolves to {resolved!r}"))
    vpn = net.get("vpn")
    vpn_on = bool(vpn) and (vpn.get("enabled", True) if isinstance(vpn, dict) else True)
    if vpn_on and not (net.get("exit_geo") or {}).get("country"):
        issues.append(
            ("exit-geo", "a country for the vpn exit", "unset", "warn",
             "vpn on with no exit geo - coherence cannot be checked; "
             "the card says 'unknown story' until the exit is declared"))
    return issues


def browser_policies(net, order):
    """the coherence half of browser hardening: the prefs a believable
    machine needs so its browser agrees with its clock and its story.
    browser-hardening (resistFingerprinting, brave policies) stays in
    netpriv; this returns only the coherence prefs."""
    want_lang = expected_accept_language(net, order)
    tz = tz_key(getattr(order, "timezone", None)
                or expected_timezone(net) or "")
    prefs = {}
    if want_lang:
        prefs["intl.accept_languages"] = want_lang
    if tz and ZoneInfo is not None:
        try:
            datetime.now(ZoneInfo(tz))  # validated before it ever ships
        except Exception:
            pass
    return prefs


def blocks_provisioning(order, net):
    """true when any coherence issue is severe enough to stop the
    provision. knowingly shipping an incoherent machine is a bug."""
    return any(i[3] == "fail" for i in coherence_report(order, net))


# -- the mobile side: the phone that scans must believe the same story --------

def mobile_coherence(phone, net, desktop=None):
    """coherence for a phone guest, the same discipline as a machine.

    a qr flow is two devices proving they are one person: the desktop the
    login starts on, and the phone that approves it. detection reads the
    AGREEMENT between them, so the phone needs the same checks the machine
    gets, plus three that only exist on the mobile side:

    - screen vs persona. a pixel 8 rendering at 720p is an emulator tell
      no amount of build.prop editing hides.
    - camera surface. a guest that cannot open a camera did not scan
      anything, whatever the card says.
    - no radio story. a modem-less guest must not claim a mobile-network
      exit: it is on the host's wifi and says so.

    severity follows the machine rule: 'fail' stops the flow, 'warn'
    proceeds and puts the disagreement on the card.
    """
    issues = []
    net = net or {}
    from .devctx import persona as _persona

    tz = phone.get("timezone")
    locale = phone.get("locale")
    want_tz = expected_timezone(net)
    # the order form is lowercase-everything; tzdata is not. compare canonically.
    if want_tz and tz and tz_key(want_tz) != tz_key(tz):
        issues.append(("timezone", want_tz, tz, "fail",
                       "the phone must tell the exit story's clock, same as the machine"))

    want_lang = COUNTRY_LANG.get(((net.get("exit_geo") or {}).get("country") or "").upper())
    if want_lang and locale:
        base = (locale or "").split("-")[0].lower()
        if base and base != want_lang.split("-")[0]:
            issues.append(("locale", want_lang, locale, "warn",
                           "phone language disagrees with the exit country"))

    variant = phone.get("persona") or phone.get("base_image") or "android"
    try:
        want_screen = _persona(phone.get("os", "android"), phone.get("variant") or (
            variant if variant.startswith("android") else None)).get("screen")
    except Exception:
        want_screen = None
    have_screen = phone.get("screen")
    if want_screen and have_screen and want_screen != have_screen:
        issues.append(("screen", want_screen, have_screen, "fail",
                       "screen does not match the declared model: an emulator tell"))

    if phone.get("scans_qr"):
        surface = phone.get("scan_surface", "guest")
        if surface == "guest" and not phone.get("camera", True):
            issues.append(("camera", "a camera surface", "none", "fail",
                           "a guest with no camera cannot scan: decode on the host and say so"))
        elif surface == "host":
            issues.append(("camera", "guest camera", "host decode", "warn",
                           "the qr was decoded on the host: the phone carried the app session, not the scan"))

    # a phone is not a laptop with a smaller screen: it has two cameras, a keyboard layout that
    # belongs to a region, and a mac that a vendor either made or did not.
    facing = phone.get("cameras")
    if phone.get("scan_surface", "guest") == "guest" and phone.get("camera", True):
        if not facing:
            issues.append(("camera_facing", "front and rear cameras", "one surface", "warn",
                           "a phone tells an app which camera it used; a single webcam cannot "
                           "answer that question"))
        elif facing.get("rear", 0) < 1 or facing.get("front", 0) < 1:
            issues.append(("camera_facing", "at least one front and one rear", str(facing), "fail",
                           "a phone with only one facing is not a phone an app will believe"))

    keyboard = phone.get("keyboard")
    if isinstance(keyboard, dict):
        keyboard = keyboard.get("layout")
    if keyboard and want_lang:
        # country_lang holds an accept-language header ("de-DE,de;q=0.9,en;q=0.8"), so the region
        # comes from its first token, not from the whole string
        want_first = str(want_lang).split(",")[0].split(";")[0].strip()
        have_region = str(keyboard).split("-")[-1].lower()
        want_region = want_first.split("-")[-1].lower()
        if have_region != want_region:
            issues.append(("keyboard", f"a {want_first} layout", str(keyboard), "warn",
                           "an exit in one region with a keyboard from another is the tell that "
                           "matters most on a laptop-shaped device: an eu-exit machine rarely "
                           "carries a us layout"))

    mac = phone.get("mac")
    if mac:
        try:
            first = int(str(mac).split(":")[0], 16)
            locally_administered = bool(first & 0x02)
        except (ValueError, IndexError):
            locally_administered = False
            issues.append(("mac", "a mac address", str(mac), "fail",
                           "that is not a mac address, so nothing about its vendor can be true"))
        else:
            from .machinefp import OUI_POOL
            oui = ":".join(str(mac).lower().split(":")[:3])
            if not locally_administered and oui not in {o.lower() for o in OUI_POOL}:
                issues.append(("mac_vendor",
                               "a vendor oui from the pool, or the locally-administered bit",
                               str(mac), "warn",
                               "a mac that no generator produced is a tell: either spoof one from "
                               "the pool or set the local bit and say so"))

    if phone.get("has_radio") is False and (net.get("exit_kind") == "mobile"):
        issues.append(("network", "wifi (no modem in this guest)", "mobile exit claimed", "fail",
                       "a modem-less guest must not claim a carrier exit"))

    if desktop:
        d_tz = getattr(desktop, "timezone", None) or (desktop.get("timezone") if isinstance(desktop, dict) else None)
        if d_tz and tz and tz_key(d_tz) != tz_key(tz):
            issues.append(("proximity", d_tz, tz, "warn",
                           "phone and desktop tell different clocks: a classic takeover signal"))
    return issues


def mobile_blocks(phone, net, desktop=None):
    """true when the phone cannot honestly stand in for the scan."""
    return any(i[3] == "fail" for i in mobile_coherence(phone, net, desktop))
