import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import BASE_TOML, make_booth, run, tmpdir, write  # noqa: E402

OLD_TOML = (BASE_TOML.replace('wave = "w2"', 'wave = "w1"').replace("runs/w2", "runs/w1")
            .replace('pin = "aaaa1111"', 'pin = "bbbb2222cccc3333"')
            .replace("stale = []", 'stale = ["SEED_MEAN = 41.7"]'))


class Sweep(unittest.TestCase):
    def setUp(self):
        root = tmpdir(self)
        self.old = make_booth(root, OLD_TOML, name="booth-build")
        self.new = make_booth(root, name="booth-build-w2")
        self.env = dict(os.environ, SHINKA_PROJECT=os.path.join(self.new, ".shinka", "PROJECT.md"))

    def sweep(self, *args):
        r = run("sweep.py", ["--old-booth", self.old, *args], env=self.env)
        return r, (json.loads(r.stdout) if r.stdout.strip() else None)

    def test_stale_names_from_the_old_booth_are_found(self):
        write(os.path.join(self.new, "tests", "canary.py"), f"BOOTH = '{self.old}'\nRUN = 'runs/w1'\n")
        write(os.path.join(self.new, "evaluate.py"), "PIN = 'bbbb222'\nSEED_MEAN = 41.7\n")
        r, out = self.sweep()
        self.assertEqual(r.returncode, 1, r.stderr)
        found = {(os.path.basename(h["file"]), h["needle"]) for h in out["hits"]}
        self.assertIn(("canary.py", self.old), found)
        self.assertIn(("canary.py", "runs/w1"), found)
        self.assertIn(("evaluate.py", "bbbb222"), found)            # the short form of the old pin
        self.assertIn(("evaluate.py", "SEED_MEAN = 41.7"), found)   # the old booth's own [sweep] stale
        with open(os.path.join(self.new, ".shinka", "sweep.json")) as f:
            self.assertFalse(json.load(f)["clean"])

    def test_the_wave_name_matches_as_a_word_only(self):
        write(os.path.join(self.new, "a.py"), "x = 'w10'\ny = 'w1_briefs'\nz = 'hw1x'\n")
        r, out = self.sweep()
        lines = sorted(h["line"] for h in out["hits"] if h["needle"] == "w1")
        self.assertEqual(lines, [2])

    def test_excluded_folders_and_binary_files_are_not_swept(self):
        write(os.path.join(self.new, "runs", "w1", "log.txt"), "runs/w1 everywhere\n")
        write(os.path.join(self.new, "data", "catalog.json"), "runs/w1\n")
        with open(os.path.join(self.new, "blob.bin"), "wb") as f:
            f.write(b"\x00\x01runs/w1")
        r, out = self.sweep()
        self.assertEqual(r.returncode, 0, out)
        self.assertTrue(out["clean"])

    def test_justified_hits_are_listed_and_do_not_fail(self):
        write(os.path.join(self.new, "PLAN.md"), "Copied from runs/w1 on 2026-11-23.\n")
        toml = BASE_TOML.replace("allow = []", 'allow = [{ needle = "runs/w1", path = "PLAN.md", '
                                               'reason = "history" }]')
        make_booth(os.path.dirname(self.new), toml, name="booth-build-w2")
        r, out = self.sweep()
        self.assertEqual(r.returncode, 0, out)
        self.assertEqual(out["justified"][0]["reason"], "history")


