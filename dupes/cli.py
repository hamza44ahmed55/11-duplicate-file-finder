"""Command line for the duplicate finder.

    scan    what is duplicated in this folder, and how much that costs
    plan    write the decision to a file, without touching anything
    apply   move the copies a plan drops into a trash folder, with a journal
    undo    put everything in a journal back where it was

Exit codes, because a script needs to tell these apart:
  0  done, and there is nothing you still have to look at
  1  done, but something needs a person: duplicates found and nothing done, or
     files that changed since the plan was made
  2  the request itself was wrong (no such folder, unreadable plan, unsafe plan)
"""

from __future__ import annotations

import argparse
import json
import sys

from dupes import formatting, plan as planning, scan as scanning


class CliError(Exception):
    """A problem the person can fix, printed without a traceback."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise CliError(message)


def build_parser() -> Parser:
    top = Parser(prog="dupes.py", description="Find the same file twice, cheaply.")
    sub = top.add_subparsers(dest="command", parser_class=Parser)

    scan = sub.add_parser("scan", help="what is duplicated in this folder")
    scan.add_argument("--in", dest="root", required=True, help="the folder to read")
    scan.add_argument("--min-size", type=int, default=1,
                      help="ignore files smaller than this, in bytes")
    scan.add_argument("--follow-links", action="store_true",
                      help="follow symlinks instead of reporting them")
    scan.add_argument("--lang", default="en", choices=["ar", "en"])
    scan.add_argument("--json", action="store_true")

    make = sub.add_parser("plan", help="write the decision to a file, touching nothing")
    make.add_argument("--in", dest="root", required=True)
    make.add_argument("--write", default="dupes-plan.json", help="where to write the plan")
    make.add_argument("--min-size", type=int, default=1)
    make.add_argument("--lang", default="en", choices=["ar", "en"])
    make.add_argument("--json", action="store_true")

    run = sub.add_parser("apply", help="move the copies a plan drops into a trash folder")
    run.add_argument("--plan", required=True)
    run.add_argument("--journal", default="dupes-journal.jsonl")
    run.add_argument("--dry-run", action="store_true", help="say what would move, move nothing")
    run.add_argument("--lang", default="en", choices=["ar", "en"])
    run.add_argument("--json", action="store_true")

    undo = sub.add_parser("undo", help="put everything in a journal back")
    undo.add_argument("--journal", required=True)
    undo.add_argument("--lang", default="en", choices=["ar", "en"])
    undo.add_argument("--json", action="store_true")
    return top


def scan_payload(found) -> dict:
    return {
        "root": found.root,
        "files": found.counters.files,
        "size_groups": found.counters.size_groups,
        "partial_hashes": found.counters.partial_hashes,
        "full_hashes": found.counters.full_hashes,
        "pairs_if_compared": found.counters.pairs_if_compared,
        "groups": [{"size": group.size, "paths": group.paths,
                    "wasted_bytes": group.wasted_bytes} for group in found.groups],
        "wasted_bytes": found.wasted_bytes,
        "skipped": [{"path": item.path, "reason": item.reason} for item in found.skipped],
    }


def cmd_scan(args) -> int:
    found = scanning.find_duplicates(args.root, args.follow_links, args.min_size)
    if args.json:
        print(json.dumps(scan_payload(found), ensure_ascii=False, indent=1))
    else:
        print(formatting.scan_text(found, args.lang))
    return 1 if found.groups else 0


def cmd_plan(args) -> int:
    found = scanning.find_duplicates(args.root, False, args.min_size)
    decision = planning.make_plan(found)
    planning.write_plan(decision, args.write)
    if args.json:
        print(json.dumps(planning.as_json(decision), ensure_ascii=False, indent=1))
    else:
        print(formatting.plan_text(decision, args.lang))
        print()
        print(args.write)
    return 1 if decision.groups else 0


def cmd_apply(args) -> int:
    decision = planning.read_plan(args.plan)
    records = planning.apply_plan(decision, args.journal, args.dry_run)
    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=1))
    else:
        print(formatting.records_text(records, args.lang, args.dry_run))
    return 1 if any(item.get("skipped") for item in records) else 0


def cmd_undo(args) -> int:
    records = planning.undo_journal(args.journal)
    if args.json:
        print(json.dumps(records, ensure_ascii=False, indent=1))
    else:
        restored = [item for item in records if item.get("restored")]
        print(f"{formatting.label(args.lang, 'restored')}: {len(restored)}")
        for item in records:
            if not item.get("restored"):
                print(f"  {item['path']}  ({item['reason']})")
    return 1 if any(not item.get("restored") for item in records) else 0


HANDLERS = {"scan": cmd_scan, "plan": cmd_plan, "apply": cmd_apply, "undo": cmd_undo}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] in ("-h", "--help", "help"):
            print("usage: dupes.py <command> [options]")
            print("  scan  --in ~/Pictures")
            print("  plan  --in ~/Pictures --write plan.json")
            print("  apply --plan plan.json --journal journal.jsonl [--dry-run]")
            print("  undo  --journal journal.jsonl")
            print("exit: 0 nothing left to do, 1 something needs a person, 2 the request was wrong")
            return 0
        if not argv:
            raise CliError("no command given (use scan, plan, apply or undo)")
        if argv[0] not in HANDLERS:
            raise CliError(f"unknown command: {argv[0]} (use scan, plan, apply or undo)")
        args = build_parser().parse_args(argv)
        return HANDLERS[args.command](args)
    except CliError as error:
        message = str(error)
    except (planning.PlanError, NotADirectoryError) as error:
        message = str(error)
    except OSError as error:
        message = f"cannot read or write a file: {error.strerror or error}"
    except Exception as error:  # never show a traceback over somebody's photos
        message = f"unexpected error: {error}"
    print(f"error: {' '.join(message.split())}", file=sys.stderr)
    return 2
