#!/usr/bin/env python3
"""Say what a new pin invalidates, then check it was rebuilt (/shinka `repin`).

  repin.py plan --new SHA    list the [repin] derived files, the verdict rules and the project's own rebuild steps
                             ({old} and {new} substituted; printed, never run), and write .shinka/repin.json
  repin.py check             after rebuilding: [project] pin is the new sha, every derived file is newer than the
                             plan, no derived or swept file still names the old pin, and every rule was re-logged
                             or is unchanged since its log and names no pin

The rebuild itself (git archive, the venv's .pth, re-heading seeds) is the project's: list it in [repin] steps.
Prints JSON. Exit 0 ok (or pin unchanged), 1 something is not rebuilt, 2 bad input.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rule_sha  # noqa: E402
import shinka_project  # noqa: E402
import sweep  # noqa: E402


def same_pin(a, b):
    a, b = (a or "").strip(), (b or "").strip()
    n = min(len(a), len(b))
    return n >= shinka_project.SHORT_SHA and a[:n] == b[:n] or (a and a == b)


def mentions(path, needles):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return False
    return any(rx.search(text) for _, rx in needles)


def cmd_plan(project, new):
    old = project.get("project", "pin", "")
    if same_pin(old, new):
        print(json.dumps({"unchanged": True, "pin": old}))
        return 0
    needles = sweep.pin_needles(old)
    derived = [{"path": p, "mtime": os.path.getmtime(p), "mentions_old": mentions(p, needles)}
               for p in project.expand(project.get("repin", "derived", []))]
    rules = [{"path": project.path(r), "logged": os.path.isfile(project.path(r) + shinka_project.RECORD_SUFFIX)}
             for r in project.get("verdict", "rules", [])]
    steps = [s.replace("{old}", old).replace("{new}", new) for s in project.get("repin", "steps", [])]
    out = {"unchanged": False, "old": old, "new": new, "ts": time.time(), "derived": derived, "rules": rules,
           "steps": steps,
           "next": [f"set [project] pin = \"{new}\" in {project.file}",
                    "run each step above",
                    "rebuild every derived file from the new pin",
                    "setup.md from verdict-first: the pin is a fact the rule names, so relog or start a new rule",
                    f"sweep.py --old {old[:shinka_project.SHORT_SHA]}", "repin.py check"]}
    with open(project.receipt("repin.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out))
    return 0


def rule_problem(path, plan, needles):
    """Why a verdict rule does not hold at the new pin, or None.

    A rule re-logged after the plan holds. So does one logged before it whose sha is unchanged and whose text names
    no old pin: the pin is not a fact it states, and once generation 0 has a score `rule_sha.py relog` refuses, so
    demanding a relog there would leave no way to pass (`repin`, `verdict-first`).
    """
    rec_path = rule_sha.record_path(path)
    if not os.path.isfile(rec_path):
        return "is not logged (verdict-first)"
    if os.path.getmtime(rec_path) > plan["ts"]:
        return None
    res, code = rule_sha.verify_one(path)
    if code:
        return f"changed since it was logged ({res['status']}): a new pin needs a new rule, logged (verdict-first)"
    if mentions(path, needles):
        return ("names the old pin and was not logged since the plan "
                "(verdict-first: relog before generation 0, or start a new rule)")
    return None


def cmd_check(project):
    try:
        with open(project.receipt("repin.json"), encoding="utf-8") as f:
            plan = json.load(f)
    except FileNotFoundError:
        print("repin: no .shinka/repin.json; run `repin.py plan --new SHA` first", file=sys.stderr)
        return 2
    problems = []
    if not same_pin(project.get("project", "pin"), plan["new"]):
        problems.append(f"[project] pin is {project.get('project', 'pin')!r}, not the new pin {plan['new']}")
    for d in plan["derived"]:
        if not os.path.isfile(d["path"]):
            problems.append(f"{os.path.relpath(d['path'], project.booth)} is missing")
        elif os.path.getmtime(d["path"]) <= plan["ts"]:
            problems.append(f"{os.path.relpath(d['path'], project.booth)} not rebuilt since the plan")
    needles = sweep.pin_needles(plan["old"])
    short = plan["old"][:shinka_project.SHORT_SHA]
    hits, _ = sweep.scan(project.booth, needles, project.get("sweep", "exclude", []))
    swept = {h["file"] for h in hits}
    for h in hits:
        problems.append(f"{h['rel']}:{h['line']} still names the old pin {short}")
    for d in plan["derived"]:               # derived files the sweep excludes are still checked
        if d["path"] not in swept and os.path.isfile(d["path"]) and mentions(d["path"], needles):
            problems.append(f"{os.path.relpath(d['path'], project.booth)} still names the old pin {short}")
    # the rules PROJECT.md lists now: a restart after a score points [verdict] rules at a new rule file
    rules = [project.path(r) for r in project.get("verdict", "rules", [])] or [r["path"] for r in plan["rules"]]
    for path in rules:
        problem = rule_problem(path, plan, needles)
        if problem:
            problems.append(f"{os.path.relpath(path, project.booth)} {problem}")
    out = {"ok": not problems, "old": plan["old"], "new": plan["new"], "problems": problems}
    print(json.dumps(out))
    if problems:
        print(f"repin: {len(problems)} problem(s); first: {problems[0]}", file=sys.stderr)
        return 1
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="repin.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="list what the new pin invalidates")
    p.add_argument("--new", required=True, help="the new pin's git sha")
    sub.add_parser("check", help="confirm everything was rebuilt after the plan")
    args = ap.parse_args(argv)
    try:
        project = shinka_project.load(start=os.getcwd())
    except shinka_project.ProjectError as e:
        print(f"repin: {e}", file=sys.stderr)
        return 2
    return cmd_plan(project, args.new) if args.cmd == "plan" else cmd_check(project)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
