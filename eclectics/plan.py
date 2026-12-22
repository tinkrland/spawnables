"""plan: can this device class be served, in this mode, with these verbs - or why not.

a pure function of (entry, mode, wants), so the answer is the same in the cli, the api and a test.
the rule it exists to enforce: a refusal names the missing thing, and a planned entry never comes
back as built.
"""
from . import entries as E


class PlanError(Exception):
    pass


def verbs_for(entry, mode):
    """the verbs this mode actually grants, from the verbsets it declares."""
    spec = entry.get(mode) or {}
    granted = []
    for name in spec.get("verbsets", []):
        granted.extend(E.VERBSETS[name])
    granted.extend(spec.get("verbs", []))
    return granted


def plan(name, mode, wants=None):
    entry = E.get(name)
    if mode not in E.MODES:
        raise PlanError(f"mode must be one of {E.MODES}, not {mode!r}")
    spec = entry.get(mode) or {}
    status = spec.get("status")
    if status not in E.STATUSES:
        raise PlanError(f"{name}.{mode} has status {status!r}, which is not in {E.STATUSES}")

    out = {
        "entry": name,
        "what": entry["what"],
        "mode": mode,
        "status": status,
        "granted": [],
        "refusals": list(entry.get("refused", [])),
        "warnings": [],
        "ok": False,
    }

    if status in ("refused", "not-applicable"):
        out["refusals"].insert(0, spec.get("why") or "refused, with no reason recorded")
        if spec.get("partial"):
            out["warnings"].append(
                "a partial lane exists: " + ", ".join(spec["partial"]) + " (see .partial)")
        out["partial"] = spec.get("partial", {})
        return out

    granted = verbs_for(entry, mode)
    out["granted"] = granted
    out["ok"] = True

    # a fixture that advances time is a fixture that needs its clock declared
    if entry.get("clock") and "advance" in granted:
        out["warnings"].append(E.REFUSED["clock-story-required"])

    # an entry that is planned says so; the verbs are the shape, not a working driver
    if status == "planned":
        out["warnings"].append(
            f"{name} is planned, not built: the verbs are the shape a driver must fill in")
    if spec.get("seed_format"):
        out["seed_format"] = spec["seed_format"]
    if spec.get("gate"):
        out["gate"] = spec["gate"]
        # the gate is the reason the plan cannot proceed, so it leads; the rest is commentary
        out["refusals"].insert(0, E.REFUSED[spec["gate"]])
        out["ok"] = False
    for why in spec.get("refused", []):
        out["warnings"].append(why)
    if spec.get("needs"):
        out["needs"] = spec["needs"]

    if wants:
        missing = [w for w in wants if w not in granted]
        if missing:
            out["ok"] = False
            out["refusals"].append(
                f"this mode does not grant {', '.join(missing)}: it grants "
                f"{', '.join(granted) or 'nothing'}")
    return out


def card():
    return {
        "line": "eclectics: the device classes that are neither phone nor laptop",
        "rule": "a device may be served natively or virtually; it may not borrow a word it has not "
                "earned",
        "modes": list(E.MODES),
        "statuses": list(E.STATUSES),
        "verbsets": E.VERBSETS,
        "entries": {
            name: {mode: (E.ENTRIES[name].get(mode) or {}).get("status") for mode in E.MODES}
            for name in E.names()
        },
        "refused": E.REFUSED,
    }


def table():
    """the readme's table, from the data, so the two cannot disagree."""
    rows = []
    for name in E.names():
        entry = E.ENTRIES[name]
        rows.append({
            "entry": name,
            "native": (entry.get("native") or {}).get("status", "?"),
            "virtualised": (entry.get("virtualised") or {}).get("status", "?"),
        })
    return rows
