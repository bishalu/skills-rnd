import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import HOOKS, SCRIPTS, run, tmpdir  # noqa: E402


def hook(payload, raw=None):
    data = raw if raw is not None else json.dumps(payload)
    return run(os.path.join(HOOKS, "guard.py"), [], stdin=data, timeout=10)


class Guard(unittest.TestCase):
    def setUp(self):
        self.dir = tmpdir(self)
        self.rule = os.path.join(self.dir, "verdict_rule.md")
        with open(self.rule, "w") as f:
            f.write("bar\n")
        with open(self.rule + ".sha.json", "w") as f:
            json.dump({"sha256": "x"}, f)
        self.free = os.path.join(self.dir, "PLAN.md")
        open(self.free, "w").close()

    def decision(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout.strip():
            return "allow"
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        return out["permissionDecision"]

    def tool(self, name, **inp):
        return self.decision(hook({"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": inp,
                                   "cwd": self.dir}))

    def bash(self, command):
        return self.tool("Bash", command=command)

    def test_edit_and_write_of_a_logged_rule_are_denied(self):
        self.assertEqual(self.tool("Edit", file_path=self.rule, old_string="bar", new_string="baz"), "deny")
        self.assertEqual(self.tool("Write", file_path=self.rule, content="x"), "deny")
        self.assertEqual(self.tool("MultiEdit", file_path=self.rule, edits=[]), "deny")
        self.assertEqual(self.tool("NotebookEdit", notebook_path=self.rule, new_source="x"), "deny")

    def test_the_lock_record_is_locked_while_its_rule_exists(self):
        self.assertEqual(self.tool("Write", file_path=self.rule + ".sha.json", content="{}"), "deny")
        self.assertEqual(self.bash("rm verdict_rule.md.sha.json"), "deny")
        orphan = os.path.join(self.dir, "gone.md.sha.json")
        open(orphan, "w").close()
        self.assertEqual(self.bash("rm gone.md.sha.json"), "allow")

    def test_guard_and_rule_sha_agree_on_the_record_name(self):
        sys.path.insert(0, HOOKS)
        sys.path.insert(0, SCRIPTS)
        import guard
        import rule_sha
        self.assertEqual(rule_sha.record_path(self.rule), self.rule + guard.RECORD)

    def test_the_denial_names_the_rule_and_the_way_out(self):
        r = hook({"tool_name": "Write", "tool_input": {"file_path": self.rule, "content": "x"}, "cwd": self.dir})
        reason = json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("verdict-first", reason)
        self.assertIn("relog", reason)

    def test_relative_paths_resolve_against_the_payload_cwd(self):
        self.assertEqual(self.tool("Edit", file_path="verdict_rule.md", old_string="a", new_string="b"), "deny")

    def test_other_files_pass(self):
        self.assertEqual(self.tool("Write", file_path=self.free, content="x"), "allow")
        self.assertEqual(self.tool("Read", file_path=self.rule), "allow")

    def test_legacy_rule_sha_json_locks_the_rule_it_hashes(self):
        legacy = os.path.join(self.dir, "legacy")
        os.makedirs(legacy)
        rule = os.path.join(legacy, "verdict_rule.md")
        with open(rule, "w") as f:
            f.write("old bar\n")
        with open(os.path.join(legacy, "rule_sha.json"), "w") as f:
            json.dump({"sha256": hashlib.sha256(b"old bar\n").hexdigest()}, f)
        self.assertEqual(self.tool("Edit", file_path=rule, old_string="a", new_string="b"), "deny")
        other = os.path.join(legacy, "verdict_rule.draft.md")
        with open(other, "w") as f:
            f.write("a different rule\n")
        self.assertEqual(self.tool("Edit", file_path=other, old_string="a", new_string="b"), "allow")

    def test_shell_writes_to_a_logged_rule_are_denied(self):
        for cmd in ["sed -i s/bar/baz/ verdict_rule.md",
                    f"sed -i.bak 's/a/b/' {self.rule}",
                    "echo x > verdict_rule.md",
                    "echo x >> ./verdict_rule.md",
                    "printf x | tee verdict_rule.md",
                    "cp /tmp/new.md verdict_rule.md",
                    "mv verdict_rule.md old.md",
                    "rm -f verdict_rule.md",
                    "perl -pi -e 's/a/b/' verdict_rule.md",
                    "truncate -s 0 verdict_rule.md",
                    "cd . && git checkout -- verdict_rule.md",
                    "dd if=/tmp/a of=verdict_rule.md",
                    "sudo rm verdict_rule.md",
                    "FOO=1 env tee verdict_rule.md",
                    "git mv verdict_rule.md x.md",
                    "git rm verdict_rule.md",
                    "sed --in-place s/a/b/ verdict_rule.md",
                    "install /tmp/a verdict_rule.md",
                    "rsync /tmp/a verdict_rule.md"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)

    def test_multi_line_commands_are_read_line_by_line(self):
        for cmd in ["echo start\nrm verdict_rule.md",
                    "true\nsed -i s/a/b/ verdict_rule.md",
                    "ls \\\n  && rm verdict_rule.md"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)

    def test_a_cd_moves_the_base_for_later_paths(self):
        sub = os.path.join(self.dir, "sub")
        os.makedirs(sub)
        self.assertEqual(self.bash("cd sub && sed -i s/a/b/ ../verdict_rule.md"), "deny")
        self.assertEqual(self.bash("cd sub\necho x > ../verdict_rule.md"), "deny")
        self.assertEqual(self.bash("cd sub && rm verdict_rule.md"), "allow")     # sub/verdict_rule.md is not locked

    def test_heredocs_are_checked_at_their_target_and_their_bodies_skipped(self):
        for cmd in ["cat > verdict_rule.md <<'EOF'\nDon't change this\nEOF",
                    "cat > verdict_rule.md <<EOF\nit's fine\nEOF",
                    "echo it's > verdict_rule.md"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)
        self.assertEqual(self.bash("cat > PLAN.md <<'EOF'\nnever rm verdict_rule.md\nEOF"), "allow")
        self.assertEqual(self.bash("cat > PLAN.md <<'EOF'\nx\nEOF\nrm verdict_rule.md"), "deny")
        self.assertEqual(self.bash("cat <<< 'EOF'\nrm verdict_rule.md"), "deny")

    def test_removing_or_moving_a_folder_that_holds_a_rule_is_denied(self):
        run_dir = os.path.join(self.dir, "runs", "w1")
        os.makedirs(run_dir)
        rule = os.path.join(run_dir, "verdict_rule.md")
        open(rule, "w").close()
        with open(rule + ".sha.json", "w") as f:
            json.dump({"sha256": "x"}, f)
        for cmd in ["rm -rf runs/w1", "rm -r runs", "mv runs/w1 runs/old", "git rm -r runs"]:
            self.assertEqual(self.bash(cmd), "deny", cmd)
        os.makedirs(os.path.join(self.dir, "runs", "w2"))
        self.assertEqual(self.bash("rm -rf runs/w2"), "allow")

    def test_copying_into_the_rule_folder_under_its_name_is_denied(self):
        os.makedirs(os.path.join(self.dir, "new"))
        open(os.path.join(self.dir, "new", "verdict_rule.md"), "w").close()
        self.assertEqual(self.bash("cp new/verdict_rule.md ."), "deny")
        self.assertEqual(self.bash("cp new/verdict_rule.md new2.md"), "allow")

    def test_shell_reads_and_the_relog_script_pass(self):
        for cmd in ["cat verdict_rule.md",
                    "sha256sum verdict_rule.md",
                    "cp verdict_rule.md /tmp/copy.md",
                    "grep bar verdict_rule.md > /tmp/out.txt",
                    "python3 ~/.claude/skills/shinka/scripts/rule_sha.py relog verdict_rule.md --from n.md "
                    "--reason 'late evidence'",
                    "echo x > PLAN.md",
                    "perl -Mstrict -ne print verdict_rule.md",
                    "perl -Ilib -Mwarnings -ne print verdict_rule.md"]:
            self.assertEqual(self.bash(cmd), "allow", cmd)
        self.assertEqual(self.bash("perl -pi -e s/a/b/ verdict_rule.md"), "deny")
        self.assertEqual(self.bash("perl -i.bak -pe s/a/b/ verdict_rule.md"), "deny")

    def test_bad_input_fails_open(self):
        r = hook(None, raw="not json")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
