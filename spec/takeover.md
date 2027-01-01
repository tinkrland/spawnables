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

## the stream itself (`stream.py`)

four pieces, none of them a codec:

1. **x11vnc in the guest**, on `127.0.0.1` only, with a password generated per session and thrown
   away with it (`-rfbauth`, `chmod 600`). a vnc server on `0.0.0.0` is an open desktop on the
   internet, and rfb auth is weak enough without handing it a public port. the proof it works is a
   listening socket (`ss -ltn | grep 127.0.0.1:5900`), not a process in `ps`.
2. **an ssh tunnel** from the control plane to that port: `-N -L 127.0.0.1:5910:127.0.0.1:5900`
   with `ExitOnForwardFailure=yes` and `StrictHostKeyChecking=yes`. a takeover tunnel that accepts
   any host key is how a control plane hands a desktop to whoever answered first.
3. **a websocket proxy** speaking rfb to the browser. the handshake is thirty lines of stdlib
   hashing (`accept_key` matches the rfc vector), frames are capped at a megabyte, and client frames
   are unmasked on the way in.
4. **novnc's assets, which we do not ship.** the route hands out the websocket url and names the
   client to use. a viewer we have never run is not a feature.

### the token rides the subprotocol, not the url

a query string lands in access logs, the browser's history and every proxy in between, so the token
travels as `Sec-WebSocket-Protocol: takeover.<token>` and a token found in the query is a **refusal**
(`token-in-url`), not a fallback. redemption runs before a single rfb byte moves.

### what is still not true

no guest has run x11vnc, been tunnelled, and served an rfb stream to a browser. `plan()` assembles
the guest steps, the tunnel, the websocket url and the lease, and carries `verified: false` with
that sentence. a phone guest stops at `stage: transport`, because scrcpy has no websocket proxy here
yet.

### what has been run, and where

`STREAM_EVIDENCE` in `stream.py` is the record, per stage, and a stage flips only when a real guest
produced the bytes.

guest vnc: done. tenki cloud sandbox `mellow-valley-dd65` (ubuntu 24.04, 2c/4g), 2027-01-02. xvfb
plus x11vnc installed, then exactly the plan steps: xvfb on :99, `x11vnc -storepasswd`, start with
`-localhost -rfbauth -forever -shared -noxdamage -bg`. `ss -ltn` showed one listener on
`127.0.0.1:5900` and nothing on `0.0.0.0`, and a direct tcp client read the rfb banner.

proxy: done. `stream.serve` in front of that server, driven by a real websocket client offering
`Sec-WebSocket-Protocol: takeover.<token>`. it answered `101` with the subprotocol echoed and
delivered the banner through a frame, 12 bytes up and 14 down.

tunnel: not done. the sandbox run went straight to `127.0.0.1:5900`, so `ssh -L` has not carried an
rfb stream yet.

viewer: not done. no novnc assets are vendored, so no browser has rendered it.
