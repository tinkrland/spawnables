"""composition: what can run INSIDE a guest, and what only looks like it can.

the question arrives as "can we run <os> in the android vm", and one fact decides it before any
other: does the guest have a kernel of its own to hand out?

an android guest is already a linux kernel. so a linux USERLAND is free, because a userland needs
no second kernel: proot or chroot plus the distro's own files, and the guest's kernel does the work.
a second KERNEL needs virtualisation, and our guests have none: no /dev/kvm, no vmx or svm in
/proc/cpuinfo (measured 2026-10-31), and no nested virt. that single line is why windows, macos and
a hypervisor of any kind are refused rather than scheduled.

the third case is not a guest at all. ubuntu touch, postmarketos, grapheneos and ios are DEVICE
operating systems: you flash a phone and the OS owns the hardware. the honest lane for that wish is
the native device mode, a real phone reached over adb or ssh, not an image on our disk.
"""

STATUSES = ("yes", "yes-not-a-guest", "refused")

# one fact per case, in the order a person would ask
CASES = {
    "linux-userland": {
        "what": "a linux distro's userland inside an android guest: a shell, and X over vnc if you "
                "want a desktop",
        "status": "yes",
        "why": "the guest is already a linux kernel, so nothing has to be virtualised",
        "needs": ["proot (or chroot, as root)", "the distro rootfs"],
        "limits": [
            "no second kernel: the guest's kernel is the kernel, so no kernel modules of its own",
            "no init of its own: it is a userland, not a machine, so there is nothing to freeze",
            "android often restricts user namespaces, which is why proot's ptrace trick is what "
            "makes it work",
        ],
        "verified": False,
    },
    "desktop-os": {
        "what": "windows or macos inside a guest",
        "status": "refused",
        "why": "a desktop os needs a second kernel, and a second kernel needs /dev/kvm, which no "
               "guest of ours has: no kvm, no vmx or svm, no nested virt",
        "not_the_same_thing": "box64 plus wine runs SOME x86 windows apps on arm android; that is "
                              "an app-compat layer, not an operating system",
        "needs": ["nested virtualisation, which is a host decision, not a guest setting"],
    },
    "mobile-os": {
        "what": "ubuntu touch, postmarketos, ios",
        "status": "refused",
        "why": "these are device operating systems: they own the hardware they are flashed onto, so "
               "there is no image to run inside another phone",
        "honest_lane": "the native device mode: a real phone running that os, reached over adb or ssh",
    },
    "android-on-x86": {
        "what": "android on an x86 vm, the direction that does work",
        "status": "yes",
        "why": "the catalog already ships it: android-x86 15, and redroid 15 in plain, samsung and "
               "tablet flavours",
        "needs": ["an android base image"],
        "verified": True,
    },
    "graphene-native": {
        "what": "grapheneos",
        "status": "yes-not-a-guest",
        "why": "it is hardened de-googled android for pixel 6 and later, and it needs the pixel's "
               "verified boot and titan m2, so it is a device you own rather than an image we run",
        "needs": ["a pixel"],
        "emulator": "an emulator build exists for app-compat testing and carries none of the "
                    "security properties: it is not grapheneos, it is a build that looks like it",
        "persona_trade": "a distinctive fingerprint (no play, hardened malloc): honest, not generic",
        "verified": False,
    },
}

REFUSED = {
    "second-kernel-needs-kvm": "a second kernel needs /dev/kvm. our guests have none, so a desktop "
                               "os or a hypervisor inside a guest is refused rather than scheduled",
    "device-os-is-flashed": "a device os owns its hardware. running it inside another phone is not a "
                            "configuration, it is a different device",
    "emulator-is-not-the-os": "an emulator build of a hardened os carries none of the hardening. "
                              "reporting it as that os is the exact overclaim this module exists to "
                              "prevent",
    "userland-is-not-a-machine": "a linux userland shares the guest's kernel, so it has no lifecycle "
                                 "of its own: pause, freeze and burn act on the android guest, never "
                                 "on the distro inside it",
    "no-kvm-nobody-checked": "you asked for a second kernel on a host nobody described, so the "
                             "requirement is stated and not checked",
}


def case(name):
    """one case, or a refusal naming the ones we hold."""
    got = CASES.get(name)
    if got is None:
        return {"ok": False, "reason": "unknown-composition",
                "why": f"{name!r} is not a case we hold; the ones we do are {sorted(CASES)}"}
    return {"ok": got["status"] != "refused", "case": name, **got}


def plan(name, host_kvm=False, host_described=True):
    """what it would take, and what still cannot be claimed.

    host_kvm is a fact about the host, never a wish: it defaults to False because that is what has
    been measured here.
    """
    got = case(name)
    if not got["ok"] and got.get("reason") == "unknown-composition":
        return got
    out = dict(got)
    out["refusals"] = []
    out["warnings"] = []

    if got["status"] == "refused":
        key = ("device-os-is-flashed" if name == "mobile-os" else "second-kernel-needs-kvm")
        out["refusals"].append(REFUSED[key])
        if name == "desktop-os":
            if not host_described:
                out["refusals"].append(REFUSED["no-kvm-nobody-checked"])
            elif host_kvm:
                out["warnings"].append(
                    "the host has kvm, so this becomes a host question rather than a guest one: "
                    "nested virt also has to be allowed, and nothing here has measured that")
    if name == "linux-userland":
        out["warnings"].append(REFUSED["userland-is-not-a-machine"])
    if name == "graphene-native":
        out["warnings"].append(REFUSED["emulator-is-not-the-os"])
    return out


def table():
    """the four rows a person actually asks for, in their order."""
    rows = []
    for name in ("android-on-x86", "linux-userland", "desktop-os", "mobile-os", "graphene-native"):
        got = CASES[name]
        rows.append((name, got["status"], got["why"]))
    return rows
