"""The scan, the plan and the moves, on folders built by the test itself."""

import json
import os
import tempfile
import unittest

from dupes import plan as planning, scan as scanning


class FolderTest(unittest.TestCase):
    """A throwaway folder, and a helper that writes files into it."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = self.folder.name

    def tearDown(self):
        for folder, _, _ in os.walk(self.root):
            os.chmod(folder, 0o700)
        self.folder.cleanup()

    def write(self, name, content, when=None):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path) or self.root, exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(content)
        if when is not None:
            os.utime(path, (when, when))
        return path


class ScanTests(FolderTest):
    def test_the_same_content_under_two_names_is_one_group(self):
        self.write("a.jpg", b"same photo")
        self.write("sub/b.jpg", b"same photo")
        found = scanning.find_duplicates(self.root)
        self.assertEqual(len(found.groups), 1)
        self.assertEqual(sorted(found.groups[0].paths),
                         sorted([os.path.join(self.root, "a.jpg"),
                                 os.path.join(self.root, "sub/b.jpg")]))
        self.assertEqual(found.groups[0].wasted_bytes, 10)

    def test_the_same_size_with_different_content_is_not_a_duplicate(self):
        # The case a size-only tool gets wrong, and the one the cheap fingerprint
        # is for.
        self.write("a.jpg", b"AAAA")
        self.write("b.jpg", b"BBBB")
        self.assertEqual(scanning.find_duplicates(self.root).groups, [])

    def test_files_sharing_a_prefix_but_differing_at_the_end_are_not_duplicates(self):
        head = b"x" * 8192
        self.write("a.bin", head + b"one")
        self.write("b.bin", head + b"two")
        self.assertEqual(scanning.find_duplicates(self.root).groups, [])

    def test_empty_files_are_ignored_unless_asked_for(self):
        self.write("empty1", b"")
        self.write("empty2", b"")
        ignored = scanning.find_duplicates(self.root)
        self.assertEqual(ignored.groups, [])
        self.assertEqual(ignored.counters.files, 0, "below the size asked for is not counted")
        self.assertEqual(ignored.counters.partial_hashes, 0, "and never read")
        self.assertEqual(len(scanning.find_duplicates(self.root, min_size=0).groups), 1)

    def test_a_symlink_is_reported_and_not_followed(self):
        self.write("a.jpg", b"photo")
        os.symlink(os.path.join(self.root, "a.jpg"), os.path.join(self.root, "link.jpg"))
        found = scanning.find_duplicates(self.root)
        self.assertEqual(found.groups, [])
        self.assertEqual([item.reason for item in found.skipped],
                         ["a link, not a file of its own"])

    def test_an_unreadable_file_does_not_stop_the_walk(self):
        self.write("a.jpg", b"photo")
        hidden = self.write("secret.jpg", b"photo")
        os.chmod(hidden, 0o000)
        found = scanning.find_duplicates(self.root)
        self.assertEqual(found.counters.files, 2)
        self.assertEqual(found.groups, [])

    def test_a_file_that_cannot_be_read_is_named_rather_than_dropped(self):
        # A folder is not only the files it can open: the ones it could not are part
        # of the answer, or the count quietly disagrees with the folder.
        self.write("a.jpg", b"photo")
        hidden = self.write("secret.jpg", b"photo")
        os.chmod(hidden, 0o000)
        found = scanning.find_duplicates(self.root)
        self.assertEqual([item.path for item in found.skipped], [hidden])
        self.assertIn("Permission denied", found.skipped[0].reason)

    def test_a_link_to_a_folder_is_reported_and_not_walked(self):
        self.write("sub/a.jpg", b"photo")
        os.symlink(os.path.join(self.root, "sub"), os.path.join(self.root, "link-to-sub"))
        found = scanning.find_duplicates(self.root)
        self.assertEqual([item.path for item in found.skipped],
                         [os.path.join(self.root, "link-to-sub")])
        self.assertEqual(found.skipped[0].reason, "a link to a folder, not followed")

    def test_a_file_smaller_than_both_ends_is_never_read_twice(self):
        # The cheap hash covers every byte of a small file, so it is the full hash.
        self.write("a.jpg", b"same photo")
        self.write("b.jpg", b"same photo")
        found = scanning.find_duplicates(self.root)
        self.assertEqual(len(found.groups), 1)
        self.assertEqual(found.counters.partial_hashes, 2)
        self.assertEqual(found.counters.full_hashes, 0)

    def test_far_fewer_full_reads_than_the_obvious_approach(self):
        # The roadmap's question, answered with the counters.
        for index in range(60):
            self.write(f"file{index}.bin", b"x" * (index + 1))
        self.write("copy-of-one", b"x")
        found = scanning.find_duplicates(self.root)
        self.assertEqual(found.counters.pairs_if_compared, 61 * 60 // 2)
        self.assertLessEqual(found.counters.full_hashes, 4)

    def test_a_trash_folder_from_an_earlier_run_is_not_scanned_again(self):
        # apply moves copies into .dupes-trash-<stamp> inside the folder. Scanning
        # that folder again would report the tool's own trash as fresh duplicates.
        self.write("keep.jpg", b"photo", when=1_600_000_000)
        self.write("drop.jpg", b"photo", when=1_700_000_000)
        decision = planning.make_plan(scanning.find_duplicates(self.root))
        planning.apply_plan(decision, os.path.join(self.root, "journal.jsonl"))
        self.assertEqual(scanning.find_duplicates(self.root).groups, [])

    def test_following_links_reaches_the_folder_behind_one(self):
        self.write("sub/a.jpg", b"photo")
        os.symlink(os.path.join(self.root, "sub"), os.path.join(self.root, "link-to-sub"))
        found = scanning.find_duplicates(self.root, follow_symlinks=True)
        self.assertEqual(len(found.groups), 1)
        self.assertEqual(len(found.groups[0].paths), 2)
        self.assertEqual(found.skipped, [])

    def test_a_folder_that_does_not_exist_is_refused(self):
        with self.assertRaises(NotADirectoryError):
            scanning.find_duplicates(os.path.join(self.root, "nope"))


class PlanTests(FolderTest):
    def test_the_oldest_copy_is_the_one_kept(self):
        older = self.write("older.jpg", b"photo", when=1_600_000_000)
        newer = self.write("newer.jpg", b"photo", when=1_700_000_000)
        decision = planning.make_plan(scanning.find_duplicates(self.root))
        self.assertEqual(decision.groups[0].keep.path, older)
        self.assertEqual([entry.path for entry in decision.groups[0].drop], [newer])

    def test_a_plan_written_and_read_back_is_the_same_plan(self):
        self.write("a.jpg", b"photo")
        self.write("b.jpg", b"photo")
        decision = planning.make_plan(scanning.find_duplicates(self.root))
        path = os.path.join(self.root, "plan.json")
        planning.write_plan(decision, path)
        self.assertEqual(planning.as_json(planning.read_plan(path)), planning.as_json(decision))

    def test_a_file_that_is_not_a_plan_is_refused(self):
        path = self.write("junk.json", b"not a plan")
        with self.assertRaises(planning.PlanError):
            planning.read_plan(path)

    def test_a_plan_that_names_a_file_outside_the_folder_is_refused(self):
        # A plan is a file on disk, so it can be edited. It must not be able to move
        # something that is not in the folder it claims to tidy.
        outside = self.write("elsewhere.txt", b"photo")
        plan = {"root": os.path.join(self.root, "tidy"),
                "groups": [{"keep": {"path": os.path.join(self.root, "tidy", "a.jpg"),
                                     "size": 5, "sha256": ""},
                            "drop": [{"path": outside, "size": 5, "sha256": ""}]}]}
        path = os.path.join(self.root, "plan.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(plan, handle)
        with self.assertRaises(planning.PlanError) as caught:
            planning.read_plan(path)
        self.assertIn("outside the folder", str(caught.exception))

    def test_a_plan_that_names_the_same_file_twice_is_refused(self):
        self.write("a.jpg", b"photo")
        self.write("b.jpg", b"photo")
        decision = planning.make_plan(scanning.find_duplicates(self.root))
        data = planning.as_json(decision)
        data["groups"][0]["drop"].append(dict(data["groups"][0]["keep"]))
        path = os.path.join(self.root, "plan.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        with self.assertRaises(planning.PlanError) as caught:
            planning.read_plan(path)
        self.assertIn("twice", str(caught.exception))


class ApplyTests(FolderTest):
    def setUp(self):
        super().setUp()
        self.keep = self.write("keep.jpg", b"photo", when=1_600_000_000)
        self.drop = self.write("drop.jpg", b"photo", when=1_700_000_000)
        self.decision = planning.make_plan(scanning.find_duplicates(self.root))
        self.journal = os.path.join(self.root, "journal.jsonl")

    def test_applying_moves_the_copy_into_a_trash_folder_inside_the_root(self):
        records = planning.apply_plan(self.decision, self.journal)
        self.assertEqual(records[0]["skipped"], None)
        self.assertFalse(os.path.exists(self.drop))
        self.assertTrue(os.path.exists(self.keep))
        self.assertTrue(records[0]["moved_to"].startswith(
            os.path.join(self.root, planning.TRASH_PREFIX)))
        with open(self.journal, encoding="utf-8") as handle:
            self.assertEqual(json.loads(handle.readline())["moved_from"], self.drop)

    def test_a_dry_run_moves_nothing(self):
        records = planning.apply_plan(self.decision, self.journal, dry_run=True)
        self.assertTrue(os.path.exists(self.drop))
        self.assertIsNone(records[0]["moved_to"])
        self.assertFalse(os.path.exists(self.journal))

    def test_a_file_that_changed_after_the_plan_is_skipped_not_moved(self):
        with open(self.drop, "wb") as handle:
            handle.write(b"different now")
        records = planning.apply_plan(self.decision, self.journal)
        self.assertEqual(records[0]["skipped"], "its size changed (5 to 13)")
        self.assertTrue(os.path.exists(self.drop))

    def test_a_plan_whose_kept_copy_changed_is_refused(self):
        # The plan says "these two files are the same, keep this one". If the one it
        # would keep is no longer that file, moving the other is the wrong move.
        with open(self.keep, "wb") as handle:
            handle.write(b"PHOTO")
        with self.assertRaises(planning.PlanError) as caught:
            planning.apply_plan(self.decision, self.journal)
        self.assertIn("content changed", str(caught.exception))
        self.assertTrue(os.path.exists(self.drop))

    def test_a_move_that_fails_is_reported_and_written_down_as_cancelled(self):
        from unittest import mock
        with mock.patch("dupes.plan.shutil.move", side_effect=OSError(13, "Permission denied")):
            records = planning.apply_plan(self.decision, self.journal)
        self.assertIn("the move failed", records[0]["skipped"])
        self.assertTrue(os.path.exists(self.drop))
        with open(self.journal, encoding="utf-8") as handle:
            lines = [json.loads(line) for line in handle if line.strip()]
        self.assertEqual(lines[-1], {"cancelled": self.drop})
        self.assertEqual(planning.undo_journal(self.journal), [])

    def test_nothing_in_the_trash_is_overwritten(self):
        taken = os.path.join(self.root, "taken.jpg")
        self.write("taken.jpg", b"already here")
        self.assertEqual(planning._free_target(taken), os.path.join(self.root, "taken (2).jpg"))

    def test_a_plan_whose_kept_copy_is_missing_is_refused(self):
        os.remove(self.keep)
        with self.assertRaises(planning.PlanError):
            planning.apply_plan(self.decision, self.journal)

    def test_undo_puts_the_file_back(self):
        planning.apply_plan(self.decision, self.journal)
        records = planning.undo_journal(self.journal)
        self.assertTrue(records[0]["restored"])
        self.assertTrue(os.path.exists(self.drop))

    def test_undo_does_not_overwrite_something_that_appeared(self):
        planning.apply_plan(self.decision, self.journal)
        with open(self.drop, "wb") as handle:
            handle.write(b"a new file with the old name")
        records = planning.undo_journal(self.journal)
        self.assertFalse(records[0]["restored"])
        self.assertEqual(records[0]["reason"], "something is there now")

    def test_undo_of_a_missing_journal_is_refused(self):
        with self.assertRaises(planning.PlanError):
            planning.undo_journal(os.path.join(self.root, "nope.jsonl"))


if __name__ == "__main__":
    unittest.main()
