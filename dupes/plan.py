"""What to do about it, written down before anything moves.

Nothing here deletes. A plan lists the copy to keep and the copies to drop, and
applying it moves the drops into a trash folder inside the folder being tidied, one
journal line per file, so a mistake is a move back rather than a loss. Applying a
plan refuses to touch a file whose size or content changed after the plan was made,
because the plan is a claim about the files as they were.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field

from dupes.scan import Scan, TRASH_PREFIX


class PlanError(ValueError):
    """A plan that cannot be applied safely, said in one sentence."""


@dataclass
class Entry:
    """One file the plan names."""

    path: str
    size: int
    full: str


@dataclass
class GroupPlan:
    """One duplicate group: the copy to keep, and the copies to move."""

    keep: Entry
    drop: list[Entry]

    @property
    def freed_bytes(self) -> int:
        return sum(entry.size for entry in self.drop)


@dataclass
class Plan:
    """The whole decision, before it is made."""

    root: str
    groups: list[GroupPlan] = field(default_factory=list)
    created: str = ""

    @property
    def freed_bytes(self) -> int:
        return sum(group.freed_bytes for group in self.groups)

    @property
    def moves(self) -> int:
        return sum(len(group.drop) for group in self.groups)


def choose_keeper(paths: list[str]) -> str:
    """The copy to keep: the oldest, then the shortest path, then the name.

    Oldest because a copy that has been there longest is the one other things may
    already point at; shortest path because it is the one easiest to find again.
    """
    def key(path: str):
        try:
            mtime = os.stat(path).st_mtime
        except OSError:
            mtime = float("inf")
        return (mtime, len(path), path)
    return sorted(paths, key=key)[0]


def make_plan(scan: Scan) -> Plan:
    """Turn a scan into a plan."""
    plan = Plan(root=scan.root, created=dt.datetime.now().isoformat(timespec="seconds"))
    for group in scan.groups:
        if len(group.paths) < 2:
            continue                      # a group of one is not a duplicate
        keep = choose_keeper(group.paths)
        keeper = next(item for item in group.prints if item.path == keep)
        plan.groups.append(GroupPlan(
            Entry(keeper.path, keeper.size, keeper.full),
            [Entry(item.path, item.size, item.full) for item in group.prints
             if item.path != keep]))
    return plan


def as_json(plan: Plan) -> dict:
    return {
        "root": plan.root,
        "created": plan.created,
        "freed_bytes": plan.freed_bytes,
        "groups": [{
            "keep": {"path": group.keep.path, "size": group.keep.size, "sha256": group.keep.full},
            "drop": [{"path": entry.path, "size": entry.size, "sha256": entry.full}
                     for entry in group.drop],
        } for group in plan.groups],
    }


def write_plan(plan: Plan, path: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(as_json(plan), handle, ensure_ascii=False, indent=1)
        handle.write("\n")


def read_plan(path: str) -> Plan:
    """Read a plan back, checking the shape rather than trusting the file."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as problem:
        raise PlanError(f"cannot read {path}: {problem.strerror or problem}") from None
    except json.JSONDecodeError as problem:
        raise PlanError(f"{path} is not a plan file: {problem}") from None
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        raise PlanError(f"{path} is not a plan file")
    plan = Plan(root=str(data.get("root", "")), created=str(data.get("created", "")))
    seen: set[str] = set()
    for group in data["groups"]:
        try:
            keep = group["keep"]
            entries = [Entry(str(keep["path"]), int(keep["size"]), str(keep.get("sha256", "")))]
            entries += [Entry(str(item["path"]), int(item["size"]), str(item.get("sha256", "")))
                        for item in group["drop"]]
        except (KeyError, TypeError, ValueError):
            raise PlanError(f"{path} has a group that is not a plan entry") from None
        for entry in entries:
            if not inside(entry.path, plan.root):
                raise PlanError(f"{path} names a file outside the folder it tidies: {entry.path}")
            if entry.path in seen:
                raise PlanError(f"{path} names the same file twice: {entry.path}")
            seen.add(entry.path)
        if len(entries) < 2:
            raise PlanError(f"{path} has a group with nothing to drop")
        plan.groups.append(GroupPlan(entries[0], entries[1:]))
    return plan


def inside(path: str, root: str) -> bool:
    """True when path is the root or lives under it, after links are resolved."""
    if not path or not root:
        return False
    try:
        where = os.path.realpath(path)
        home = os.path.realpath(root)
        return os.path.commonpath([where, home]) == home
    except (OSError, ValueError):
        return False


