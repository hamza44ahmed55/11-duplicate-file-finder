"""Fingerprints, and why the cheap ones come first.

Comparing every pair of files in a folder of n files is n(n-1)/2 comparisons, each
one a full read of two files. At 200 files that is 19,900 reads; at 2,000 files it is
nearly two million. That is the explosion the roadmap asks about, and the way out is
not a faster comparison, it is doing far fewer of them.

So the order is: size first, because two files of different size cannot be the same
file and the size is already in the directory entry. Only files that share a size are
worth reading, and even then only the first and last few kilobytes are hashed first,
because a difference almost always shows up immediately. The full hash comes last,
and only for files that survived both cheaper tests.

On a folder of real photos that is a handful of full reads instead of thousands, and
the count is reported so the claim can be checked rather than believed.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass

CHUNK = 64 * 1024
EDGE = 4096          # how much of each end is read for the cheap hash


class Unreadable(OSError):
    """A file that could not be read, kept as a sentence rather than a crash."""

    def __init__(self, message: str, reason: str = "") -> None:
        super().__init__(message)
        self.reason = reason or message


@dataclass
class FilePrint:
    """One file, and as much of its fingerprint as was needed to place it."""

    path: str
    size: int
    partial: str = ""
    full: str = ""

    @property
    def name(self) -> str:
        return os.path.basename(self.path)


def size_of(path: str) -> int:
    """The size from the directory entry: one system call, no read."""
    try:
        return os.stat(path).st_size
    except OSError as problem:
        reason = problem.strerror or str(problem)
        raise Unreadable(f"{path}: {reason}", reason) from None


def _hash_edges(path: str, size: int) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        digest.update(handle.read(EDGE))
        if size > EDGE * 2:
            handle.seek(-EDGE, os.SEEK_END)
            digest.update(handle.read(EDGE))
        elif size > EDGE:
            digest.update(handle.read())
    return digest.hexdigest()


def _hash_whole(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass
class Counters:
    """How much work the search actually did."""

    files: int = 0
    size_groups: int = 0          # sizes that more than one file shares
    partial_hashes: int = 0
    full_hashes: int = 0

    @property
    def pairs_if_compared(self) -> int:
        """The number of comparisons the obvious approach would have made."""
        return self.files * (self.files - 1) // 2


def fingerprint_all(paths: list[str], counters: Counters | None = None,
                    problems: list[tuple[str, str]] | None = None,
                    min_size: int = 0) -> list[FilePrint]:
    """Fingerprint every readable path, cheapest test first.

    Files that are alone at their size are dropped after the size check and never
    read at all. The counters record each stage so the report can show the saving
    rather than assert it.

    A file that cannot be opened, or that disappears between the listing and the
    read, is not dropped in silence: it goes into problems as (path, reason), so the
    report can say what it could not look at instead of quietly reporting fewer files
    than the folder holds.
    """
    counted = counters if counters is not None else Counters()
    left_out = problems if problems is not None else []
    by_size: dict[int, list[FilePrint]] = {}
    for path in paths:
        try:
            size = size_of(path)
        except Unreadable as problem:
            left_out.append((path, problem.reason))
            continue
        if size < min_size:
            continue          # below the size asked for: not counted, not read
        by_size.setdefault(size, []).append(FilePrint(path, size))
        counted.files += 1

    prints: list[FilePrint] = []
    for size, group in by_size.items():
        if len(group) == 1:
            prints.extend(group)          # unique by size: never read
            continue
        counted.size_groups += 1
        by_partial: dict[str, list[FilePrint]] = {}
        for item in group:
            try:
                item.partial = _hash_edges(item.path, size)
            except OSError as problem:
                left_out.append((item.path, problem.strerror or "cannot read it"))
                continue
            counted.partial_hashes += 1
            by_partial.setdefault(item.partial, []).append(item)
        for partial, same in by_partial.items():
            if len(same) == 1:
                prints.extend(same)
                continue
            for item in same:
                if size <= EDGE * 2:
                    # The cheap hash already read every byte of a file this small, so
                    # it is the whole-file hash: reading it again would be the exact
                    # waste this tool is about.
                    item.full = item.partial
                    prints.append(item)
                    continue
                try:
                    item.full = _hash_whole(item.path)
                except OSError as problem:
                    left_out.append((item.path, problem.strerror or "cannot read it"))
                    continue
                counted.full_hashes += 1
                prints.append(item)
    return prints


def duplicates_by_content(prints: list[FilePrint]) -> list[list[FilePrint]]:
    """The groups that share a full hash, which is the only claim that matters."""
    groups: dict[tuple[int, str], list[FilePrint]] = {}
    for item in prints:
        if item.full:
            groups.setdefault((item.size, item.full), []).append(item)
    return [sorted(group, key=lambda item: item.path)
            for group in groups.values() if len(group) > 1]
