"""thaw: a paired phone has to be seen every ten days, or whatsapp forgets the session.

owner, 2027-01-02: whatsapp logs out a linked whatsapp web session (which is what WAHA runs) when the
primary app stays offline for more than fourteen consecutive days. so the android guest that holds the
pairing gets woken for sixty seconds every ten to twelve days, on the same residential exit it always
had, and the session survives without anybody remembering.

four facts that decide whether any of this is honest, in the same shape as duty.py:

1. **the timer cannot live in the guest.** duty's first fact is that a guest timer cannot wake a
   sleeping guest: cron inside a suspended machine fires when it next runs, not when it should have.
   so the schedule here is host-side, a systemd timer or a crontab line, and the guest only ever sees
   "you are awake".
2. **ten days, not thirteen.** fourteen is the logout, so the budget is the margin: one failed run has
   to still leave room for a retry before the deadline. ten days gives four days of margin, twelve
   leaves two, and thirteen is a plan that works until the first thing goes wrong.
3. **the exit is part of the identity.** a thaw from a new ip is a login from a new place, which is
   exactly the event the thaw exists to avoid. a changed exit is a refusal here, not a warning.
4. **sixty seconds buys presence, not messages.** the app has to come up, connect and show a face.
   anything queued arrives later, and a thaw that waits for a message is a thaw that never finishes.

what this module does not claim: that a thaw keeps a session alive. that is whatsapp's behaviour, and
nothing here has watched a session survive a fortnight on the strength of it, so `plan()` carries
`honest.verified: false` until somebody does.
"""
import datetime as dt
import json
import os
import pathlib

WHATSAPP_LOGOUT_DAYS = 14
THAW_EVERY_DAYS = 10
THAW_CEILING_DAYS = 12
THAW_SECONDS = 60
WARN_DAYS = 13          # a day of margin left: say it loudly rather than quietly thawing again

STATE_ENV = "SPAWNABLES_THAW_STATE"
SESSION_ENV = "WAHA_SESSION"

REFUSES = {
    "thaw-from-a-new-place": "the exit moved, and a login from a new ip is the check the thaw exists to avoid",
    "no-exit-pin": "the exit has to be pinned before the first thaw, or every run is a new place",
    "too-early": "a second wake inside the window buys nothing and costs the session a login it did not need",
    "already-logged-out": "a session that is already out cannot be thawed back: report it, do not pretend",
    "guest-timer": "the schedule runs on the host, because a timer inside a sleeping guest never fires on time",
}


def state_path(env=None):
    env = env or os.environ
    where = env.get(STATE_ENV)
    if where:
        return pathlib.Path(where).expanduser()
    return pathlib.Path.home() / ".local/state/spawnables/thaw.json"


def state(env=None):
    """what the last run left behind: when it ran, from where, and what the session said afterwards."""
    path = state_path(env)
    if not path.exists():
        return {"last_thawed_at": None, "exit_ip": None, "session": None, "runs": 0}
    try:
        held = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"last_thawed_at": None, "exit_ip": None, "session": None, "runs": 0,
                "note": "the state file could not be read, so this run treats the machine as never thawed"}
    return {"last_thawed_at": held.get("last_thawed_at"), "exit_ip": held.get("exit_ip"),
            "session": held.get("session"), "runs": int(held.get("runs") or 0),
            "note": held.get("note")}


