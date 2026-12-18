# الملفات المتكررة · Duplicate file finder

A phone and a laptop fill up with the same photo saved five times, and nobody
notices until the disk is full. The obvious fix, compare every file with every
other file, is the one that does not scale: 200 files is 19,900 comparisons, and
2,000 files is nearly two million. It also reads every byte of every pair, which on
a folder of photos means hours of disk.

**The idea:** do the cheapest test that can rule a file out, and only move to the
expensive one when the cheap one says maybe. Size first (already in the directory
entry, no read at all), then a hash of the first and last four kilobytes, then the
whole file, and only for the handful that survive. That is what turns a folder of
photos into a few reads instead of millions, and it is the same trick any backup or
deduplication tool uses, so the shape of the answer is worth knowing even if you
never run this one.

Live page: https://hamza44ahmed55.github.io/11-duplicate-file-finder/

## What it does

```bash
python3 dupes.py scan --in ~/Pictures
```

```
Files: 5   Sizes shared: 2   Cheap fingerprints: 5   Whole files read: 2
Comparisons if every pair was compared: 10
Duplicate groups: 1   Extra copies: 1   Space that would come back: 8.8 KB

1. 8.8 KB x 2 (Space that would come back: 8.8 KB)
   /tmp/demo11/a.jpg
   /tmp/demo11/sub/a-copy.jpg

Skipped: 2
Path                     Reason
-----------------------  --------------------------------
/tmp/demo11/link-to-sub  a link to a folder, not followed
/tmp/demo11/link.jpg     a link, not a file of its own
```

The counter line is the point: it prints how many comparisons the obvious approach
would have made next to the work it actually did, so the claim can be checked
rather than believed.

- Two files of different size are never read: they cannot be the same file.
- Files that share a size but differ at either end are dropped after the cheap hash.
- A file no bigger than the two ends put together is read once, not twice: the cheap
  hash already covered every byte, so it is the full hash as well.
- Two empty files are the same file, but they are ignored by default (`--min-size`)
  because a folder of empty files is not a problem worth reporting: below the size
  asked for they are not counted and never read.
- The tool's own `.dupes-trash-<timestamp>` folders are skipped, so scanning a
  folder again after an apply does not report the trash as fresh duplicates.
- Symlinks are reported, not followed (unless you ask with `--follow-links`), and so
  are folders reached through one. A file
  that cannot be opened, or that vanishes between the listing and the read, is named
  with the reason instead of quietly dropping out of the count: one bad entry does
  not stop the walk.
- `--json` for a script.

## Doing something about it

Nothing is ever deleted.

```bash
python3 dupes.py plan  --in ~/Pictures --write plan.json   # decide, touch nothing
python3 dupes.py apply --plan plan.json --journal journal.jsonl --dry-run
python3 dupes.py apply --plan plan.json --journal journal.jsonl
python3 dupes.py undo  --journal journal.jsonl             # put it all back
```

`apply` moves the extra copies into a `.dupes-trash-<timestamp>` folder **inside**
the folder being tidied, one journal line per file, so a mistake is a move back
rather than a loss. It keeps the oldest copy of each group (then the shortest path),
and it refuses the whole plan if the copy it meant to keep has gone or is no longer
the file the plan decided to keep. A file whose size or content changed after the
plan was made is skipped with the reason, because the plan is a claim about the
files as they were. A move that fails is reported and written down as cancelled, and
nothing already in the trash is overwritten.

The plan is a file on disk, so it can be edited: reading one back checks that every
path in it is inside the folder it tidies, that no file is named twice, and that
every group has something to drop. The journal line for a move is written before the
move itself, so a crash in between leaves a note rather than a file nobody can put
back.

Exit codes, so a script can tell the cases apart:

| code | meaning |
| ---- | ------- |
| 0 | nothing left for a person to do |
| 1 | duplicates found and nothing done, or files that changed since the plan |
| 2 | the request was wrong: no such folder, an unreadable plan, an unsafe plan |

## The page

`docs/index.html` does the same three-step fingerprint in the browser, with Arabic
right to left by default and an English toggle. It cannot walk a folder, and says
so: you pick the files, it hashes them with the browser's own `crypto.subtle`, and
it shows the groups, the space that would come back, and the same counters the
command line prints: files, comparisons if every pair was compared, sizes shared,
cheap fingerprints, whole files read. Switching language redraws an answer that is
already on screen instead of leaving it in the other language.

The page keeps the files where they are and reads a range at a time: the two ends of
every file, and the whole of a file only once its ends match another one. Picking a
folder of videos therefore does not pull all of it into the tab, and a file over
200 MB that would need a whole read is listed as skipped rather than confirmed.
Nothing is uploaded and nothing is written.

## Tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'   # scan, plan, apply, undo, CLI
node tests/test_dupes_js.js                             # the browser copy on the same cases
```

The Python tests build their own throwaway folders, so they can test the cases that
matter: two files with the same size and different content, a shared prefix with a
different tail, an unreadable file in the middle of a folder, a link to a folder, a
file that changed between the plan and the apply, and an undo that must not
overwrite something that appeared at the old path.

The browser test covers the same cases, and counts the bytes the engine asks for: a
pair of 100 KB files that differ only at the ends costs two reads of the ends and
nothing more, a file too big to pull into a tab is reported instead of confirmed,
and 31 files need at most a handful of full reads rather than 465 comparisons.

38 Python tests and 23 browser checks.

MIT licensed.

---

المشروع 11 من 100 · Project 11 of 100