def _free_target(target: str) -> str:
    """A name in the trash that is not already taken, so nothing is overwritten."""
    if not os.path.exists(target):
        return target
    stem, extension = os.path.splitext(target)
    for attempt in range(2, 1000):
        candidate = f"{stem} ({attempt}){extension}"
        if not os.path.exists(candidate):
            return candidate
    raise PlanError(f"no free name in the trash for {target}")


def _same_as_planned(entry: Entry) -> str | None:
    """None when the file still matches the plan, or the reason it does not."""
    if not os.path.isfile(entry.path):
        return "it is gone"
    try:
        size = os.stat(entry.path).st_size
        if size != entry.size:
            return f"its size changed ({entry.size} to {size})"
        if entry.full:
            digest = hashlib.sha256()
            with open(entry.path, "rb") as handle:
                for block in iter(lambda: handle.read(64 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != entry.full:
                return "its content changed"
    except OSError as problem:
        return f"it cannot be read now ({problem.strerror or problem})"
    return None


def trash_folder(root: str) -> str:
    """Where the moved files go: inside the folder being tidied, never outside it."""
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(root, f"{TRASH_PREFIX}{stamp}")


def apply_plan(plan: Plan, journal_path: str, dry_run: bool = False) -> list[dict]:
    """Move the drops into a trash folder, one journal line each.

    Refuses the whole plan if the copy meant to be kept is missing, and skips one
    file, with the reason, if it changed since the plan was made.
    """
    for group in plan.groups:
        if not group.keep.path or not os.path.isfile(group.keep.path):
            raise PlanError(f"the copy meant to be kept is missing: {group.keep.path}")
        if not group.drop:
            raise PlanError(f"a group with nothing to drop: {group.keep.path}")
        changed = _same_as_planned(group.keep)
        if changed:
            raise PlanError(f"the copy meant to be kept has {changed}: {group.keep.path}")
        for entry in group.drop:
            if not inside(entry.path, plan.root):
                raise PlanError(f"the plan names a file outside the folder it tidies: {entry.path}")
    trash = trash_folder(plan.root)
    records: list[dict] = []
    for group in plan.groups:
        for entry in group.drop:
            problem = _same_as_planned(entry)
            if problem:
                records.append({"path": entry.path, "moved_to": None, "skipped": problem})
                continue
            target = _free_target(os.path.join(trash, os.path.relpath(entry.path, plan.root)))
            if not dry_run:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                # The journal line goes down before the file moves: a move nobody
                # wrote down is a file nobody can put back.
                with open(journal_path, "a", encoding="utf-8") as journal:
                    journal.write(json.dumps({"moved_from": entry.path, "moved_to": target,
                                              "sha256": entry.full}, ensure_ascii=False) + "\n")
                try:
                    shutil.move(entry.path, target)
                except OSError as problem:
                    with open(journal_path, "a", encoding="utf-8") as journal:
                        journal.write(json.dumps({"cancelled": entry.path}, ensure_ascii=False) + "\n")
                    records.append({"path": entry.path, "moved_to": None,
                                    "skipped": f"the move failed: {problem.strerror or problem}"})
                    continue
            records.append({"path": entry.path, "moved_to": None if dry_run else target,
                            "skipped": None})
    return records


def undo_journal(journal_path: str) -> list[dict]:
    """Put everything in a journal back where it came from."""
    try:
        with open(journal_path, "r", encoding="utf-8") as handle:
            lines = [json.loads(line) for line in handle if line.strip()]
    except OSError as problem:
        raise PlanError(f"cannot read {journal_path}: {problem.strerror or problem}") from None
    except json.JSONDecodeError as problem:
        raise PlanError(f"{journal_path} is not a journal: {problem}") from None
    records = []
    cancelled: set[str] = set()
    for line in reversed(lines):
        if line.get("cancelled"):
            cancelled.add(line["cancelled"])
            continue
        if line.get("moved_from") in cancelled:
            # A move that was written down and then failed: there is nothing to put
            # back, and saying so would be a false alarm.
            cancelled.discard(line["moved_from"])
            continue
        source, target = line.get("moved_to"), line.get("moved_from")
        if not source or not target:
            continue
        if not os.path.isfile(source):
            records.append({"path": target, "restored": False, "reason": "the moved copy is gone"})
            continue
        if os.path.exists(target):
            records.append({"path": target, "restored": False, "reason": "something is there now"})
            continue
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        shutil.move(source, target)
        records.append({"path": target, "restored": True, "reason": None})
    return records
