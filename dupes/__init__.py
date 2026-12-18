"""Finding the same file twice without comparing every pair."""

from dupes.fingerprint import FilePrint, fingerprint_all
from dupes.scan import Group, Scan, find_duplicates, walk
from dupes.plan import Plan, apply_plan, read_plan, undo_journal

__all__ = ["FilePrint", "fingerprint_all", "Group", "Scan", "find_duplicates", "walk",
           "Plan", "apply_plan", "read_plan", "undo_journal"]
