"""session: what a guest keeps when it stops, and what it has to log into again.

the owner's framing, which is the right one: **like saved passwords on device.** a browser that
quits cleanly writes its cookies and localstorage to a profile directory, and a machine that boots
with that directory intact is a machine that can still be signed in. so the work is four steps and
none of them is "keep the session in ram":

  1. flush before the machine stops. a graceful TERM lets the browser write; a SIGKILL does not,
     and that is the difference between a session that survives and one that never existed
  2. restore on the way back. the profile is on disk either way, so the restore is a check and a
     relaunch with the same directory, not a migration
  3. check whether the service still believes it. a cookie on disk is not a session; the service
     decides, and the only honest test is a page that is visible when signed in
  4. re-auth from a vault reference when it does not. a vault supplies a credential. it cannot hold
     a session, so this step is a login, and a login may raise 2fa - where a code travels and a
     seed does not

the limit that matters is not technical: a session is state, not a secret, so whatever holds it has
to live on the identity that will use it. a profile stranded on a burned machine is a login nobody
can reach.
"""
import json

# where each browser keeps the thing that matters. the profile is the whole session: cookies,
# localstorage, indexeddb, service workers. a different directory is a different person.
BROWSERS = {
    "chromium": {"profile": "~/.config/chromium", "process": "chromium"},
    "chrome": {"profile": "~/.config/google-chrome", "process": "chrome"},
    "brave": {"profile": "~/.config/BraveSoftware/Brave-Browser", "process": "brave"},
    "firefox": {"profile": "~/.mozilla/firefox", "process": "firefox"},
}

SURVIVES = {
    "pause": {"profile": True, "ram": False, "why":
              "processes end and files stay: the profile is on disk, the browser is not running"},
    "freeze": {"profile": True, "ram": False, "why":
               "a disk snapshot; thaw boots, so anything that only lived in memory is gone"},
    "burn": {"profile": False, "ram": False, "why":
             "nothing survives a burn, which is why a session is never the thing an export is for"},
}

LIMITS = [
    "a sigkill loses the flush: the browser never wrote its cookies, so there is nothing to restore",
    "a service can expire a session whenever it likes; a cookie on disk is a claim, not a session",
    "an ip-bound session can die across a new exit: the same profile on a new address is a new "
    "device as far as some services are concerned",
    "an app that keeps its session in memory only has nothing to persist, and saying otherwise "
    "would be the drift this repo hunts",
    "re-auth is a login, so it can raise 2fa, a captcha or a 'new device' email: the vault supplies "
    "the credential, it does not skip the ceremony",
]


class SessionError(Exception):
    pass


def browser(name):
    if name not in BROWSERS:
        raise SessionError(f"no profile map for {name!r}; known: {', '.join(BROWSERS)}")
    return BROWSERS[name]


def persist_steps(browser_name):
    """run inside the guest before it stops. TERM first, because the flush is the point."""
    spec = browser(browser_name)
    return [
        {"step": "quit-gracefully",
         "run": f"pkill -TERM -f {spec['process']} || true",
         "why": "a browser writes cookies on a clean exit and loses them on a kill"},
        {"step": "wait-for-flush",
         "run": f"for i in $(seq 1 20); do pgrep -f {spec['process']} >/dev/null || break; sleep 0.5; done",
         "why": "the write happens on the way out, so leaving before it finishes defeats the step"},
        {"step": "sync-disk",
         "run": "sync",
         "why": "a snapshot taken before the page cache lands is a profile from the past"},
        {"step": "assert-profile",
         "run": f"test -d {spec['profile']} && du -sk {spec['profile']} | cut -f1",
         "why": "an empty profile directory means the session was never on disk to begin with"},
    ]


def restore_steps(browser_name, launch=False):
    """run after a thaw or a resume: the profile is there, so the question is only whether to use it."""
    spec = browser(browser_name)
    steps = [{"step": "assert-profile", "run": f"test -d {spec['profile']}",
              "why": "a missing profile is a different machine wearing the same name"}]
    if launch:
        steps.append({"step": "relaunch", "run": f"{spec['process']} --restore-last-session &",
                      "why": "the same profile directory is the whole continuity story"})
    return steps


def check(service, marker_url, expect_status=200):
    """the only honest test of a session: a page that is visible when signed in.

    without a marker this refuses rather than reporting success, because "the profile is on disk"
    and "we are still logged in" are different sentences and only one of them can be checked.
    """
    if not marker_url:
        return {"service": service, "checked": False,
                "why": "no marker url: a profile on disk is not a session, and claiming otherwise "
                       "would be a guess with a directory listing attached",
                "how_to": "name a page only a signed-in user can see, and the check becomes real"}
    return {
        "service": service,
        "checked": True,
        "run": f"curl -s -o /dev/null -w '%{{http_code}}' -b {marker_url}",
        "expect": str(expect_status),
        "means": "a redirect to a login page or a 401 is a dead session, whatever the cookie jar says",
    }


def reauth(service, credential_ref, twofa_ref=None):
    """the saved-passwords half: the credential is recoverable, so signing in again is cheap."""
    if not credential_ref:
        raise SessionError(
            "re-auth needs a vault reference, not a password: the order stores references, never "
            "credentials")
    return {
        "service": service,
        "credential": f"@@vault:{credential_ref}@@",
        "steps": ["open the login page", "fill the credential from the reference", "submit"],
        "twofa": ({"ref": f"@@vault:{twofa_ref}@@",
                   "rule": "a code travels, a seed does not: the code is computed where the seed "
                           "lives and typed into the form",
                   "if_human": "a new-device email or a captcha is a human act, not a step"}
                  if twofa_ref else None),
        "after": "the browser writes the new session to the same profile, so the next stop is "
                 "cheaper than this one",
    }


def plan(order=None, browser_name="chromium", service=None, marker_url=None,
         credential_ref=None, twofa_ref=None):
    """everything the control plane needs to promise continuity honestly, in one object."""
    order = order or {}
    got = {
        "browser": browser_name,
        "profile": browser(browser_name)["profile"],
        "persist_before_stop": persist_steps(browser_name),
        "restore_after_start": restore_steps(browser_name, launch=bool(order.get("relaunch"))),
        "survives": SURVIVES,
        "check": check(service, marker_url) if service else None,
        "reauth": (reauth(service, credential_ref, twofa_ref)
                   if service and credential_ref else None),
        "limits": LIMITS,
        "verified": False,
        "why_unverified": ("no browser profile has been flushed, snapshotted, thawed and checked "
                           "against a signed-in page on a real guest yet"),
    }
    return got


def card():
    return {
        "line": "session: the profile is on disk, the session is the service's call",
        "rule": "persist before the machine stops, check before claiming, re-auth from a reference",
        "browsers": {name: spec["profile"] for name, spec in BROWSERS.items()},
        "survives": SURVIVES,
        "limits": LIMITS,
        "model": "like saved passwords on device",
    }
