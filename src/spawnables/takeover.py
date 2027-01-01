"""takeover: put a person in front of the machine, with a link that dies.

the thing maritime sells that we do not have: a human opens a url, sees the guest's actual screen,
and drives it. it sounds like a screen-sharing feature and it is really four problems wearing one
url, so this module is written around them:

1. THE TRANSPORT. we hold ssh in the adapter bridge and adb on the phone surface; we do not hold a
   vnc server anywhere, and /api/machines/:id/screen answers a still and says so in a header. so a
   desktop takeover is ssh tunnel + x11vnc in the guest + novnc served by the control plane, and a
   phone takeover is adb + scrcpy. both are buildable. neither is built, and the card says so.

2. THE LINK IS A CREDENTIAL. a takeover url is a bearer token with a screenshot attached: whoever
   holds it sees the guest's screen and types into it. so it is single use, it expires, it is bound
   to one machine, it is never written to a log, and revoking it is a first-class verb.

3. TWO DRIVERS, ONE SCREEN. this is the part nobody does well. while a person holds the screen the
   agent must not type, or the two of them fight over one cursor and neither knows why the field
   has half a sentence in it. a lease with one holder at a time is the only honest mechanism.

4. WHAT THE HUMAN BRINGS WITH THEM. their input lands in the guest and the guest's egress stays the
   guest's, so their browser ip never enters the persona story. their CLIPBOARD does: pasting a real
   address into a persona's form is the identity leak this whole repo is about.
"""
import base64
import hashlib
import hmac
import os
import pathlib
import secrets
import time

HOLDERS = ("agent", "human")
DEFAULT_TTL = 900          # fifteen minutes: long enough to finish a captcha, short enough to lapse
MAX_TTL = 3600

# what actually carries the pixels and the input, per guest. only what we hold, nothing aspirational
TRANSPORTS = {
    "ssh-vnc": {
        "guests": ("linux", "windows", "macos"),
        "carries": "pixels and input",
        "needs": ["ssh in the adapter bridge (we hold it)", "x11vnc running in the guest",
                  "novnc assets served by the control plane"],
        "state": "buildable",
        "why_not_done": "no vnc server runs in any guest yet, and the control plane has no "
                        "websocket proxy to one",
        "verified": False,
    },
    "scrcpy": {
        "guests": ("android",),
        "carries": "pixels and input",
        "needs": ["adb (we hold it)", "scrcpy-server pushed to the guest",
                  "a websocket bridge for the browser"],
        "state": "buildable",
        "why_not_done": "the surface drives through adb commands; nothing carries a video stream",
        "verified": False,
    },
    "mirroring": {
        "guests": ("ios",),
        "carries": "pixels only",
        "needs": ["the ios-mirroring backend (we hold it)"],
        "state": "watch-only",
        "why_not_done": "a mirrored screen has no input channel, so a takeover here is a window "
                        "and not a hand",
        "verified": False,
    },
}

REFUSED = {
    "no-transport":
        "this guest has no transport we hold: a takeover needs pixels and input, and a still is "
        "neither",
    "watch-only-input-refused":
        "this transport carries pixels and not input, so the link opens a window and refuses the "
        "hand: a viewer that silently swallows clicks is worse than one that says no",
    "not-live":
        "a paused or frozen machine has no screen to take over. resume it first, and let the human "
        "in on a machine that is actually running",
    "link-is-a-credential":
        "a takeover url is a bearer token with a screenshot attached: single use, expiring, bound "
        "to one machine, and never written to a log",
    "reused-link":
        "that link has already been redeemed. single use is the whole point, because the only way "
        "to know a link leaked is that someone else used it first",
    "expired-link":
        "that link has expired. mint a new one; extending a dead link is how a session outlives the "
        "reason it was opened",
    "wrong-machine":
        "that link was minted for a different machine. a takeover token names one guest and opens "
        "one guest",
    "two-drivers":
        "the agent holds the screen: a human takeover has to wait for the lease, because two "
        "drivers on one display fight over the cursor and neither can tell why",
    "clipboard-is-an-identity-leak":
        "input lands in the guest and the guest's egress stays its own, so the human's browser ip "
        "never enters the persona story. their clipboard does: pasting a real address into a "
        "persona's form is the leak",
    "recording-needs-consent":
        "recording a takeover records a person at their keyboard. it needs a yes from them, said "
        "out loud, not a config flag",
}


def _secret(secret=None, root=None):
    """one signing secret per host, 0600, separate from the export secret.

    separate on purpose: a leaked export secret should not be able to mint a link that types into
    a machine.
    """
    if secret:
        return secret
    home = pathlib.Path(root or os.environ.get("SPAWNABLES_HOME") or "~/.spawnables").expanduser()
    home.mkdir(parents=True, exist_ok=True)
    path = home / "takeover_secret"
    if not path.exists():
        path.write_bytes(secrets.token_bytes(32))
        path.chmod(0o600)
    return path.read_bytes()


def _sign(secret, payload):
    return hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()[:32]


