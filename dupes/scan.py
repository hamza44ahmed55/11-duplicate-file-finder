"""Walking a folder without falling over, and grouping what it finds.

A real folder contains things that are not files: a symlink pointing at a disk that
is not plugged in, a directory somebody else owns, a file deleted between the listing
and the read. A tool that stops at the first of those is a tool nobody runs twice, so
every one of them is collected with the reason and the walk carries on.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dupes.fingerprint import Counters, FilePrint, fingerprint_all, duplicates_by_content

TRASH_PREFIX = ".dupes-trash-"   # the folder apply_plan moves copies into


@dataclass(frozen=True)
class Skipped:
    """One thing the walk could not use, and why, in words."""

    path: str
    reason: str


@dataclass
class Group:
    """Files that are the same file."""

    size: int
    prints: list[FilePrint]

    @property
    def wasted_bytes(self) -> int:
        """What deleting every copy but one would give back."""
        return self.size * (len(self.prints) - 1)

    @property
    def paths(self) -> list[str]:
        return [item.path for item in self.prints]


@dataclass
class Scan:
    """Everything one folder gave up."""

    root: str
    groups: list[Group] = field(default_factory=list)
    counters: Counters = field(default_factory=Counters)
    skipped: list[Skipped] = field(default_factory=list)

    @property
    def duplicate_files(self) -> int:
        return sum(len(group.prints) for group in self.groups)

    @property
    def wasted_bytes(self) -> int:
        return sum(group.wasted_bytes for group in self.groups)


def _note(skipped: list[Skipped]):
    def record(problem: OSError) -> None:
        skipped.append(Skipped(problem.filename or "", problem.strerror or "cannot read"))
    return record


def walk(root: str, follow_symlinks: bool = False) -> tuple[list[str], list[Skipped]]:
    """Every file under root, plus everything that got in the way.

    Symlinks are not followed by default: a link is not a second copy, and following
    one can walk the same tree twice or leave it entirely.
    """
    if not os.path.isdir(root):
        raise NotADirectoryError(f"{root} is not a folder")
    paths: list[str] = []
    skipped: list[Skipped] = []
    for folder, folders, names in os.walk(root, followlinks=follow_symlinks, onerror=_note(skipped)):
        keep = []
        for name in folders:
            full = os.path.join(folder, name)
            if name.startswith(TRASH_PREFIX):
                continue          # our own trash: those copies were already dealt with
            if not follow_symlinks and os.path.islink(full):
                skipped.append(Skipped(full, "a link to a folder, not followed"))
            else:
                keep.append(name)
        folders[:] = keep
        for name in names:
            full = os.path.join(folder, name)
            if os.path.islink(full):
                skipped.append(Skipped(full, "a link, not a file of its own"))
                continue
            if not os.path.isfile(full):
                skipped.append(Skipped(full, "not a regular file"))
                continue
            paths.append(full)
    return sorted(paths), skipped


def find_duplicates(root: str, follow_symlinks: bool = False, min_size: int = 1) -> Scan:
    """Fingerprint a folder and return the groups that are the same file.

    min_size skips files below that size, which is how you avoid a folder of empty
    files all being reported as copies of each other.
    """
    paths, skipped = walk(root, follow_symlinks)
    counters = Counters()
    problems: list[tuple[str, str]] = []
    prints = fingerprint_all(paths, counters, problems, min_size)
    skipped += [Skipped(path, reason) for path, reason in problems]
    groups = []
    for group in duplicates_by_content(prints):
        groups.append(Group(group[0].size, group))
    groups.sort(key=lambda group: (-group.wasted_bytes, group.paths[0]))
    return Scan(root=root, groups=groups, counters=counters, skipped=skipped)
