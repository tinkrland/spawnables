# session continuity: the profile is on disk, the session is the service's call

the owner's framing, which is the right one: **like saved passwords on device.** a browser that
quits cleanly writes its cookies and localstorage into a profile directory, and a machine that boots
with that directory intact is a machine that can still be signed in.

## the four steps

1. **flush before the machine stops.** a graceful `TERM` lets the browser write; a `KILL` does not.
   that is the whole difference between a session that survives and one that never existed, so the
   persist step is `quit-gracefully`, `wait-for-flush`, `sync-disk`, `assert-profile` - in that
   order, and never a kill.
2. **restore on the way back.** the profile is on disk either way, so the restore is a check and a
   relaunch with the same directory. `--restore-last-session` against the same path is the whole
   continuity story; there is no migration to invent.
3. **check before claiming.** a cookie on disk is not a session: the service decides. the only
   honest test is a page that is visible when signed in, so `check()` refuses without a marker url
   rather than reporting success against a directory listing.
4. **re-auth from a reference.** a vault supplies a credential; it cannot hold a session. so this
   step is a login, and a login may raise 2fa, a captcha or a "new device" email. where a seed
   exists, the code is computed where the seed lives and typed into the form: a code travels, a
   seed does not.

## what survives which verb

| verb | profile (disk) | ram session | why |
|---|---|---|---|
| `pause` | yes | no | processes end, files stay: the profile is on disk, the browser is not running |
| `freeze` | yes | no | a disk snapshot; thaw boots, so anything that lived only in memory is gone |
| `burn` | no | no | nothing survives a burn, which is why a session is never what an export is for |

`thaw` used to answer "exact session resumed". that was one word too many: the disk is exact, the
guest boots, and the session is whatever the service still believes. the verb now says that.

## the limits, named

- a `SIGKILL` loses the flush: there is nothing to restore because nothing was written
- a service can expire a session whenever it likes
- an ip-bound session can die across a new exit: the same profile on a new address is a new device
  to some services, which is why `exit_geo` and the session story have to be decided together
- an app that keeps its session in memory only has nothing to persist, and saying otherwise is the
  drift this repo hunts
- re-auth is a login, so it can raise 2fa or a captcha: the vault supplies the credential, it does
  not skip the ceremony

## where it lives

`src/spawnables/session.py` (profile map, persist/restore steps, check, re-auth, the survives
matrix, the limits) and `lifecycle.Machine._persist_session`, which runs the flush **before**
`snapshot_full` and the restore check after `snapshot_restore`, logging each step to
`machine.session_log` with the exit code. a guest with no exec bridge, or an order with no
`session.browser`, gets a log entry that says so rather than a promise that the session survived.

`verified: false` until a profile has been flushed, snapshotted, thawed and checked against a
signed-in page on a real guest. documentation is not laundered into experience.
