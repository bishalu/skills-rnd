import json
import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import BASE_TOML, FakeClaude, make_booth, run, tmpdir  # noqa: E402

W = "claude_headless.py"


class Headless(unittest.TestCase):
    def setUp(self):
        self.root = tmpdir(self)
        self.booth = make_booth(self.root)
        self.fake = FakeClaude(self.root)
        self.prompt = os.path.join(self.root, "prompt.txt")
        with open(self.prompt, "w") as f:
            f.write("propose a child")

    def call(self, *extra, env=None):
        args = ["claude", "--prompt-file", self.prompt, "--work-dir", os.path.join(self.booth, "runs", "w2"),
                "--allow", "read-only", "--usage", *extra]
        return run(W, args, env=env or self.fake.env())

    def flags(self, argv, name):
        """Every value that follows `name` up to the next flag."""
        out, i = [], argv.index(name) + 1
        while i < len(argv) and not argv[i].startswith("--"):
            out.append(argv[i])
            i += 1
        return out

    def test_protocol_text_then_one_usage_line(self):
        r = self.call()
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], "the answer")
        usage = json.loads(lines[-1])["usage"]
        self.assertEqual(usage["input_tokens"], 17)
        self.assertEqual(usage["output_tokens"], 7)
        self.assertEqual(usage["cost"], 0.0)
        self.assertEqual(self.fake.calls()[0]["stdin"], "propose a child")

    def test_models_above_opus_are_clamped(self):
        self.call("--model", "claude-fable-5-2")
        self.call("--model", "sonnet")
        argvs = [c["argv"] for c in self.fake.calls()]
        self.assertEqual(self.flags(argvs[0], "--model"), ["opus"])
        self.assertEqual(self.flags(argvs[1], "--model"), ["sonnet"])

    def test_dated_weaker_ids_keep_their_family(self):
        for asked, ran in [("claude-sonnet-4-5-20250929", "sonnet"), ("claude-haiku-4-5-20251001", "haiku"),
                           ("claude-opus-4-1-20250805", "opus")]:
            self.call("--model", asked)
            self.assertEqual(self.flags(self.fake.calls()[-1]["argv"], "--model"), [ran], asked)

    def test_verdict_rules_are_denied_even_without_a_matching_glob(self):
        toml = BASE_TOML.replace('deny = ["data/heldout*", "**/verdict_rule*.md"]', 'deny = []')
        make_booth(self.root, toml)
        self.call()
        deny = self.flags(self.fake.calls()[-1]["argv"], "--disallowedTools")
        rule = os.path.join(self.booth, "runs", "w2", "verdict_rule.md")
        self.assertIn(f"Read(/{rule})", deny)

    def test_an_empty_deny_list_drops_the_flag_and_keeps_dont_ask(self):
        toml = (BASE_TOML.replace('deny = ["data/heldout*", "**/verdict_rule*.md"]', 'deny = []')
                .replace("deny_sibling_runs = true", "deny_sibling_runs = false")
                .replace('rules = ["runs/w2/verdict_rule.md"]', 'rules = []'))
        make_booth(self.root, toml)
        self.call()
        argv = self.fake.calls()[-1]["argv"]
        self.assertNotIn("--disallowedTools", argv)
        self.assertEqual(self.flags(argv, "--permission-mode"), ["dontAsk"])

    def test_help_and_a_missing_prompt_file_explain_themselves(self):
        r = run(W, ["--help"], env=self.fake.env())
        self.assertEqual(r.returncode, 0)
        self.assertIn("SHINKA_HEADLESS_COMMAND", r.stdout)
        r = run(W, ["claude", "--work-dir", self.booth, "--usage"], env=self.fake.env())
        self.assertEqual(r.returncode, 2)
        self.assertIn("--prompt-file", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_effort_is_forwarded_without_any_wave_flag(self):
        self.call("--reasoning-effort", "xhigh")
        argv = self.fake.calls()[0]["argv"]
        self.assertEqual(self.flags(argv, "--effort"), ["xhigh"])

    def test_unknown_effort_refuses_before_calling(self):
        r = self.call("--reasoning-effort", "ludicrous")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.fake.calls(), [])

    def test_reads_scoped_to_allow_dirs_with_denies_and_sibling_runs(self):
        self.call()
        argv = self.fake.calls()[0]["argv"]
        allowed = self.flags(argv, "--allowedTools")
        denied = self.flags(argv, "--disallowedTools")
        self.assertIn(f"Read(/{self.booth}/**)", allowed)
        self.assertNotIn("Read", allowed)                      # never a bare allow (hide)
        self.assertIn(f"Read(/{self.booth}/data/heldout*)", denied)
        self.assertIn(f"Grep(/{self.booth}/runs/w1/**)", denied)    # sibling wave
        self.assertNotIn(f"Read(/{self.booth}/runs/w2/**)", denied)  # its own run
        self.assertEqual(self.flags(argv, "--setting-sources"), [""])

    def test_max_output_tokens_from_config_and_env_override(self):
        self.call()
        self.call(env=self.fake.env(CLAUDE_CODE_MAX_OUTPUT_TOKENS="1234"))
        calls = self.fake.calls()
        self.assertEqual(calls[0]["max_tokens_env"], "64000")
        self.assertEqual(calls[1]["max_tokens_env"], "1234")

    def test_no_project_refuses_before_calling(self):
        bare = tmpdir(self)
        args = ["claude", "--prompt-file", self.prompt, "--work-dir", bare, "--allow", "read-only", "--usage"]
        r = run(W, args, env=self.fake.env(), cwd=bare)
        self.assertEqual(r.returncode, 2)
        self.assertIn("PROJECT", r.stderr)
        self.assertEqual(self.fake.calls(), [])

    def test_token_log_gets_one_line_per_call(self):
        self.call("--reasoning-effort", "high")
        with open(os.path.join(self.booth, "runs", "w2", "proposer_tokens.jsonl")) as f:
            rows = [json.loads(line) for line in f]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["prompt_bytes"], len("propose a child"))
        self.assertEqual(rows[0]["effort"], "high")

    def test_drain_file_holds_the_call_until_removed(self):
        drain = os.path.join(self.booth, "runs", "w2", "DRAIN")
        open(drain, "w").close()
        timer = threading.Timer(0.6, lambda: os.path.exists(drain) and os.remove(drain))
        timer.start()
        self.addCleanup(timer.cancel)
        t0 = time.time()
        r = self.call(env=self.fake.env(SHINKA_DRAIN_POLL="0.1"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertGreaterEqual(time.time() - t0, 0.5)
        self.assertEqual(len(self.fake.calls()), 1)

    def test_bad_cli_output_fails_loudly(self):
        r = self.call(env=self.fake.env(FAKE_CLAUDE_REPLY="not json"))
        self.assertEqual(r.returncode, 3)
        r = self.call(env=self.fake.env(FAKE_CLAUDE_REPLY=json.dumps({"result": "  "})))
        self.assertEqual(r.returncode, 4)

    def test_check_reports_version_and_resolved_settings(self):
        r = run(W, ["--check"], env=self.fake.env(SHINKA_PROJECT=os.path.join(self.booth, ".shinka", "PROJECT.md")))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("9.9.9", r.stdout)
        self.assertIn("max_output_tokens=64000", r.stdout)
        self.assertIn("SHINKA_HEADLESS_TIMEOUT", r.stdout)     # 8 h drain hold against Shinka's 1200 s default
        env = self.fake.env(SHINKA_PROJECT=os.path.join(self.booth, ".shinka", "PROJECT.md"),
                            SHINKA_HEADLESS_TIMEOUT="30000")
        self.assertNotIn("warning", run(W, ["--check"], env=env).stdout)


if __name__ == "__main__":
    unittest.main()
