# lifecycle

every machine is a card, and the card is the control surface:
[spec/card-lifecycle.md](../spec/card-lifecycle.md) is the full
contract; this is the shape of it.

- states: provisioning -> ready -> live; live <-> paused;
  live -> frozen -> (thaw) -> live; exporting returns to its start;
  burned is terminal.
- pause keeps your files. processes end, files stay; boot again and
  everything you saved is there. freeze keeps your open apps too -
  thaw drops you back into the exact session.
- burn is forever: disk, every snapshot, local exports, and the stored
  order are shredded, after a typed-name confirm.
- every verb carries an idempotency key: a flaky double-send acts once.
- duplication is part of the lifecycle: any card clones its manifest
  verbatim with fresh identity, you tweak one thing, you run it
  ([presets.py](../src/spawnables/presets.py)); a preset is the same
  copy with a name kept.
- an agent's main device is its standalone machine - any os, android
  included. companions are ephemeral on purpose: spun up for a task,
  frozen when the need ends, burned when it is over. a manual override
  can bind one agent to several dedicated machines.
- resize is a rebuild-from-manifest, never an in-place stretch.

## the thaw: ten days, sixty seconds, same exit

whatsapp logs out a linked web session when the primary app stays offline for more than fourteen
consecutive days. waha runs one of those sessions, so the android guest that holds the pairing has to be
seen inside that window or the pairing is gone and somebody has to scan a code again.

`src/spawnables/thaw.py` is the answer, and it is deliberately small: wake the guest, hold sixty seconds,
read the session's state, record the run, let the guest sleep. `lifecycle/thaw.timer` is the schedule,
on the host, because duty's first fact applies here too: a timer inside a sleeping guest fires when it
next runs, not when it should have.

four things the module refuses rather than warns about. a **thaw from a new exit**, because a login from
a new ip is precisely the check the thaw exists to avoid, so the exit is pinned once and a change is a
refusal with both addresses named. **no pin at all**, because then every run is a new place. **a second
wake inside the window**, because it buys nothing and costs the session a login. and **a session that is
already logged out**, because a thaw cannot bring that back: the honest output is "re-pair the phone",
not a success line.

the arithmetic is the part worth checking rather than trusting, and the cadence is exactly ten days
because the owner asked for ten. a day-of-month field cannot express that: `*/10` gives 1, 11, 21 and 31,
and then the first of the next month, which is a wake one day after the last one and is precisely the
pattern a pairing notices. so `lifecycle/thaw.timer` ticks every night at 03:17 and `due()` is the gate,
with the state file as the clock. an early tick is a skip that costs nothing, and one missed night makes
the gap eleven, which is inside the ceiling of twelve and still three days short of the logout at
fourteen, so a miss leaves room to notice rather than a session already gone.
