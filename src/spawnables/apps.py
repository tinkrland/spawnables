"""apps: where an android app comes from, and what keeps it current.

"bring your own apk" is a snapshot, not an install. an apk sitting on a disk never updates
itself, so a guest provisioned that way is weeks stale within a month and fails in ways nobody
can reproduce. the source decides three things at once: whether the app updates at all, who the
update is signed by, and whether keeping it current costs an identity.

the rule that survives all of it: an android update must carry the same signing certificate as
the install it replaces. a different key is a different app, and installing over one is how a
guest quietly stops being the thing that was tested.

what this module will not do:
- invent an account. play needs a google account, and an account is an identity, so it is the
  owner's and enrolled by the owner, never created or held here.
- promise unattended updates without the privileged installer. the alternative is root, and root
  fails mobile_tells: a card that says "auto-updating" and a card that says "rooted" cannot both
  be true.
- call a pinned build an install. a pinned app is a fixture, and it says so.
"""
import re

# how an app can be kept current, and what each one actually costs
UPDATES = {
    "none": "installed once and never replaced: a snapshot of a build",
    "pinned": "held at a declared version on purpose: a fixture, not a stale app",
    "prompt": "the client notices a newer build and a person accepts it",
    "auto": "the client replaces the build itself, which needs the privileged installer",
}

SOURCES = {
    "apk": {
        "what": "a file you supply, installed once over adb",
        "updates": ["none", "pinned"],
        "mechanism": "adb install; nothing polls for a newer build",
        "identity": None,
        "needs": ["the apk", "its signing certificate on record, so the next build can be compared"],
        "refused": ["an update: a sideloaded apk is a snapshot of a build, and nothing will replace it"],
        "verified": True,
    },
    "fdroid": {
        "what": "the open-source catalogue, plus any third-party repo you add",
        "updates": ["prompt", "auto", "pinned"],
        "mechanism": "the client diffs the signed repo index and offers newer versions; the "
                     "privileged installer is what turns 'offers' into 'installs'",
        "identity": None,
        "needs": ["the fdroid apk", "each repo's index url", "each repo's signing key fingerprint"],
        "refused": ["silent updates without the privileged extension or root: root fails "
                    "mobile_tells, so the honest default is a prompt"],
        "verified": True,
    },
    "obtainium": {
        "what": "tracks a release feed for an app that is in no store: a github releases page, a "
                "vendor download page, a gitlab tag",
        "updates": ["prompt", "auto", "pinned"],
        "mechanism": "polls the release url you name and installs a newer build; the feed is the "
                     "update channel",
        "identity": None,
        "needs": ["the obtainium apk", "one release url per app, named by you"],
        "refused": ["a feed nobody named: guessing a release url installs whatever is at that url"],
        "verified": True,
    },
    "play": {
        "what": "google play",
        "updates": ["prompt", "auto", "pinned"],
        "mechanism": "the store's own updater, which needs play services present",
        "identity": "google-account",
        "needs": ["a gapps image (redroid is aosp, so play is not there to sign into)",
                  "a google account you own and enrol yourself"],
        "refused": ["an account we create or hold: the account is the identity",
                    "play on an aosp image: there is no store to sign into"],
        "verified": False,
    },
    "aurora": {
        "what": "a third-party client for play's catalogue",
        "updates": ["prompt", "pinned"],
        "mechanism": "play's own download endpoints, through a client google did not ship",
        "identity": "shared-anonymous-session",
        "needs": ["a play-compatible image", "an anonymous session, which is the shared part"],
        "refused": ["anonymous sessions are shared and rot: a broken session reads as a broken app",
                    "terms: it is play's catalogue through a client google does not ship"],
        "verified": False,
    },
}

# named reasons, so a caller can match on them instead of reading prose
REFUSED = {
    "apk-never-updates":
        "a sideloaded apk is a snapshot of a build. nothing will replace it, so the guest goes "
        "stale on a schedule nobody chose",
    "different-key-different-app":
        "an android update must be signed by the same certificate as the install it replaces. a "
        "different key is a different app, and installing over it silently replaces what was tested",
    "unattended-needs-root":
        "silent updates need the privileged installer or root, and root fails mobile_tells: a card "
        "cannot claim both 'auto-updating' and 'unrooted'",
    "account-is-the-identity":
        "play needs a google account. an account is an identity, so it must be the owner's and "
        "enrolled by the owner, never created or held here",
    "shared-anonymous-sessions":
        "aurora's anonymous sessions are shared between everyone using them and rot: when one dies "
        "the app looks broken and the store looks broken, and neither is true",
    "guessed-release-url":
        "an obtainium feed has to be named. guessing a release url installs whatever is at that url",
    "no-store-on-aosp":
        "redroid is aosp: there is no play store in the image to sign into. a gapps image is a "
        "different base image, not a setting",
    "pinned-is-a-fixture":
        "a pinned version is a fixture. it is the right answer for a machine that must reproduce a "
        "bug and the wrong answer for a guest that has to stay current",
}