class Repin(unittest.TestCase):
    def setUp(self):
        self.booth = make_booth(tmpdir(self))
        self.env = dict(os.environ, SHINKA_PROJECT=os.path.join(self.booth, ".shinka", "PROJECT.md"))
        write(os.path.join(self.booth, "seeds", "a.py"), "# rendered at aaaa1111\n")
        write(os.path.join(self.booth, "task_sys_msg.md"), "task\n")
        self.rule = os.path.join(self.booth, "runs", "w2", "verdict_rule.md")
        write(self.rule, "rule at aaaa1111\n")
        run("rule_sha.py", ["log", self.rule], env=self.env)

    def repin(self, *args):
        r = run("repin.py", list(args), env=self.env)
        return r, (json.loads(r.stdout) if r.stdout.strip() else None)

    def test_same_pin_is_unchanged(self):
        r, out = self.repin("plan", "--new", "aaaa1111ffff")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out["unchanged"])

    def test_plan_lists_what_the_new_pin_invalidates(self):
        r, out = self.repin("plan", "--new", "dddd4444")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(out["old"], "aaaa1111")
        derived = {os.path.relpath(d["path"], self.booth): d["mentions_old"] for d in out["derived"]}
        self.assertEqual(derived, {"seeds/a.py": True, "task_sys_msg.md": False})
        self.assertEqual(out["steps"], ["git -C pin archive dddd4444 | tar -x -C pin"])
        self.assertEqual(os.path.relpath(out["rules"][0]["path"], self.booth), "runs/w2/verdict_rule.md")
        self.assertTrue(os.path.isfile(os.path.join(self.booth, ".shinka", "repin.json")))

    def test_check_reports_stale_derived_files_outside_the_sweep(self):
        toml = BASE_TOML.replace('exclude = ["runs/**", "data/**"]', 'exclude = ["runs/**", "data/**", "seeds/**"]')
        booth = make_booth(os.path.dirname(self.booth), toml, name=os.path.basename(self.booth))
        write(os.path.join(booth, "seeds", "b.py"), "# rendered at aaaa1111\n")
        self.repin("plan", "--new", "dddd4444")
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 1, r.stderr)
        stale = [p for p in out["problems"] if "still names the old pin" in p]
        self.assertEqual(sorted(p.split(" ")[0] for p in stale if p.startswith("seeds/")), ["seeds/a.py", "seeds/b.py"])

    def test_check_follows_a_rule_that_moved_to_a_new_path(self):
        self.repin("plan", "--new", "dddd4444")
        time.sleep(0.05)
        proj = os.path.join(self.booth, ".shinka", "PROJECT.md")
        with open(proj) as f:
            text = f.read()
        with open(proj, "w") as f:
            f.write(text.replace('pin = "aaaa1111"', 'pin = "dddd4444"')
                    .replace('rules = ["runs/w2/verdict_rule.md"]', 'rules = ["runs/w3/verdict_rule.md"]'))
        write(os.path.join(self.booth, "seeds", "a.py"), "# rendered at dddd4444\n")
        write(os.path.join(self.booth, "task_sys_msg.md"), "task\n")
        new_rule = os.path.join(self.booth, "runs", "w3", "verdict_rule.md")
        write(new_rule, "rule at dddd4444\n")
        run("rule_sha.py", ["log", new_rule], env=self.env)
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 0, out)

    def test_check_fails_until_everything_is_rebuilt(self):
        self.repin("plan", "--new", "dddd4444")
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 1)
        problems = " ".join(out["problems"])
        self.assertIn("pin", problems)
        self.assertIn("seeds/a.py", problems)
        self.assertIn("verdict_rule.md", problems)

        time.sleep(0.05)
        proj = os.path.join(self.booth, ".shinka", "PROJECT.md")
        with open(proj) as f:
            text = f.read()
        with open(proj, "w") as f:
            f.write(text.replace('pin = "aaaa1111"', 'pin = "dddd4444"'))
        write(os.path.join(self.booth, "seeds", "a.py"), "# rendered at dddd4444\n")
        write(os.path.join(self.booth, "task_sys_msg.md"), "task\n")
        new_rule = os.path.join(self.booth, "new_rule.md")
        write(new_rule, "rule at dddd4444\n")
        run("rule_sha.py", ["relog", self.rule, "--from", new_rule, "--reason", "new pin"], env=self.env)
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 0, out)

    def rebuild_all_but_the_rule(self):
        time.sleep(0.05)
        proj = os.path.join(self.booth, ".shinka", "PROJECT.md")
        with open(proj) as f:
            text = f.read()
        with open(proj, "w") as f:
            f.write(text.replace('pin = "aaaa1111"', 'pin = "dddd4444"'))
        write(os.path.join(self.booth, "seeds", "a.py"), "# rendered at dddd4444\n")
        write(os.path.join(self.booth, "task_sys_msg.md"), "task\n")

    def log_pinless_rule(self):
        os.remove(self.rule + ".sha.json")
        write(self.rule, "promote when the composite gains\n")
        run("rule_sha.py", ["log", self.rule], env=self.env)

    def test_an_unchanged_logged_rule_that_names_no_pin_passes(self):
        self.log_pinless_rule()
        self.repin("plan", "--new", "dddd4444")
        self.rebuild_all_but_the_rule()
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 0, out)

    def test_a_rule_edited_since_its_log_fails(self):
        self.log_pinless_rule()
        self.repin("plan", "--new", "dddd4444")
        self.rebuild_all_but_the_rule()
        write(self.rule, "promote when anything moves\n")
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("changed since it was logged", " ".join(out["problems"]))

    def test_an_old_rule_naming_the_old_pin_still_fails(self):
        self.repin("plan", "--new", "dddd4444")
        self.rebuild_all_but_the_rule()
        r, out = self.repin("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("verdict_rule.md names the old pin", " ".join(out["problems"]))


if __name__ == "__main__":
    unittest.main()
