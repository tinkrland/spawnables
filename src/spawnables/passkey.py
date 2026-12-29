"""passkey: a credential that lives in a machine, or in somebody's cloud account.

three things wear one word, and only one of them can be ours to run:

  portable   a hardware key. possession is the factor, the touch is a human act, attestation is the
             vendor's. this is the eclectics "hardware-key" entry and it is not repeated here
  platform   windows hello, touch id, an android screen lock. the credential is bound to a tpm or a
             secure enclave INSIDE the machine, so it can exist in a guest, and it dies with that
             guest unless the binding state is part of the snapshot
  synced     icloud keychain, google password manager, a microsoft account. end-to-end replicated
             across someone's devices, which is an identity surface and not ours to hold

the rule that decides everything below: **a passkey is a credential you cannot re-enter.** a
password comes back from a vault in one step. a passkey does not, so the recovery path has to exist
before the machine stops, not after someone discovers it is gone.
"""
import json

STATUSES = ("buildable", "refused", "not-applicable")

# per guest os: is there anything to bind a credential to, and what does the ceremony cost
PLATFORM = {
    "windows": {
        "status": "buildable",
        "mechanism": "windows hello against a virtual tpm (swtpm), verified with a pin",
        "needs": ["a virtual tpm 2.0 on the guest (swtpm)",
                  "windows hello pin enrolment for the guest account",
                  "edge or chrome, which offer the hello credential as a platform authenticator"],
        "ceremony": {"user_verification": "pin", "biometric": False,
                     "why": "a vm has no fingerprint reader and no ir camera, so uv is a pin typed "
                            "by a person. that is a weaker factor than the physical machine it "
                            "imitates, and the card says so"},
        "refused": ["a biometric hello credential in a guest: there is no sensor to bind it to"],
        "verified": False,
    },
    "macos": {
        "status": "refused",
        "why": "there is no secure enclave in a guest, so a touch id passkey has nothing to bind "
               "to. the icloud keychain path is refused separately and for a different reason: it "
               "is a synced credential, not a platform one",
        "refused": ["touch id / secure enclave inside a vm"],
    },
    "linux": {
        "status": "refused",
        "why": "there is no os-level webauthn backend to bind a platform credential to. chromium on "
               "linux falls back to a hardware key or the phone hybrid flow, so the honest answer is "
               "the portable lane or a phone in proximity, never an emulated platform authenticator",
        "instead": ["eclectics:hardware-key", "the webauthn hybrid flow, completed by a phone"],
        "refused": ["a software platform authenticator wearing linux's name"],
    },
}

SYNCED = {
    "icloud-keychain": "apple's end-to-end keychain: the credential lives in the customer's apple "
                       "account and replicates to every device they own",
    "google-password-manager": "google's passkey store, tied to the customer's google account",
    "microsoft-account": "a microsoft account's passkey store, tied to that identity",
}

PORTABLE = {
    "where": "eclectics:hardware-key",
    "factor": "possession",
    "ceremony": "a touch, and a pin where the key holds one",
    "attestation": "the vendor's signature, which an emulated authenticator cannot produce",
    "why_not_here": "it is a device, so it lives in the device lane; this module is about the two "
                    "credentials that are not devices",
}


class PasskeyError(Exception):
    pass


def platform_authenticator(os_name):
    """can this guest hold a platform-bound passkey, and what does the ceremony actually cost."""
    key = (os_name or "").strip().lower()
    if key not in PLATFORM:
        raise PasskeyError(f"no platform answer for {os_name!r}; known: {', '.join(sorted(PLATFORM))}")
    spec = dict(PLATFORM[key])
    spec["os"] = key
    spec["mode"] = "platform"
    if spec["status"] != "buildable":
        spec["ok"] = False
        return spec
    spec["ok"] = True
    spec["warnings"] = list(spec.get("refused", []))
    return spec


