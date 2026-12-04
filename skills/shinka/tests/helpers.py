"""Shared fixtures: a throwaway booth with a .shinka/PROJECT.md, and a fake `claude` on PATH."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL, "scripts")
HOOKS = os.path.join(SKILL, "hooks")

BASE_TOML = """
[project]
name = "demo"
wave = "w2"
pin = "aaaa1111"
run_dir = "runs/w2"
run_root = "runs"

[proposer]
allow_dirs = ["."]
deny = ["data/heldout*", "**/verdict_rule*.md"]
deny_sibling_runs = true
max_output_tokens = 64000
drain_file = "runs/w2/DRAIN"
drain_max_hours = 8
token_log = "runs/w2/proposer_tokens.jsonl"

[verdict]
rules = ["runs/w2/verdict_rule.md"]
scored_markers = ["runs/w2/**/gen_0/results/metrics.json"]

[sweep]
stale = []
allow = []
exclude = ["runs/**", "data/**"]

[repin]
derived = ["seeds/**", "task_sys_msg.md"]
steps = ["git -C pin archive {new} | tar -x -C pin"]
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def make_booth(root, toml=BASE_TOML, name="booth"):
    booth = os.path.join(root, name)
    os.makedirs(os.path.join(booth, ".shinka"), exist_ok=True)
    for d in ("runs/w1", "runs/w2", "data", "seeds"):
        os.makedirs(os.path.join(booth, d), exist_ok=True)
    with open(os.path.join(booth, ".shinka", "PROJECT.md"), "w") as f:
        f.write("# Project facts\n\nProse for people.\n\n```toml\n" + textwrap.dedent(toml).strip() + "\n```\n")
    return booth


FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
if sys.argv[1:] == ["--version"]:
    print("9.9.9 (Claude Code)"); sys.exit(0)
log = os.environ.get("FAKE_CLAUDE_LOG")
rec = {"argv": sys.argv[1:], "stdin": sys.stdin.read(), "cwd": os.getcwd(),
       "max_tokens_env": os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS")}
if log:
    with open(log, "a") as f:
        f.write(json.dumps(rec) + "\n")
reply = os.environ.get("FAKE_CLAUDE_REPLY")
if reply is None:
    reply = json.dumps({"result": "  the answer  ", "total_cost_usd": 0.12,
                        "usage": {"input_tokens": 10, "cache_read_input_tokens": 5,
                                  "cache_creation_input_tokens": 2, "output_tokens": 7}})
sys.stdout.write(reply)
sys.exit(int(os.environ.get("FAKE_CLAUDE_EXIT", "0")))
'''


class FakeClaude:
    """Puts a recording `claude` first on PATH. `calls()` returns what each call received."""

    def __init__(self, root):
        self.bin = os.path.join(root, "fakebin")
        os.makedirs(self.bin, exist_ok=True)
        path = os.path.join(self.bin, "claude")
        with open(path, "w") as f:
            f.write(FAKE_CLAUDE)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
        self.log = os.path.join(root, "claude_calls.jsonl")

    def env(self, **extra):
        env = dict(os.environ)
        env["PATH"] = self.bin + os.pathsep + env.get("PATH", "")
        env["FAKE_CLAUDE_LOG"] = self.log
        env.pop("SHINKA_PROJECT", None)
        env.pop("CLAUDE_CODE_MAX_OUTPUT_TOKENS", None)
        env.update(extra)
        return env

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(line) for line in f]


def run(script, args, env=None, cwd=None, stdin=None, timeout=30):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], capture_output=True, text=True,
                          env=env, cwd=cwd, input=stdin, timeout=timeout)


def tmpdir(testcase):
    d = tempfile.TemporaryDirectory()
    testcase.addCleanup(d.cleanup)
    return os.path.realpath(d.name)
