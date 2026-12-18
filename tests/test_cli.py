"""The command line: exit codes, and the plan that must not be trusted blindly."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from dupes import cli


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = self.folder.name
        with open(os.path.join(self.root, "a.jpg"), "wb") as handle:
            handle.write(b"photo")
        with open(os.path.join(self.root, "b.jpg"), "wb") as handle:
            handle.write(b"photo")

    def tearDown(self):
        self.folder.cleanup()

    def test_scan_with_duplicates_exits_one_because_a_person_has_to_decide(self):
        code, out, _ = run("scan", "--in", self.root)
        self.assertEqual(code, 1)
        self.assertIn("Duplicate groups: 1", out)

    def test_scan_of_a_clean_folder_exits_zero(self):
        os.remove(os.path.join(self.root, "b.jpg"))
        code, out, _ = run("scan", "--in", self.root)
        self.assertEqual(code, 0)
        self.assertIn("No duplicate files.", out)

    def test_scan_json_carries_the_counters_that_show_the_saving(self):
        code, out, _ = run("scan", "--in", self.root, "--json")
        payload = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(payload["files"], 2)
        self.assertEqual(payload["pairs_if_compared"], 1)
        self.assertEqual(payload["groups"][0]["wasted_bytes"], 5)

    def test_plan_writes_a_file_and_touches_nothing(self):
        plan_path = os.path.join(self.root, "plan.json")
        code, out, _ = run("plan", "--in", self.root, "--write", plan_path)
        self.assertEqual(code, 1)
        self.assertTrue(os.path.exists(plan_path))
        self.assertTrue(os.path.exists(os.path.join(self.root, "a.jpg")))
        self.assertTrue(os.path.exists(os.path.join(self.root, "b.jpg")))

    def test_apply_and_undo_through_the_command_line(self):
        plan_path = os.path.join(self.root, "plan.json")
        journal = os.path.join(self.root, "journal.jsonl")
        run("plan", "--in", self.root, "--write", plan_path)
        code, _, _ = run("apply", "--plan", plan_path, "--journal", journal, "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(os.path.join(self.root, "b.jpg")))
        code, _, _ = run("apply", "--plan", plan_path, "--journal", journal)
        self.assertEqual(code, 0)
        code, _, _ = run("undo", "--journal", journal)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(os.path.join(self.root, "b.jpg")))

    def test_a_missing_folder_exits_two_with_one_sentence(self):
        code, out, err = run("scan", "--in", os.path.join(self.root, "nope"))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("not a folder", err)

    def test_a_plan_file_that_is_not_a_plan_exits_two(self):
        junk = os.path.join(self.root, "junk.json")
        with open(junk, "w", encoding="utf-8") as handle:
            handle.write("hello")
        code, _, err = run("apply", "--plan", junk)
        self.assertEqual(code, 2)
        self.assertIn("not a plan file", err)

    def test_arabic_output_is_a_real_language(self):
        code, out, _ = run("scan", "--in", self.root, "--lang", "ar")
        self.assertEqual(code, 1)
        self.assertIn("مجموعات متكررة", out)

    def test_help_names_every_command_and_the_exit_codes(self):
        code, out, _ = run("--help")
        self.assertEqual(code, 0)
        for word in ("scan", "plan", "apply", "undo", "exit"):
            self.assertIn(word, out)

    def test_an_unknown_command_exits_two(self):
        code, _, err = run("delete-everything")
        self.assertEqual(code, 2)
        self.assertIn("unknown command", err)


if __name__ == "__main__":
    unittest.main()