VERSION = re.compile(r"^\d+(\.\d+)*([-+][\w.]+)?$")


def source(name):
    """one source's card, or a refusal that lists the ones we hold."""
    card = SOURCES.get(name)
    if card is None:
        return {"source": name, "ok": False,
                "why": f"unknown app source {name!r}",
                "known": sorted(SOURCES)}
    return {"source": name, "ok": True, **card}


def signature_rule():
    """the one rule that makes an update an update rather than a replacement."""
    return {
        "rule": "same signing certificate as the install it replaces",
        "why": REFUSED["different-key-different-app"],
        "how": "record the certificate fingerprint at install time; compare it before every "
               "update, and refuse rather than reinstalling when it differs",
        "means": "a key change is a legitimate event (a project rotated keys, or the app changed "
                 "hands) and it still needs a person to uninstall and reinstall on purpose",
    }


def update_policy(updates, source_name="fdroid"):
    """normalise the update mode and say what it costs. pure."""
    if updates not in UPDATES:
        return {"ok": False, "why": f"unknown update mode {updates!r}",
                "known": sorted(UPDATES)}
    allowed = (SOURCES.get(source_name) or {}).get("updates") or []
    if allowed and updates not in allowed:
        return {"ok": False, "updates": updates,
                "why": f"{source_name} cannot do '{updates}'; it can do {allowed}",
                "means": UPDATES[updates]}
    return {"ok": True, "updates": updates, "means": UPDATES[updates]}


def plan(source_name="fdroid", updates="prompt", privileged=False, gapps=False,
         account=None, release_urls=None, pinned_version=None):
    """can this app source keep this guest current, and what does it cost. pure."""
    got = source(source_name)
    if not got["ok"]:
        return got
    refusals, warnings = [], []

    requested = updates
    policy = update_policy(updates, source_name)
    if not policy["ok"]:
        # a named reason beats a generic one: "an apk never updates itself" is the answer, and
        # "apk cannot do auto" is the same fact with less in it
        refusals.append(REFUSED["apk-never-updates"] if (source_name, requested) == ("apk", "auto")
                        else policy["why"])
        updates = "prompt"        # the honest floor: a person accepts, nothing silent

    if updates == "auto" and source_name in ("fdroid", "obtainium") and not privileged:
        refusals.append(REFUSED["unattended-needs-root"])

    if source_name == "play":
        if not account:
            refusals.append(REFUSED["account-is-the-identity"])
        if not gapps:
            refusals.append(REFUSED["no-store-on-aosp"])

    if source_name == "aurora":
        refusals.append(REFUSED["shared-anonymous-sessions"])

    if source_name == "obtainium" and not release_urls:
        refusals.append(REFUSED["guessed-release-url"])

    if updates == "pinned":
        if not pinned_version or not VERSION.match(str(pinned_version)):
            refusals.append("a pinned update mode needs a version to pin, e.g. 1.4.2")
        else:
            warnings.append(REFUSED["pinned-is-a-fixture"])

    if updates == "prompt":
        warnings.append("a prompt is a person in the loop: the guest is current only after "
                        "somebody accepts, so a scheduled run can find it stale")

    return {
        "source": source_name,
        "ok": not refusals,
        "updates": updates,
        "mechanism": got["mechanism"],
        "identity": got["identity"],
        "needs": got.get("needs", []),
        "refusals": refusals,
        "warnings": warnings,
        "signature": signature_rule()["rule"],
        "verified": bool(got["verified"]) and not refusals,
    }


def card():
    """the whole lane in one object, for a cli or a test."""
    return {
        "rule": "a source decides whether an app updates, who signs the update, and whether "
                "staying current costs an identity",
        "updates": UPDATES,
        "sources": {name: {"updates": s["updates"], "identity": s["identity"],
                           "verified": s["verified"]}
                    for name, s in SOURCES.items()},
        "signature": signature_rule(),
        "verified": "apk, fdroid and obtainium are built paths; play and aurora are cards with "
                    "refusals attached and no verified run behind them",
    }
