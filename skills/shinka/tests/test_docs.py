"""The skill's own documents: every cited rule id is defined once, links resolve, evals parse, the hook is wired."""
import glob
import json
import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import SKILL  # noqa: E402

DEFINE = re.compile(r"\*\*[^*\n]+\*\* `([a-z][a-z0-9-]*)`|^## .*`([a-z][a-z0-9-]*)`$", re.M)
CITE = re.compile(r"`([a-z][a-z0-9]*(?:-[a-z0-9]+)+|[a-z]{3,})`")
NOT_IDS = {"high", "xhigh", "text-embedding-3-small", "ce-optimize", "search-router", "task-msg-size",
           "sudo", "args"}


def docs():
    return {os.path.basename(p): pathlib.Path(p).read_text(encoding="utf-8")
            for p in glob.glob(os.path.join(SKILL, "*.md"))}


class Docs(unittest.TestCase):
    def setUp(self):
        self.docs = docs()
        self.defs = {}
        for name, text in self.docs.items():
            if name == "evidence.md":
                continue
            for m in DEFINE.finditer(text):
                rid = m.group(1) or m.group(2)
                self.defs.setdefault(rid, []).append(name)

    def test_each_rule_id_is_defined_once(self):
        dups = {k: v for k, v in self.defs.items() if len(v) > 1}
        self.assertEqual(dups, {})

    def test_every_cited_id_is_defined(self):
        missing = set()
        for name, text in self.docs.items():
            for rid in CITE.findall(text):
                if rid not in self.defs and rid not in NOT_IDS and "-" in rid:
                    missing.add((name, rid))
        self.assertEqual(missing, set())

    def test_relative_links_resolve(self):
        for name, text in self.docs.items():
            for target in re.findall(r"\]\(([^)#]+)\)", text):
                self.assertTrue(os.path.exists(os.path.join(SKILL, target)), f"{name} -> {target}")

    def test_named_scripts_exist(self):
        for name, text in self.docs.items():
            for script in set(re.findall(r"(?:scripts|hooks)/[a-z_]+\.py", text)):
                self.assertTrue(os.path.isfile(os.path.join(SKILL, script)), f"{name} names {script}")

    def test_evals_parse_with_unique_ids(self):
        with open(os.path.join(SKILL, "evals", "evals.json")) as f:
            ev = json.load(f)
        self.assertEqual(ev["skill_name"], "shinka")
        ids = [e["id"] for e in ev["evals"]]
        self.assertEqual(len(ids), len(set(ids)))
        for e in ev["evals"]:
            self.assertTrue(e["prompt"] and e["expectations"])

    def test_frontmatter_registers_the_guard_hook(self):
        front = self.docs["SKILL.md"].split("---")[1]
        self.assertIn("PreToolUse", front)
        self.assertIn("hooks/guard.py", front)
        desc = re.search(r"^description: (.*)$", front, re.M).group(1)
        self.assertLessEqual(len(desc), 1024)


if __name__ == "__main__":
    unittest.main()
