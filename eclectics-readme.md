# eclectics: the device classes that are neither phone nor laptop

an orphan line. it does not import from `main` and `main` does not import it.

## the premise, in the owner's words

not mobile, not desktop. wearables (an apple watch), gaming consoles, an ipod. and: **native first for the hardware we own, virtualised later for the software that only exists there** - a switch-only idle game is the example that makes the second half concrete.

## the taxonomy, corrected

an earlier draft of this file drew a border as if `emulators` and `eclectics` were two rival answers to one question. they are answers to different questions, and the owner's correction is the right one:

- **`eclectics` is a subject lane** - *which device classes* we serve: watch, console, media player, the thing with a proprietary cable.
- **`emulators` is a mechanism lane** - *how* hardware gets faked inside a guest.

so a console belongs to eclectics as a subject, and may be served natively (the console on your shelf) or by the emulators mechanism (a machine pretending to be one). the two compose. neither owns the other, and neither is the other's fallback.

## two delivery modes, declared per entry

- **native** - a real device the owner physically owns, reached over its actual transport (usb passthrough, network protocol, vendor cable). subject to the hard limit below.
- **virtualised** - the device's software run on simulated hardware. later scope by the owner's call, and only where it is legitimate and useful.

every entry states both, with a status: **built**, **planned**, or **refused** - and refusal is a legitimate status that goes on the card.

## entries, with modes and verdicts rather than optimism

**ipod classic - native: built first. virtualised: not applicable.** usb mass storage plus the itunesdb on disk, so `libgpod` gives real verbs: list tracks and playlists, add tracks, build a playlist, pull tracks off, eject cleanly. no itunes, no gui. there is nothing to emulate here: it is a storage device with a database, and the database is the interesting part.

**ipod touch / any ios ipod - native: limited. virtualised: no.** `libimobiledevice` gives backup, photos, crash logs and container inspection. it does not give music sync, because that moved into apple's own service. the card says exactly that instead of claiming parity with the classic.

**kindle - native: built. virtualised: refused, with the app as the other lane.**
natively it is an ipod classic with a different database: usb mass storage, `documents/` for the books, and `documents/<book>.sdr/` for the sidecars that hold position and annotations. that sidecar is the fixture - the book is a file, the *reading* is a state - and `documents/My Clippings.txt` is the cheap read for highlights because it is plain text a human already asked for. a jailbroken reader exposes `mnt/us` as the root, which is why `system/` config is only reachable on one.
virtually there is nothing to run: the reader firmware is not licensable and there is no reader os to boot, so the hardware half is refused. the app half is not: the kindle app on an android guest or a phone is an ordinary app, so it gets the four device verbs like any other. what neither half does is open a store book: file access is not reading access, because those files are encrypted.

**apple watch - native: refused. virtualised: refused.** no usb data transport, no public pairing api: `watchconnectivity` runs inside an ios app on the paired iphone, so the *phone* is the actor and the agent has no verbs of its own. there is also no legitimate watchos to emulate. the only honest lane is reading an export the phone already produces. this is the modem-less "software esim" mistake wearing a watch strap, and refusal is the correct answer.

**consoles - native: case by case. virtualised: yes, later, and this is the interesting half.**
natively, a modern console is mostly network services (remote play) or nothing, and a modded one speaking ssh has stopped being eclectic: at that point it is an ordinary guest. devkit access is a licensing conversation, not a feature.
virtually, the emulator is the mechanism and **the software is the subject**. a switch-only idle game is the example - not because we want to play it, but because it is *only reachable there*: its save format, its economy numbers, its event timing, its updates. the point is to reach the code and the data, not to watch the frames.

**hardware key (yubikey and every fido2/piv key) - native: limited. virtualised: refused, with a real partial.**

natively it is the one device class where the usb passthrough rule bites hardest, because the device is a possession and there is exactly one of it: one key on one port at one time. what a guest gets is the transport (hid for ctap2, ccid for piv and openpgp) and three read verbs: ctap_get_info, read_attestation, request_assertion. what it does not get is the decisive step. the touch is a finger, the pin is a secret a person types, and an agent that could satisfy either would have turned a possession factor into a permission. so the status is limited rather than built: the verbs are real, the ceremony is a human act, and the card says so before a flow discovers it mid-login.

virtually, refuse the identity and keep the test harness, because they are different objects. a software ctap2 authenticator is genuinely useful for your own relying party: register a credential, assert against it, watch your verifier accept it, all without a key on a desk. it is not a yubikey and never becomes one: fido2 attestation is signed by the vendor's key, so a flow that checks attestation refuses an emulated authenticator, and possession is the entire point, so an emulated key proves a machine exists and nothing about a person. the partial is named in the entry rather than implied, because "we can virtualise a yubikey" is the sentence this lane exists to prevent.