def mint(machine_id, holder="human", ttl=DEFAULT_TTL, secret=None, now=None, nonce=None, base=""):
    """one link, one machine, one use, and a clock on it."""
    if holder not in HOLDERS:
        return {"ok": False, "why": f"holder must be one of {HOLDERS}, got {holder!r}"}
    ttl = int(ttl)
    if not 60 <= ttl <= MAX_TTL:
        return {"ok": False, "why": f"a ttl runs 60..{MAX_TTL} seconds, got {ttl}"}
    now = int(now if now is not None else time.time())
    nonce = nonce or secrets.token_urlsafe(9)
    expires = now + ttl
    payload = f"{machine_id}|{holder}|{expires}|{nonce}"
    token = base64.urlsafe_b64encode(
        f"{payload}|{_sign(_secret(secret), payload)}".encode()).decode().rstrip("=")
    return {
        "ok": True,
        "machine": machine_id,
        "holder": holder,
        "expires_at": expires,
        "ttl": ttl,
        "token": token,
        "url": f"{base.rstrip('/')}/takeover/{token}" if base else f"/takeover/{token}",
        "single_use": True,
        "log_it": False,
        "why": REFUSED["link-is-a-credential"],
    }


def redeem(token, machine_id, secret=None, now=None, consumed=None):
    """check the link on the way back in: signature, clock, machine, and use."""
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
        machine, holder, expires, nonce, sig = raw.split("|")
    except Exception:
        return {"ok": False, "reason": "malformed", "why": "that is not a takeover token"}
    payload = f"{machine}|{holder}|{expires}|{nonce}"
    if not hmac.compare_digest(sig, _sign(_secret(secret), payload)):
        return {"ok": False, "reason": "bad-signature",
                "why": "the signature does not match: the token was edited or minted elsewhere"}
    now = int(now if now is not None else time.time())
    if int(expires) <= now:
        return {"ok": False, "reason": "expired-link", "why": REFUSED["expired-link"],
                "expired_at": int(expires)}
    if machine_id is not None and machine != machine_id:
        return {"ok": False, "reason": "wrong-machine", "why": REFUSED["wrong-machine"],
                "minted_for": machine}
    if consumed is not None and nonce in consumed:
        return {"ok": False, "reason": "reused-link", "why": REFUSED["reused-link"]}
    return {"ok": True, "machine": machine, "holder": holder, "nonce": nonce,
            "expires_at": int(expires), "note": "consume this nonce now, or it is reusable"}


def lease(holder="human", minutes=15, now=None):
    """one driver at a time. the agent yields the screen or the human waits."""
    if holder not in HOLDERS:
        return {"ok": False, "why": f"holder must be one of {HOLDERS}, got {holder!r}"}
    now = int(now if now is not None else time.time())
    return {"ok": True, "holder": holder, "since": now, "until": now + int(minutes) * 60,
            "why": REFUSED["two-drivers"]}


def may_drive(current, who, now=None):
    """can this actor type right now. a human holding the screen outranks the agent."""
    if who not in HOLDERS:
        return {"ok": False, "why": f"who must be one of {HOLDERS}, got {who!r}"}
    if not current:
        return {"ok": True, "holder": None, "why": "nobody holds the screen"}
    now = int(now if now is not None else time.time())
    if int(current.get("until", 0)) <= now:
        return {"ok": True, "holder": None, "why": "the lease lapsed, so the screen is free"}
    if current["holder"] != who:
        return {"ok": False, "holder": current["holder"], "reason": "two-drivers",
                "why": REFUSED["two-drivers"], "until": current["until"]}
    return {"ok": True, "holder": who, "why": "you hold the screen"}


def transport_for(guest):
    """the transport this guest would use, or a refusal. never aspirational."""
    for name, spec in TRANSPORTS.items():
        if guest in spec["guests"]:
            return {"ok": True, "transport": name, **spec}
    return {"ok": False, "reason": "no-transport", "why": REFUSED["no-transport"],
            "guest": guest, "known": sorted({g for s in TRANSPORTS.values() for g in s["guests"]})}


def plan(machine_id, guest="linux", state="live", base="", ttl=DEFAULT_TTL, watch_only_ok=False):
    """the whole story for one link: transport, refusals, and what is still unbuilt."""
    got = transport_for(guest)
    refusals, warnings = [], []
    if not got["ok"]:
        refusals.append(got["why"])
    if state not in ("live", "ready"):
        refusals.append(REFUSED["not-live"])
    if got.get("state") == "watch-only":
        (warnings if watch_only_ok else refusals).append(REFUSED["watch-only-input-refused"])
    if not refusals:
        link = mint(machine_id, ttl=ttl, base=base)
        return {
            "ok": True,
            "machine": machine_id,
            "transport": got["transport"],
            "carries": got["carries"],
            "needs": got["needs"],
            "link": {k: link[k] for k in ("url", "expires_at", "ttl", "single_use")},
            "lease": lease("human", minutes=max(1, ttl // 60)),
            "refusals": [],
            "warnings": warnings + [REFUSED["clipboard-is-an-identity-leak"]],
            "verified": False,
            "why_unverified": got["why_not_done"],
        }
    return {"ok": False, "machine": machine_id, "transport": got.get("transport"),
            "refusals": refusals, "warnings": warnings, "verified": False}


def card():
    return {
        "line": "takeover: a person in front of the machine, with a link that dies",
        "rule": "one holder at a time, one use per link, and the clipboard is the leak",
        "transports": {name: {"guests": s["guests"], "state": s["state"],
                              "carries": s["carries"]} for name, s in TRANSPORTS.items()},
        "refusals": REFUSED,
        "built": "nothing yet: the link, the lease and the refusals exist; no stream does",
    }
