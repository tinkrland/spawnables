"""atspi: read a browser's tabs from the accessibility tree, not from a debugger channel.

a tab list is the one browser fact the desktop cannot get by pressing keys. cdp would answer it in
one call and leave exactly the artifacts the fingerprinted lane exists to avoid (runtime.enable
stack frames, console overrides, debugger timing). the accessibility tree is the other channel:
the browser already publishes its tab strip as accessible objects for screen readers, so reading
them adds no automation surface.

two honest limits, both stated rather than hidden:

- an empty answer is not a claim. a browser with a11y off has no tree, and that is a REFUSAL
  (atspi-tree-empty), never {"tabs": []}. the same rule as the keys: pressing ctrl+tab is a
  keystroke, not a switch, and a missing tree is not zero tabs.
- whether enabling renderer accessibility is itself detectable from page javascript has NOT been
  checked. the docstring says so, and ATSPI_GUEST_VERIFIED stays False until a guest run records
  the evidence listed in spec/tab-enumeration.md.

the walk is written against a small duck-typed node (name, role, states, children) so the parser
is testable with a fake tree and no guest libraries anywhere near it.
"""
import sys

ATSPI_GUEST_VERIFIED = False   # flipped only by a commit that cites a real guest run

# roles and states, as the at-spi names them (lowercased for comparison)
ROLE_TAB_LIST = "page tab list"
ROLE_TAB = "page tab"
STATE_SELECTED = "selected"
STATE_SHOWING = "showing"

# the browser is matched by NAME, never by position: an app list is ordered by registration
BROWSER_NAMES = ("chromium", "chromium-browser", "google-chrome", "chrome", "brave-browser",
                 "brave", "firefox")

MAX_DEPTH = 12      # bounded: a page's own tree can be arbitrarily deep, the tab strip is not
MAX_NODES = 4000    # and a real a11y tree can be enormous, so the walk carries a node budget too
TAB_KEY_CEILING = 9  # ctrl+1..8 select, ctrl+9 is the last tab; there is no ctrl+10

class TreeTooLarge(Exception):
    """the walk spent its node budget before it found what it was looking for."""


REFUSED = {
    "atspi-unavailable":
        "the guest has no accessibility bindings: pyatspi and the at-spi2 gir typelib both failed "
        "to import, so there is no tree to read. check the interpreter before installing "
        "anything: python3-pyatspi installs into the distro python, so a venv, a pyenv build or a "
        "toolchain on a different prefix will not see it even though the package is present",
    "tree-too-large":
        "the accessibility tree is bigger than the walk's node budget, so the tab strip was not "
        "reached: an unbounded walk over a live browser blocks the caller instead of answering",
    "a11y-bus-missing":
        "no accessibility bus: the registry returned nothing, which is a session without a11y, "
        "not a browser without tabs",
    "atspi-tree-empty":
        "the browser is running but publishes no tab strip: chromium needs "
        "--force-renderer-accessibility (or a11y enabled) before it builds that tree. an empty "
        "list here would be a claim; this is a refusal",
    "no-browser-in-a11y-tree":
        "accessibility apps are registered and none of them is the browser we asked about",
    "ambiguous-browser":
        "two browser applications are registered: their tabs are separate windows with separate "
        "indexes, so merging them into one list would invent an order that does not exist",
}


def load_desktop():
    """the at-spi desktop, or (None, refusal). pyatspi first, gir typelib as the fallback."""
    try:
        import pyatspi
        return pyatspi.Registry.getDesktop(0), None
    except ImportError:
        first = "pyatspi"
    except Exception as exc:                      # a broken bus is not a missing library
        return None, {**{"ok": False, "reason": "a11y-bus-missing"}, "why": REFUSED["a11y-bus-missing"],
                      "detail": f"{type(exc).__name__}: {exc}"}
    try:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi
        return Atspi.get_desktop(0), None
    except ImportError:
        return None, {"ok": False, "reason": "atspi-unavailable",
                      "why": REFUSED["atspi-unavailable"],
                      "detail": f"imported {first} -> ImportError; then gi Atspi -> ImportError",
                      "interpreter": sys.executable,
                      "check": "run `<the interpreter above> -c 'import pyatspi'`; if that fails "
                               "while python3-pyatspi is installed, the package is in the distro "
                               "python and this is not it"}
    except Exception as exc:
        return None, {"ok": False, "reason": "a11y-bus-missing", "why": REFUSED["a11y-bus-missing"],
                      "detail": f"{type(exc).__name__}: {exc}"}


