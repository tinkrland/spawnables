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

the arithmetic is the part worth checking rather than trusting. days 1, 11 and 21 of the month give gaps
of 8, 10 and 11 days across a year, so the longest is 11 and the ceiling is 12. fourteen is the logout.
the margin is what a failed run spends, and `due()` says "late" out loud at twelve days instead of
quietly trying again. `python -m spawnables.thaw` prints the plan; `--ran` records it.

what none of this has done: kept a session alive. the fourteen-day logout is whatsapp's behaviour, and
the thaw is the bet that a ten-day wake is inside it. `plan()["honest"]["verified"]` is false until
somebody watches a session survive a fortnight on the strength of it.
