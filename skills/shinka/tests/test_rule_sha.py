import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import make_booth, run, tmpdir  # noqa: E402

S = "rule_sha.py"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class RuleSha(unittest.TestCase):
    def setUp(self):
        self.booth = make_booth(tmpdir(self))
        self.rule = os.path.join(self.booth, "runs", "w2", "verdict_rule.md")
        with open(self.rule, "w") as f:
            f.write("# Rule\nbar: 2 sd\n")
        self.env = dict(os.environ, SHINKA_PROJECT=os.path.join(self.booth, ".shinka", "PROJECT.md"))

    def log(self, *args):
        return run(S, list(args), env=self.env)

    def record(self):
        with open(self.rule + ".sha.json") as f:
            return json.load(f)

    def test_log_writes_sha_and_mtime_beside_the_rule(self):
        r = self.log("log", self.rule)
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.record()
        self.assertEqual(rec["sha256"], sha(self.rule))
        self.assertIn("mtime", rec)
        self.assertIn("logged_at", rec)

    def test_second_log_refuses(self):
        self.log("log", self.rule)
        r = self.log("log", self.rule)
        self.assertEqual(r.returncode, 1)
        self.assertIn("relog", r.stderr)

    def test_log_refuses_once_generation_0_has_a_score(self):
        m = os.path.join(self.booth, "runs", "w2", "results", "gen_0", "results")
        os.makedirs(m)
        open(os.path.join(m, "metrics.json"), "w").close()
        r = self.log("log", self.rule)
        self.assertEqual(r.returncode, 1)
        self.assertIn("generation 0", r.stderr)
        self.assertFalse(os.path.exists(self.rule + ".sha.json"))

    def test_verify_passes_then_catches_drift(self):
        self.log("log", self.rule)
        self.assertEqual(self.log("verify", self.rule).returncode, 0)
        with open(self.rule, "a") as f:
            f.write("bar: 1 sd\n")
        r = self.log("verify", self.rule)
        self.assertEqual(r.returncode, 1)
        self.assertIn("changed", r.stderr)

    def test_verify_with_no_path_checks_every_project_rule(self):
        self.assertEqual(self.log("verify").returncode, 2)      # listed rule, never logged
        self.log("log", self.rule)
        self.assertEqual(self.log("verify").returncode, 0)

    def test_relog_archives_the_old_rule_and_records_why(self):
        self.log("log", self.rule)
        old_sha = sha(self.rule)
        new = os.path.join(self.booth, "new_rule.md")
        with open(new, "w") as f:
            f.write("# Rule\nbar: 3 sd, pooled\n")
        r = self.log("relog", self.rule, "--from", new, "--reason", "per-set gate fails 42% of reference sets")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.record()
        self.assertEqual(rec["sha256"], sha(new))
        self.assertEqual(rec["history"][0]["sha256"], old_sha)
        self.assertIn("42%", rec["history"][0]["reason"])
        archived = os.path.join(os.path.dirname(self.rule), rec["history"][0]["archived_as"])
        self.assertEqual(sha(archived), old_sha)
        with open(self.rule) as f:
            self.assertIn("pooled", f.read())

    def test_relog_refuses_when_the_project_cannot_be_read(self):
        self.log("log", self.rule)
        new = os.path.join(self.booth, "new_rule.md")
        with open(new, "w") as f:
            f.write("bar: 1 sd\n")
        with open(os.path.join(self.booth, ".shinka", "PROJECT.md"), "w") as f:
            f.write("```toml\n[verdict\n```\n")             # unparseable
        r = self.log("relog", self.rule, "--from", new, "--reason", "late evidence")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("cannot confirm generation 0", r.stderr)
        self.assertEqual(self.record()["sha256"], sha(self.rule))   # rule untouched

    def test_missing_files_exit_2_and_a_deleted_rule_fails_verify(self):
        self.assertEqual(self.log("log", self.rule + ".nope").returncode, 2)
        new = os.path.join(self.booth, "new_rule.md")
        open(new, "w").close()
        self.assertEqual(self.log("relog", self.rule, "--from", new, "--reason", "x").returncode, 2)  # never logged
        self.log("log", self.rule)
        os.remove(self.rule)
        self.assertNotEqual(self.log("verify", self.rule).returncode, 0)

    def test_relog_needs_a_reason_and_no_generation_0_score(self):
        self.log("log", self.rule)
        new = os.path.join(self.booth, "new_rule.md")
        open(new, "w").close()
        self.assertNotEqual(self.log("relog", self.rule, "--from", new, "--reason", " ").returncode, 0)
        m = os.path.join(self.booth, "runs", "w2", "results", "gen_0", "results")
        os.makedirs(m)
        open(os.path.join(m, "metrics.json"), "w").close()
        r = self.log("relog", self.rule, "--from", new, "--reason", "late evidence")
        self.assertEqual(r.returncode, 1)
        self.assertIn("new wave", r.stderr)


if __name__ == "__main__":
    unittest.main()