**chromebook - native: built-able now. virtualised: refused for chromeos, planned for chromiumos.**
natively it is the cheapest keyboard-bearing guest we can hand an agent, and it has two surfaces rather than one: developer mode exposes the crostini linux container (ssh in, so the whole shell vocabulary applies) and android apps over adb (so the four device-surface verbs apply unchanged). chromeos itself has no agent-facing api, and it does not need one: the container and adb are the surfaces, and a chromebook that has both is a laptop and a phone in one chassis. that is also why it belongs in this lane rather than the desktop one - it is reached the way we reach a phone, not the way we reach a pc.
virtually, refuse the honest version: chromeos proper is not licensable for a vm, chromeos flex does not boot as a vm at all (it lacks the kernel modules - a real property of flex, not a configuration we have not found yet), and flex ships no android runtime, so even a flex guest that booted would give chrome plus a linux container and nothing else. chromiumos builds can run in a vm but they are not chromeos and saying so would be the drift this lane exists to avoid. android-app testing on a chromebook therefore stays native-only over adb, and the virtualised half stays planned for the browser+linux surface alone.

**nintendo ds - native: no. virtualised: yes, melonds on windows and linux.**
natively there is no transport: a ds has no usb data link, and reading a cart is a flashcart plus a human, which is the same "replugging is a human action" limit as the ipod. so the virtualised half is the whole lane, and melonds is the mechanism: open source, aimed at accuracy rather than speed, builds for windows and linux (macos too), and it needs an opengl context whether or not anyone is watching, which is the gpu requirement this file already warns about.
the fixture detail that matters: **seed a `.sav`, not a savestate.** melonds reads and writes raw save files that other emulators also read, and it supports per-title paths for saves and savestates, but its savestates do not include the virtual sd card, so a savestate is an incomplete fixture while a `.sav` is a complete one. the verb set is the one this file defines: seed the `.sav`, advance a declared number of frames or in-game ticks, read the save back, diff it.
status planned, and the gap is named: melonds has no upstream headless cli, so "advance n frames" needs either the libretro core or a frame-limited run driven from outside. until that is driven without a human, the entry is a plan with a mechanism, not a fixture. local wireless between two melonds instances is partial and is not claimed here.