def _children(node):
    try:
        return list(node.children or ())
    except Exception:
        return []


def _states(node):
    raw = getattr(node, "states", None)
    if raw is None:
        return set()
    out = set()
    for item in raw:
        out.add(str(item).split(".")[-1].lower())
    return out


def _name(node):
    value = getattr(node, "name", "")
    return value if isinstance(value, str) else ""


def _role(node):
    return str(getattr(node, "role", "") or "").lower()


def find_role(node, role, depth=0, budget=None):
    """depth-first, bounded twice: by depth and by a node budget.

    the budget exists because this walk touches a live process. a browser with a huge page open
    publishes thousands of nodes, and an unbounded walk over them blocks the caller for as long as
    the tree takes. running out is a REFUSAL (tree-too-large), never a slow success.
    """
    if budget is None:
        budget = [MAX_NODES]
    if _role(node) == role:
        return node
    if depth >= MAX_DEPTH:
        return None
    for child in _children(node):
        budget[0] -= 1
        if budget[0] <= 0:
            raise TreeTooLarge(f"walked {MAX_NODES} accessible nodes without finding {role!r}")
        hit = find_role(child, role, depth + 1, budget)
        if hit is not None:
            return hit
    return None


def _browser_apps(desktop):
    apps = []
    for app in _children(desktop):
        if _name(app).strip().lower() in BROWSER_NAMES:
            apps.append(app)
    return apps


def atspi_tabs(desktop=None, browser_names=BROWSER_NAMES):
    """the tab strip of one browser window, as {index, title, selected, key}.

    index is 1-based to match computer.tab_key(). key is None past the ninth tab, because there is
    no ctrl+10: those tabs are reachable by next/prev, and saying otherwise would hand a caller a
    keystroke that does nothing.
    """
    if desktop is None:
        desktop, refusal = load_desktop()
        if refusal:
            return refusal

    try:
        apps = _browser_apps(desktop)
    except Exception as exc:
        return {"ok": False, "reason": "a11y-bus-missing", "why": REFUSED["a11y-bus-missing"],
                "detail": f"{type(exc).__name__}: {exc}"}

    if not apps:
        registered = [_name(a) for a in _children(desktop)][:12]
        return {"ok": False, "reason": "no-browser-in-a11y-tree",
                "why": REFUSED["no-browser-in-a11y-tree"], "registered": registered}
    if len(apps) > 1:
        return {"ok": False, "reason": "ambiguous-browser", "why": REFUSED["ambiguous-browser"],
                "windows": [_name(a) for a in apps]}

    app = apps[0]
    try:
        strip = find_role(app, ROLE_TAB_LIST)
    except TreeTooLarge as exc:
        return {"ok": False, "reason": "tree-too-large", "why": REFUSED["tree-too-large"],
                "detail": str(exc), "budget": MAX_NODES}
    if strip is None:
        return {"ok": False, "reason": "atspi-tree-empty", "why": REFUSED["atspi-tree-empty"],
                "browser": _name(app)}

    tabs, selected = [], []
    for position, node in enumerate(_children(strip), start=1):
        if _role(node) != ROLE_TAB:
            continue
        states = _states(node)
        index = len(tabs) + 1
        tabs.append({
            "index": index,
            "title": _name(node),
            "selected": STATE_SELECTED in states,
            "showing": STATE_SHOWING in states,
            "key": f"ctrl+{index}" if index <= TAB_KEY_CEILING - 1 else
                   ("ctrl+9" if index == TAB_KEY_CEILING else None),
            "reachable": "key" if index <= TAB_KEY_CEILING else "next/prev only",
        })
        if STATE_SELECTED in states:
            selected.append(index)

    if not tabs:
        return {"ok": False, "reason": "atspi-tree-empty", "why": REFUSED["atspi-tree-empty"],
                "browser": _name(app),
                "detail": "a tab strip with no page-tab children: the a11y tree is building"}

    return {
        "ok": True,
        "source": "atspi",
        "verified": ATSPI_GUEST_VERIFIED,
        "browser": _name(app),
        "tabs": tabs,
        "count": len(tabs),
        "selected": selected[0] if len(selected) == 1 else None,
        "selected_ambiguous": len(selected) > 1,
        "beyond_keys": [t["index"] for t in tabs if t["key"] is None],
        "caveat": "enabling renderer accessibility may itself be visible to page javascript; that "
                  "has not been checked, which is why verified is false",
    }
