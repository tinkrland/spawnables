"""entries: the same content as eclectics-readme.md, as data a caller can ask about.

the vocabulary is fixed on purpose, because the whole lane is about not letting a device class
borrow a word it has not earned:

  modes     native (a real device on a real transport) | virtualised (its software on fake hardware)
  statuses  built | limited | planned | refused | not-applicable
  verbsets  shell (a guest we can drive) | device (the four-verb phone surface) | fixture (testing)

an entry states both modes and a status for each. "planned" is a real answer and so is "refused";
neither is a polite way of saying built.
"""

MODES = ("native", "virtualised")
STATUSES = ("built", "limited", "planned", "refused", "not-applicable")

VERBSETS = {
    "shell": ("run", "read_file", "write_file", "service"),
    "device": ("open_app", "tap_text", "type_text", "screen"),
    "fixture": ("seed", "advance", "read", "diff"),
}

# why a device class may not be served, in words a caller can act on. one source, so the cli, the
# planner and the readme cannot drift apart.
REFUSED = {
    "no-transport":
        "this device has no data transport an agent can hold: no usb data link, no pairing api, "
        "nothing to speak to. reading it is a human action, so the entry is refused rather than "
        "scheduled",
    "phone-is-the-actor":
        "the only api for this device runs inside another device's app, so the other device is the "
        "actor and the agent has no verbs of its own",
    "no-legitimate-os":
        "there is no operating system here that can be legitimately obtained and run, so there is "
        "nothing to virtualise",
    "chromeos-not-vm-able":
        "chromeos proper is not licensable for a vm, and chromeos flex does not boot as a vm at all "
        "because it lacks the kernel modules. chromiumos in a vm is not chromeos and is not sold as it",
    "no-android-in-vm":
        "chromeos flex ships no android runtime, so android-app testing on a chromebook stays native "
        "over adb. a vm would give chrome plus a linux container and nothing else",
    "own-keys-required":
        "this emulator needs prod.keys and firmware dumped from a console you physically own. "
        "borrowing someone's keys is the borrowed-identity rule wearing a different costume, so it "
        "is refused here the same way borrowed sims are refused in comms",
    "no-headless-driver":
        "the emulator has no upstream headless cli, so 'advance n frames' needs a libretro core or an "
        "external driver. until that runs without a human, the entry is a plan with a mechanism",
    "savestate-is-incomplete":
        "seed a .sav, not a savestate: this emulator's savestates do not include the virtual sd card, "
        "so a savestate is an incomplete fixture while a .sav is a complete one",
    "clock-story-required":
        "this software's behaviour is a function of elapsed time, so a fixture that advances it must "
        "declare its clock story. without one the same seed gives a different number and the entry "
        "is a rumour rather than a fixture",
    "possession-is-the-factor":
        "a hardware key is a possession factor: emulating one proves a machine exists, not that a"
        " person holds anything, which is the entire reason the key exists",
    "vendor-attestation":
        "fido2 attestation is signed by the vendor: an emulated authenticator can mint a credential"
        " but never yubico's signature, so a flow that checks attestation refuses it",
    "touch-is-a-human-act":
        "the decisive step is a finger on the key. an agent can request an assertion, it cannot"
        " press",
    "gpu-context-required":
        "most console emulators initialise a gpu backend whether or not anyone is watching, so the "
        "host must have one. that is a requirement on having a context, not a claim about frames",
}

