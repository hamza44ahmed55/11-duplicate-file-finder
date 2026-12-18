"""The lines a person reads: what was found, what it would free, what it skipped."""

from __future__ import annotations

from dupes.fingerprint import Counters
from dupes.plan import Plan
from dupes.scan import Scan

LABELS = {
    "ar": {
        "files": "ملفات", "groups": "مجموعات متكررة", "copies": "نسخ زايدة",
        "wasted": "مساحة ممكن ترجع", "compared": "مقارنات لو قارنّا كل حاجة بالكل",
        "hashed": "ملفات اتقرت كلها", "partial": "بصمات سريعة", "sizegroups": "مقاسات مكررة",
        "keep": "سيب", "drop": "انقل", "freed": "هيرجع", "moves": "ملفات هتتنقل",
        "nothing": "مفيش ملفات متكررة.", "skipped": "حاجات اتخطيناها",
        "plan": "الخطة", "applied": "اتنقل", "restored": "رجع", "bytes": "بايت",
        "reason": "السبب", "path": "المسار",
        "dry": "تجربة بدون تنفيذ: مفيش حاجة اتنقلت.",
        "done": "اتنقلت للزبالة اللي جوه الفولدر، ومفيش حاجة اتمسحت.",
    },
    "en": {
        "files": "Files", "groups": "Duplicate groups", "copies": "Extra copies",
        "wasted": "Space that would come back", "compared": "Comparisons if every pair was compared",
        "hashed": "Whole files read", "partial": "Cheap fingerprints",
        "sizegroups": "Sizes shared", "keep": "keep", "drop": "move", "freed": "frees",
        "moves": "files to move", "nothing": "No duplicate files.", "skipped": "Skipped",
        "plan": "Plan", "applied": "Moved", "bytes": "bytes", "reason": "Reason",
        "path": "Path", "restored": "restored", "dry": "Dry run: nothing was moved.",
        "done": "Moved into the trash folder inside the folder you tidied. Nothing was deleted.",
    },
}


def label(lang: str, key: str) -> str:
    return LABELS.get(lang, LABELS["en"]).get(key, key)


def human(size: float) -> str:
    """A byte count a person can read, without pretending to more precision."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size) < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def table(headers, rows) -> str:
    widths = [len(head) for head in headers]
    for row in rows:
        for index, cell in enumerate(row):
            if index < len(widths):
                widths[index] = max(widths[index], len(cell))
    lines = ["  ".join(head.ljust(widths[i]) for i, head in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * width for width in widths).rstrip())
    for row in rows:
        lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
    return "\n".join(lines)


def counters_text(counters: Counters, lang: str = "en") -> str:
    """The saving, as numbers rather than a claim."""
    return (f"{label(lang, 'files')}: {counters.files}   "
            f"{label(lang, 'sizegroups')}: {counters.size_groups}   "
            f"{label(lang, 'partial')}: {counters.partial_hashes}   "
            f"{label(lang, 'hashed')}: {counters.full_hashes}   "
            f"{label(lang, 'compared')}: {counters.pairs_if_compared}")


def scan_text(scan: Scan, lang: str = "en") -> str:
    lines = [counters_text(scan.counters, lang)]
    if not scan.groups:
        lines.append("")
        lines.append(label(lang, "nothing"))
    else:
        lines.append(f"{label(lang, 'groups')}: {len(scan.groups)}   "
                     f"{label(lang, 'copies')}: {scan.duplicate_files - len(scan.groups)}   "
                     f"{label(lang, 'wasted')}: {human(scan.wasted_bytes)}")
        for number, group in enumerate(scan.groups, start=1):
            lines.append("")
            lines.append(f"{number}. {human(group.size)} x {len(group.prints)} "
                         f"({label(lang, 'wasted')}: {human(group.wasted_bytes)})")
            for path in group.paths:
                lines.append(f"   {path}")
    if scan.skipped:
        lines += ["", f"{label(lang, 'skipped')}: {len(scan.skipped)}"]
        lines.append(table([label(lang, "path"), label(lang, "reason")],
                           [[item.path[:70], item.reason] for item in scan.skipped[:10]]))
        if len(scan.skipped) > 10:
            lines.append(f"... and {len(scan.skipped) - 10} more")
    return "\n".join(lines)


def plan_text(plan: Plan, lang: str = "en") -> str:
    if not plan.groups:
        return label(lang, "nothing")
    lines = [f"{label(lang, 'plan')}: {plan.moves} {label(lang, 'moves')}   "
             f"{label(lang, 'freed')}: {human(plan.freed_bytes)}"]
    for group in plan.groups:
        lines.append("")
        lines.append(f"{label(lang, 'keep')}  {group.keep.path}")
        for entry in group.drop:
            lines.append(f"{label(lang, 'drop')}  {entry.path}   ({label(lang, 'freed')} "
                         f"{human(entry.size)})")
    return "\n".join(lines)


def records_text(records: list[dict], lang: str = "en", dry_run: bool = False) -> str:
    moved = [item for item in records if item.get("skipped") is None]
    skipped = [item for item in records if item.get("skipped")]
    lines = [f"{label(lang, 'applied')}: {len(moved)}"]
    if skipped:
        lines.append(f"{label(lang, 'skipped')}: {len(skipped)}")
        lines.append(table([label(lang, "path"), label(lang, "reason")],
                           [[item["path"][:70], item["skipped"]] for item in skipped]))
    lines.append(label(lang, "dry") if dry_run else label(lang, "done"))
    return "\n".join(lines)
