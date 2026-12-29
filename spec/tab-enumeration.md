# tab enumeration: the accessibility tree, not a debugger channel

a tab list is the one browser fact a desktop driver cannot get by pressing keys. cdp answers it in
one call and leaves the artifacts the fingerprinted lane exists to avoid. the accessibility tree is
the other channel: the browser already publishes its tab strip as accessible objects for screen
readers, so reading them adds no automation surface.

`src/spawnables/atspi.py` is the reader. `Computer.tabs("read")` calls it; `tabs("list")` keeps
returning `atspi_tabs_plan()` until `ATSPI_GUEST_VERIFIED` flips, because a plan is the honest
answer for a tool nobody has run in a guest.

## the walk

- pyatspi first, the at-spi2 gir typelib as the fallback; a failed import is a named refusal, never
  a traceback.
- the browser is matched by **name**, never by position: an app list is ordered by registration.
- depth-first and bounded (12) to the first `page tab list`. the walk stops there and does not
  descend into page content.
- children with role `page tab` are tabs in visual order. `title` is the accessible name verbatim,
  including an empty string. `selected` and `showing` come from the state set.
- index is 1-based to match `tab_key()`. `ctrl+1`..`ctrl+8` select, `ctrl+9` is the last tab, and
  there is no `ctrl+10`: tabs past the ninth are listed with `key: null` and
  `reachable: "next/prev only"`, because handing a caller a keystroke that does nothing is the
  failure mode this file exists to prevent.

## the refusals, and why an empty list is never one of them

| reason | when | why it is not `{tabs: []}` |
|---|---|---|
| `atspi-unavailable` | pyatspi and the gir typelib both failed to import | there is no tree; the answer names the import that failed |
| `a11y-bus-missing` | the registry returned nothing | a session without a11y, not a browser without tabs |
| `atspi-tree-empty` | browser found, no `page tab list` under it | chromium without `--force-renderer-accessibility` publishes nothing. an empty list is a claim |
| `no-browser-in-a11y-tree` | apps registered, none is the browser | names what *is* registered |
| `ambiguous-browser` | two browser applications | their tabs are separate windows with separate indexes; merging invents an order |

the twin rule: pressing `ctrl+tab` is a keystroke, not a switch; a missing tree is not zero tabs.

## the stealth caveat, stated as unverified

still no cdp: no `runtime.enable` stack frames, no console overrides, no debugger timing. but
enabling renderer accessibility changes the renderer's accessibility mode, and whether page
javascript can detect that **has not been checked**. `verified: false` and the caveat travel with
every successful read until it is.

## what a guest run must record before `ATSPI_GUEST_VERIFIED` flips

chromium version and whether it launched with a11y enabled; pyatspi or Atspi version; whether
`AT_SPI_BUS_ADDRESS` is set; the actual role and state names observed for the strip and the tabs;
raw titles for a known three-tab window; the selected index matching the visible tab; behaviour
with a11y off (expect `atspi-tree-empty`); and whether the a11y flag is visible from page js.

one commit, citing that output, flips the gate and replaces the plan.