ENTRIES = {
    "ipod-classic": {
        "what": "the click-wheel ipod: usb mass storage with an itunesdb on the disk",
        "native": {"status": "built", "transport": "usb mass storage",
                   "verbsets": ["shell"],
                   "verbs": ["list_tracks", "list_playlists", "add_tracks", "build_playlist",
                             "pull_tracks", "eject"]},
        "virtualised": {"status": "not-applicable", "why": "storage plus a database: nothing to fake"},
        "refused": [],
    },
    "ipod-touch": {
        "what": "any ios ipod, reached through libimobiledevice",
        "native": {"status": "limited", "transport": "usb via libimobiledevice",
                   "verbsets": ["shell"], "verbs": ["backup", "photos", "crash_logs"]},
        "virtualised": {"status": "refused", "why": REFUSED["no-legitimate-os"]},
        "refused": ["music sync: it moved into apple's own service, so parity is not claimed"],
    },
    "kindle": {
        "what": "an e-reader: usb mass storage with books, sidecars and clippings on it",
        "native": {"status": "built", "transport": "usb mass storage",
                   "verbsets": ["shell"],
                   "verbs": ["list_books", "add_book", "pull_highlights", "pull_position",
                             "eject"],
                   "surfaces": {
                       "files": "documents/ holds the books; system/ holds config on a jailbroken "
                                "one, mnt/us is the root then",
                       "sidecars": "documents/<book>.sdr/ is where the reader keeps position and "
                                   "annotations, so the .sdr is the fixture and the book is not",
                       "clippings": "documents/My Clippings.txt is the human-readable tail of every "
                                    "highlight, which is a cheaper read than parsing sidecars",
                   }},
        "virtualised": {"status": "refused", "why": REFUSED["no-legitimate-os"],
                        "app_level": {"status": "built", "how": "the kindle app on an android guest "
                                                               "or phone: the four device verbs, "
                                                               "same as any other app"}},
        "refused": ["file access is not reading access: store books are encrypted, so the verbs "
                    "above move files and read positions rather than open a drm'd book"],
    },
    "apple-watch": {
        "what": "a watch whose only api lives inside a paired iphone's app",
        "native": {"status": "refused", "why": REFUSED["phone-is-the-actor"]},
        "virtualised": {"status": "refused",
                        "why": REFUSED["no-legitimate-os"] + " " + REFUSED["no-transport"]},
        "refused": ["reading an export the phone already produces is the only honest lane"],
    },
    "hardware-key": {
        "what": "a yubikey or any fido2/piv security key: the one device whose value is being held",
        "native": {
            "status": "limited",
            "transport": "usb passthrough, one device at a time: hid for ctap2, ccid for piv/openpgp",
            "verbsets": ["shell"],
            "verbs": ["ctap_get_info", "read_attestation", "request_assertion"],
            "needs": ["a key on the shelf", "usb passthrough", "a person for the touch and the pin"],
            "refused": [REFUSED["touch-is-a-human-act"]],
        },
        "virtualised": {
            "status": "refused",
            "why": REFUSED["possession-is-the-factor"],
            "refused": [REFUSED["vendor-attestation"]],
            "partial": "a software ctap2 authenticator is a real testing tool for your own relying"
                       " party (register, assert, watch your verifier accept it), and it is still"
                       " not a yubikey: no vendor attestation, no possession",
        },
    },
    "chromebook": {
        "what": "a laptop reached the way we reach a phone: a linux container and android over adb",
        "native": {"status": "built", "transport": "developer mode: crostini container over ssh, "
                                                      "android over adb",
                   "verbsets": ["shell", "device"]},
        "virtualised": {"status": "refused", "why": REFUSED["chromeos-not-vm-able"],
                        "partial": {"chromiumos": {"status": "planned",
                                                   "verbsets": ["shell"],
                                                   "why": "browser and linux surface only"}}},
        "refused": [REFUSED["no-android-in-vm"]],
        "clock": False,
    },
    "nintendo-ds": {
        "what": "a ds, served only virtually: melonds on windows and linux",
        "native": {"status": "refused", "why": REFUSED["no-transport"]},
        "virtualised": {"status": "planned", "engine": "melonds",
                        "platforms": ["windows", "linux", "macos"],
                        "verbsets": ["fixture"],
                        "needs": ["opengl context", REFUSED["gpu-context-required"]],
                        "seed_format": ".sav",
                        "refused": [REFUSED["no-headless-driver"], REFUSED["savestate-is-incomplete"]]},
        "refused": ["local wireless between two instances is partial and is not claimed"],
        "clock": True,
    },
    "nintendo-switch": {
        "what": "a switch, served only virtually: eden (yuzu fork) or ryubing (ryujinx fork)",
        "native": {"status": "refused", "why": REFUSED["no-transport"]},
        "virtualised": {"status": "planned",
                        "engines": {"eden": {"lineage": "yuzu fork", "license": "GPLv3",
                                             "platforms": ["windows", "linux", "macos", "android",
                                                           "freebsd"],
                                             "channels": ["stable", "nightly"]},
                                    "ryubing": {"lineage": "ryujinx fork", "language": "C#/.NET",
                                                "platforms": ["windows", "linux"],
                                                "notes": ["portable mode", "ldn server"]}},
                        "verbsets": ["fixture"],
                        "gate": "own-keys-required",
                        "refused": [REFUSED["own-keys-required"], REFUSED["clock-story-required"]]},
        "refused": ["neither engine is claimed as the truthful one until a fixture says so",
                    "a ryujinx headless build existed upstream: verify ryubing kept it, do not assume"],
        "clock": True,
    },
    "consoles": {
        "what": "the general case: mostly network services natively, the emulator virtually",
        "native": {"status": "limited", "transport": "network services, remote play, or ssh on a "
                                                      "modded one (which is an ordinary guest by then)",
                   "verbsets": ["shell"]},
        "virtualised": {"status": "planned", "verbsets": ["fixture"],
                        "refused": [REFUSED["clock-story-required"]]},
        "refused": ["devkit access is a licensing conversation, not a feature"],
        "clock": True,
    },
}


def names():
    return sorted(ENTRIES)


def get(name):
    if name not in ENTRIES:
        raise KeyError(f"no entry {name!r}. the entries are: {', '.join(names())}")
    return ENTRIES[name]
