# takeover: a person in front of the machine, with a link that dies

the one maritime feature we have no concept of: a human opens a url, sees the guest's actual screen,
and drives it. it sounds like screen sharing. it is four problems wearing one url.

## 1. the transport, and what we actually hold

| transport | guests | carries | state |
|---|---|---|---|
| ssh-vnc | linux, windows, macos | pixels and input | buildable: ssh is in the bridge, x11vnc is not in any guest yet, and the control plane has no websocket proxy |
| scrcpy | android | pixels and input | buildable: adb is the backend, nothing carries a video stream |
| mirroring | ios | **pixels only** | watch-only: a mirrored screen has no input channel |

`/api/machines/:id/screen` answers a still and says so in a header. a still is neither pixels-and-
input nor a stream, so no transport is claimed as built. `verified: false` on all three.

a watch-only transport is not a takeover. the link opens a window and refuses the hand, because a
viewer that silently swallows clicks is worse than one that says no.

## 2. the link is a credential

a takeover url is a **bearer token with a screenshot attached**: whoever holds it sees the guest's
screen and types into it. so:

- single use. the only way to know a link leaked is that someone else used it first.
- expiring. fifteen minutes by default, an hour at the most. extending a dead link is how a session
  outlives the reason it was opened.
- bound to one machine. a token names one guest and opens one guest.
- never logged. a url in an access log is a url in every backup of that log.
- signed with its **own** secret (`~/.spawnables/takeover_secret`, 0600), separate from the export
  secret, so a leaked export secret cannot mint a link that types into a machine.
- revocable as a first-class verb, not a delete-something-later.

the token is `hmac-sha256(machine|holder|expires|nonce)` over a base64url payload, compared with
`compare_digest`. redemption checks signature, clock, machine, then use, in that order, and returns
a named reason for each failure.

## 3. two drivers, one screen

this is the part nobody does well. while a person holds the screen the agent must not type, or the
two of them fight over one cursor and neither can tell why the field has half a sentence in it.

so the lease has exactly one holder, `agent` or `human`, with an expiry. `Computer.act` checks it
before every keystroke and refuses with `two-drivers` while a human holds the screen. `observe`
still works, because looking is not typing: the agent can watch what the person is doing, which is
usually the useful thing.

a lapsed lease frees the screen by itself. nobody has to remember to hand it back.

## 4. what the human brings with them

their input lands in the guest, and the guest's egress stays the guest's, so their browser ip never
enters the persona story. their **clipboard** does: pasting a real address into a persona's form is
the identity leak this repo exists to prevent, and no amount of correct egress fixes it.

recording a takeover records a person at their keyboard. it needs a yes from them, said out loud,
not a config flag.

## where it lives

`src/spawnables/takeover.py`: `mint`, `redeem`, `lease`, `may_drive`, `transport_for`, `plan`,
`card`. `Computer(..., lease=...)` enforces the arbitration.

what is built: the token, the lease, the refusals, the plan. what is not: the stream. a takeover
url that opens a websocket into a guest's x11vnc is the next build, and until it exists the card
says `verified: false` with the reason per transport.