**nintendo switch - native: no. virtualised: eden and ryubing, both planned, both gated on your own keys.**
two live forks, because the upstreams are gone: **eden** is a yuzu fork (gplv3, stable and nightly channels, builds for windows, linux, macos, android and freebsd) and **ryubing** is a ryujinx fork (the original was discontinued in october 2024; c#/.net, windows and linux builds, portable mode, and an ldn server for pseudo-online play).
the gate is ownership, and it is the borrowed-identity rule wearing a different hat: both need `prod.keys` and firmware dumped from a console you physically own. without that there is nothing to run, so "borrow someone's keys" is refused here the same way borrowed sims are refused in comms. that is not a moral caveat, it is the reason the entry cannot be handed to an arbitrary job.
the honest weak point is determinism, not performance. switch emulation is not cycle-accurate, and an idle game's offline progress is a function of elapsed time, so the same seed plus the same ticks will drift unless the clock story is declared and the emulator's timing is pinned to it. ryujinx carried a headless build upstream, which is the thing to check in ryubing before any scripted run is claimed - verify it, do not assume the fork kept it.
status planned for both. the difference between them is not accuracy we have measured, so the card must not imply one is the truthful one until a fixture says so.

## what the virtualised half is actually for: software under test

the owner's clarification, because an earlier draft drifted into "can we play it": **this is testing the software and its data, not running a game.** an idle game is a convenient example precisely because it is the *least* engine-ish workload there is - almost all of its behaviour is state that sits in a file, changes on a timer, and can be read afterwards.

so the verbs a virtualised entry exposes look like a test harness, not a stream:

- **seed** a save or a config, from a fixture we control.
- **advance** it deterministically: run the software for N in-game ticks, or let real time pass with the clock story declared.
- **read the result**: save file, log, exported data, a debug surface if the software has one.
- **diff** against expectation, and across versions when the software updates.
- **snapshot and reproduce**: the same seed plus the same ticks must produce the same numbers, or the entry is not a fixture, it is a rumour.

that is what "testing something in that game" means here, and it is the same shape as the legacy line's bridge: seed in, result out, fixtures prove it.

## what this changes about honesty

- **we need accuracy, not a frame rate.** a slow emulator that is *truthful* about memory, file formats and timing is worth more than a fast one that is subtly wrong, because a wrong number becomes a wrong test result. speed only matters for how long a job takes, not for whether the answer is right.
- **a graphics context is still usually required**, even headless, because most console emulators initialise a gpu backend whether or not anyone is watching. but that is a hard requirement on *having* one, not a claim about how many frames it draws. the card says which, and does not advertise smoothness.
- **where a title genuinely needs a real gpu to behave correctly, the entry stays planned or refused** instead of quietly becoming "playable". the failure mode we are avoiding is the classic one: an emulator that renders beautifully and computes the wrong number.
- **clock coherence stops being a caveat and becomes a test.** offline progress in an idle game is literally a function of elapsed time, so a guest whose clock jumps on resume produces a fake answer, and a backward jump produces a corrupted save. the phone pool's coherence discipline is now a *measurement instrument* here, not a safety rule.

## the constraint that shapes the native half

**usb passthrough is one device at a time, and it is the real limit.** a guest cannot hold the watch and the ipod on the same port, passthrough does not always survive migration, and replugging is a human action. so native entries are naturally *serial*: one device leased to one agent for the duration of a job, then released. that is a different shape from a warm phone pool, and this lane must not borrow pool vocabulary for it. the virtualised half has no such limit, which is part of its appeal.

## rules this line inherits, unchanged

- **no jailbreak as a precondition**, and no circumvention shipped as a feature.
- **no capability claimed that the transport, the timing, or the number cannot carry.**
- **quarantined by default**: a device bridge gets the device and one destination, nothing else.

## first work items

1. **native:** an ipod classic end to end - pass the device in, list what is on it, add one track, verify on the device's own screen, eject without corruption.
2. **virtualised, later:** a console-only idle game as the software-under-test pilot - seed a fixture save, advance N ticks with a declared clock story, read the resulting file, and diff it against an expected value. prove the same seed gives the same numbers twice, and that save state survives pause/resume across a long sleep. if a tick loop cannot be made deterministic, no console workload can be trusted.

## open questions for the owner

- which devices are actually on your desk, in what order?
- for the virtualised half: does the owner supply firmware and keys, or is the entry refused until they do?
- do we support a vendor app's exports (backups, health data) as a bridge for devices we cannot reach, like the watch?
- for software under test: is the deliverable a saved file we hand back, or a loop we keep running under supervision?

## the lane as code

the prose above is the argument; `eclectics/` is the same content as data, so a caller can ask
instead of reading.

```
./bin/eclectics list                          # every entry, both modes, one line each
./bin/eclectics plan chromebook --want tap_text   # ok: shell + the four device verbs
./bin/eclectics plan apple-watch               # refused, in words, exit 1
./bin/eclectics plan nintendo-switch --mode virtualised   # gated on your own keys
./bin/eclectics card                          # the vocabulary and the refusals, as json
```

the vocabulary is fixed on purpose: two modes (`native`, `virtualised`), five statuses (`built`,
`limited`, `planned`, `refused`, `not-applicable`), three verb sets (`shell`, `device`, `fixture`).
a mode that is refused says why, a planned entry comes back with a warning that it is planned rather
than built, and a time-dependent entry gets the clock-story warning whether or not anyone asks for
it. `plan(entry, mode, wants=...)` fails when a verb you need is not in the set that mode grants,
which is the difference between "a chromebook can tap" and "a chromebook in a vm can tap".

## the entries, as a table

| entry | native | virtualised | status |
|---|---|---|---|
| ipod classic | usb mass storage + itunesdb (libgpod) | not applicable | built |
| ipod touch / ios ipod | libimobiledevice: backup, photos, logs | no | limited |
| apple watch | refused: no data transport, the phone is the actor | refused: no watchos to emulate | refused |
| kindle | usb mass storage: books, `.sdr` sidecars, My Clippings | refused: no licensable reader os; the app runs on android | built / refused |
| hardware-key | usb passthrough, one key at a time, touch is human | refused: no possession, no vendor attestation (ctap2 emulation is a test tool only) | limited / refused |
| chromebook | crostini shell over ssh + android over adb | chromeos refused, chromiumos planned for browser+linux | built-able / planned |
| nintendo ds | no transport | melonds on windows and linux, seeded by `.sav` | planned |
| nintendo switch | no | eden (yuzu fork) and ryubing (ryujinx fork), own keys required | planned |
| consoles generally | case by case, mostly network services | the emulator is the mechanism, the software is the subject | planned |