def synced(provider):
    """refuse a synced credential by name, because the reason is an identity rule and not a bug."""
    key = (provider or "").strip().lower()
    if key not in SYNCED:
        raise PasskeyError(f"unknown synced store {provider!r}; known: {', '.join(sorted(SYNCED))}")
    return {
        "ok": False,
        "mode": "synced",
        "provider": key,
        "what": SYNCED[key],
        "why": "enrolling this means holding or driving the customer's cloud account, which is the "
               "borrowed-identity rule wearing a passkey. one identity, one holder",
        "instead": ["a platform credential inside the guest, bound to its own tpm",
                    "a hardware key on the shelf (eclectics:hardware-key)"],
        "if_the_customer_does_it_themselves": "that is their account and their ceremony, and the "
                                              "guest simply asks for the assertion",
    }


def portable():
    return dict(PORTABLE)


def snapshot_rule():
    """the rule that decides whether a platform passkey survives a stop, and why it is all or nothing."""
    return {
        "rule": "a platform passkey survives a stop only if the binding state is in the snapshot",
        "needs": ["the virtual tpm state in the snapshot",
                  "the same network address on thaw",
                  "the same machine identity: machine-id, hostname and mac"],
        "why": "the site enrolled a credential on one device. come back with a fresh tpm, a new "
               "address and a new hostname, and that is a different device presenting a credential "
               "it cannot prove it owns",
        "if_absent": "the passkey is gone and there is no re-auth: a passkey cannot be typed back in",
        "cheap_version": "if the snapshot cannot carry a tpm state, do not enrol one. a passkey that "
                         "dies at the first burn is worse than a password that comes back",
    }


def recovery(service, second_credential=None, recovery_code=None):
    """the thing that has to exist before the burn, because after it there is nothing to type."""
    got = {
        "service": service,
        "second_credential": bool(second_credential),
        "recovery_code": bool(recovery_code),
        "why": "a passkey is not recoverable from a vault. without one of these the account is lost "
               "the moment the binding state is, and no amount of honest reporting brings it back",
    }
    got["ok"] = bool(second_credential or recovery_code)
    if not got["ok"]:
        got["refused"] = ("no recovery path registered: enrol a second credential or store a "
                          "recovery code BEFORE the machine stops")
    return got


def check(service, marker_url, marker_text=None, browser="chromium", profile=None):
    """is the credential still alive, asked the only way that answers it: does the site still see it.

    the mechanism is session.check's, because the question is identical - a profile that carries a
    credential, a page only a signed-in user can see - and a second implementation would drift. what
    is added here is the sentence that matters afterwards: there is no re-auth for a passkey.
    """
    from . import session
    got = session.check(service, marker_url, marker_text=marker_text, browser=browser,
                        profile=profile)
    got["mode"] = "platform"
    got["no_reauth"] = ("unlike a password there is no second attempt here: a dead passkey needs the "
                        "recovery path that was registered before the burn")
    return got


def plan(os_name="windows", service=None, marker_url=None, marker_text=None, second_credential=None,
         recovery_code=None, browser="chromium"):
    """the whole story for one guest: what it can hold, what it must carry, and what to do first."""
    plat = platform_authenticator(os_name)
    got = {
        "os": plat["os"],
        "platform": plat,
        "portable": portable(),
        "synced": "refused for every provider; see synced()",
        "snapshot": snapshot_rule(),
        "verified": False,
        "why_unverified": ("no guest has enrolled a windows hello passkey against a swtpm, been "
                           "snapshotted, thawed and checked against a signed-in page yet"),
    }
    if service:
        got["recovery"] = recovery(service, second_credential, recovery_code)
        got["check"] = check(service, marker_url, marker_text=marker_text, browser=browser)
    if plat["status"] != "buildable":
        got["ok"] = False
    else:
        got["ok"] = True
        if service and not got["recovery"]["ok"]:
            got["ok"] = False
            got["refused"] = got["recovery"]["refused"]
    return got


def card():
    return {
        "line": "passkey: three things wear one word, and only one of them is a device",
        "rule": "a passkey is a credential you cannot re-enter, so the recovery path exists before "
                "the machine stops",
        "modes": {"portable": "the hardware key lane (eclectics:hardware-key)",
                  "platform": "bound to a tpm or secure enclave inside the guest",
                  "synced": "refused: an identity surface, not a credential we hold"},
        "platform": {os: spec["status"] for os, spec in PLATFORM.items()},
        "snapshot": snapshot_rule()["rule"],
    }
