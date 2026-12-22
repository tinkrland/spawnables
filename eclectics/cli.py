"""a cli so the lane can be read and asked from a terminal."""
import argparse
import json
import sys

from . import entries as E
from .plan import PlanError, card, plan, table


def cmd_card(_a):
    print(json.dumps(card(), indent=2))
    return 0


def cmd_list(_a):
    for row in table():
        print(f"  {row['entry']:16} native {row['native']:15} virtualised {row['virtualised']}")
    return 0


def cmd_plan(a):
    got = plan(a.entry, a.mode, wants=a.want or None)
    print(json.dumps(got, indent=2))
    return 0 if got["ok"] else 1


def cmd_table(_a):
    print(json.dumps(table(), indent=2))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="eclectics", description=card()["line"])
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("card").set_defaults(fn=cmd_card)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("table").set_defaults(fn=cmd_table)
    pl = sub.add_parser("plan", help="can this be served, in this mode, with these verbs")
    pl.add_argument("entry")
    pl.add_argument("--mode", default="native", choices=list(E.MODES))
    pl.add_argument("--want", action="append", help="a verb you need; repeatable")
    pl.set_defaults(fn=cmd_plan)
    args = p.parse_args(argv)
    if not getattr(args, "fn", None):
        return cmd_card(args)
    try:
        return args.fn(args)
    except (KeyError, PlanError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