def due(last_thawed_at=None, now=None, every_days=THAW_EVERY_DAYS):
    """whether the guest needs waking, how much margin is left, and what happens if nothing runs."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if not last_thawed_at:
        return {"due": True, "days_since": None, "next_due_on": now.date().isoformat(),
                "margin_days": WHATSAPP_LOGOUT_DAYS,
                "why": "never thawed: the first run is the one that starts the clock"}
    last = dt.datetime.fromisoformat(str(last_thawed_at).replace("Z", "+00:00"))
    if last.tzinfo is None:
        last = last.replace(tzinfo=dt.timezone.utc)
    days = (now - last).total_seconds() / 86400
    margin = WHATSAPP_LOGOUT_DAYS - days
    opened = (last + dt.timedelta(days=int(every_days))).date().isoformat()
    # once the window is open, "next due" is a lie: the honest field is the day it opened
    said = {"due": days >= every_days, "days_since": round(days, 1),
            "next_due_on": None if days >= every_days else opened,
            "due_since": opened if days >= every_days else None,
            "margin_days": round(margin, 1),
            "why": ("inside the window: waking again buys nothing" if days < every_days
                    else "the window is open")}
    if days >= THAW_CEILING_DAYS:
        # twelve days is the ceiling the margin was sized against: past it, one failed run is the logout
        said["why"] = (f"late: {round(days, 1)} days since the last thaw, {round(margin, 1)} days of margin "
                       f"left, and whatsapp logs out at {WHATSAPP_LOGOUT_DAYS}")
        said["late"] = True
    if days >= WHATSAPP_LOGOUT_DAYS:
        said["due"] = True
        said["expired"] = True
        said["why"] = (f"past {WHATSAPP_LOGOUT_DAYS} days: the session is logged out or about to be, and a thaw "
                       "from here is a re-pair rather than a refresh")
    return said


def cron(day_of_month="1,11,21", hour=3, minute=17):
    """the host-side schedule, and the honest arithmetic of what a day-of-month cron actually gives."""
    line = f"{int(minute)} {int(hour)} {day_of_month} * *"
    gaps = _gaps(day_of_month)
    return {"line": line, "max_gap_days": max(gaps), "min_gap_days": min(gaps),
            "within_ceiling": max(gaps) <= THAW_CEILING_DAYS,
            "why": (f"days 1, 11 and 21 of each month give gaps of {sorted(set(gaps))} days across a year, so "
                    f"the longest is {max(gaps)} and the ceiling is {THAW_CEILING_DAYS}; the logout is "
                    f"{WHATSAPP_LOGOUT_DAYS}, and the three-day margin is what a failed run spends"),
            "runs_on": "the host, not the guest",
            "refuses": {"guest-timer": REFUSES["guest-timer"]}}


def _gaps(day_of_month, year=2027):
    days = []
    for month in range(1, 13):
        day = 1
        while True:
            try:
                stamp = dt.date(year, month, day)
            except ValueError:
                break
            if _matches(day, day_of_month):
                days.append(stamp)
            day += 1
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    return gaps or [0]


def _matches(day, pattern):
    """a cron day-of-month field, as far as this needs one: a list, a star, or a star with a step."""
    pattern = str(pattern or "").strip()
    if pattern in ("*", ""):
        return True
    if pattern.startswith("*/"):
        step = int(pattern[2:] or 1)
        return step > 0 and (day - 1) % step == 0
    return day in {int(part) for part in pattern.split(",") if part.strip()}


def plan(machine, exit_ip=None, pinned_exit=None, session=None, last_thawed_at=None, now=None,
         every_days=THAW_EVERY_DAYS, env=None):
    """the wake, as a plan: what is about to happen, on which exit, and what would make it a bad idea."""
    env = env or os.environ
    held = state(env)
    last = last_thawed_at or held.get("last_thawed_at")
    pinned = pinned_exit or held.get("exit_ip")
    window = due(last, now=now, every_days=every_days)
    problems = []

    if not pinned:
        problems.append({"why": REFUSES["no-exit-pin"],
                         "means": "pin the exit the pairing was made from, or the first thaw is a new place"})
    elif exit_ip and str(exit_ip) != str(pinned):
        problems.append({"why": REFUSES["thaw-from-a-new-place"], "pinned": str(pinned), "now": str(exit_ip)})
    if str(session or "").strip().upper() in ("STOPPED", "FAILED", "LOGGED_OUT"):
        problems.append({"why": REFUSES["already-logged-out"], "session": session,
                         "means": "re-pair the phone; a thaw from here cannot bring a logged-out session back"})
    if not window["due"]:
        problems.append({"why": REFUSES["too-early"], "days_since": window["days_since"],
                         "next_due_on": window["next_due_on"]})

    return {
        "ok": not problems,
        "machine": machine,
        "exit_ip": str(exit_ip) if exit_ip else None,
        "pinned_exit": str(pinned) if pinned else None,
        "window": window,
        "seconds_awake": THAW_SECONDS,
        "steps": [
            "the host wakes the guest, which is a resume rather than a boot if the tier kept its memory",
            f"the guest holds for {THAW_SECONDS} seconds: long enough for the app to come up and show a face",
            "the host reads the session's state from the whatsapp gateway and records it with the thaw",
            "the guest goes back to sleep; anything queued arrives when it next wakes, not during this",
        ],
        "buys": "presence, not messages",
        "problems": problems,
        "refuses": REFUSES,
        "honest": {"verified": False,
                   "why": ("no session has been kept alive by this yet: the fourteen-day logout is whatsapp's "
                           "behaviour, and the thaw is the bet that a ten-day wake is inside it")},
    }


def record(exit_ip, session=None, when=None, env=None):
    """write down that a thaw happened, from where, and what the session said, so the next run knows."""
    env = env or os.environ
    path = state_path(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    when = when or dt.datetime.now(dt.timezone.utc)
    held = state(env)
    row = {"last_thawed_at": when.replace(microsecond=0).isoformat(),
           "exit_ip": str(exit_ip) if exit_ip else held.get("exit_ip"),
           "session": (str(session).upper() if session else None),
           "runs": int(held.get("runs") or 0) + 1}
    if held.get("note"):
        row["note"] = held["note"]
    path.write_text(json.dumps(row, indent=1), encoding="utf-8")
    return {"ok": True, "state": str(path), **row}


def main(argv=None):
    """python -m spawnables.thaw [--machine NAME] [--exit-ip IP] [--session STATE] [--ran]"""
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)

    def arg(name, dflt=None):
        return argv[argv.index(name) + 1] if name in argv else dflt

    machine = arg("--machine")
    exit_ip = arg("--exit-ip")
    session = arg("--session", os.environ.get(SESSION_ENV))
    said = plan(machine, exit_ip=exit_ip, session=session)
    if "--ran" in argv and said["ok"]:
        said["recorded"] = record(exit_ip, session=session)
    print(json.dumps(said, indent=1))
    # too early is a normal skip for a scheduled run, not a failure: a timer that exits 1 nine days out of ten
    # is a timer whose failure signal means nothing
    skips = {REFUSES["too-early"]}
    return 0 if said["ok"] or {p["why"] for p in said["problems"]} <= skips else 1


if __name__ == "__main__":
    raise SystemExit(main())
