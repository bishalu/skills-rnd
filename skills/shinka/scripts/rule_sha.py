#!/usr/bin/env python3
"""Log, verify and re-log a Shinka verdict rule's sha256 (/shinka `verdict-first`, `rule-parity`).

  rule_sha.py log RULE                         record RULE's sha256 and mtime in RULE.sha.json
  rule_sha.py verify [RULE]                    exit 0 if RULE (default: every [verdict] rules entry) is unchanged
  rule_sha.py relog RULE --from NEW --reason   before generation 0 only: archive RULE, install NEW, log it

A logged rule is locked: the /shinka hook denies edits to any file that has a .sha.json beside it. `log` and `relog`
refuse once any [verdict] scored_markers glob in the booth's .shinka/PROJECT.md matches, since then generation 0
has a score and a changed rule means a new wave. Output is JSON on stdout; errors go to stderr.

Exit codes: 0 ok, 1 refused or drifted, 2 not logged or bad input.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shinka_project  # noqa: E402


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def record_path(rule):
    return rule + shinka_project.RECORD_SUFFIX


def read_record(rule):
    p = record_path(rule)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def new_record(rule, history):
    return {"rule": os.path.basename(rule), "sha256": sha256(rule), "mtime": os.path.getmtime(rule),
            "logged_at": now(), "history": history}


def write_record(rule, rec):
    tmp = record_path(rule) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    os.replace(tmp, record_path(rule))


def project_for(path):
    try:
        return shinka_project.load(start=os.path.dirname(os.path.abspath(path)))
    except shinka_project.ProjectError:
        return None


def scored(project):
    """Files proving generation 0 has a score, from [verdict] scored_markers."""
    if project is None:
        return []
    return project.expand(project.get("verdict", "scored_markers", []))


def fail(msg, code=1):
    print(msg, file=sys.stderr)
    return code


def cmd_log(args):
    rule = os.path.abspath(args.rule)
    if not os.path.isfile(rule):
        return fail(f"{rule}: no such rule file", 2)
    if read_record(rule):
        return fail(f"{rule} is already logged ({record_path(rule)}). Use `verify`; to replace it before "
                    "generation 0 has a score, use `relog --from NEW --reason ...`.")
    project = project_for(rule)
    if project is None:
        print("warning: no .shinka/PROJECT.md found; generation-0 markers not checked", file=sys.stderr)
    hits = scored(project)
    if hits:
        return fail(f"generation 0 already has a score ({hits[0]}): the rule must be logged before generation 0. "
                    "Start a new wave with a new rule (verdict-first).")
    rec = new_record(rule, [])
    write_record(rule, rec)
    print(json.dumps({"logged": rule, **rec}))
    return 0


def verify_one(rule):
    rec = read_record(rule)
    if rec is None:
        return {"rule": rule, "status": "not logged"}, 2
    cur = sha256(rule) if os.path.isfile(rule) else None
    if cur != rec["sha256"]:
        return {"rule": rule, "status": "changed", "logged": rec["sha256"], "current": cur}, 1
    return {"rule": rule, "status": "ok", "sha256": cur, "logged_at": rec["logged_at"]}, 0


def cmd_verify(args):
    if args.rule:
        rules = [os.path.abspath(args.rule)]
    else:
        try:
            project = shinka_project.load(start=os.getcwd())
        except shinka_project.ProjectError as e:
            return fail(str(e), 2)
        rules = [project.path(r) for r in project.get("verdict", "rules", [])]
        if not rules:
            return fail("[verdict] rules is empty", 2)
    worst = 0
    for rule in rules:
        res, code = verify_one(rule)
        print(json.dumps(res))
        if code:
            print(f"{rule}: {res['status']}" + (" since it was logged" if code == 1 else ""), file=sys.stderr)
        worst = max(worst, code)
    return worst


def cmd_relog(args):
    rule = os.path.abspath(args.rule)
    new = os.path.abspath(args.from_)
    reason = (args.reason or "").strip()
    if not reason:
        return fail("relog needs --reason: the plan must say why the rule changed before generation 0", 2)
    rec = read_record(rule)
    if rec is None:
        return fail(f"{rule} was never logged; use `log`", 2)
    if not os.path.isfile(new):
        return fail(f"{new}: no such file", 2)
    project = project_for(rule)
    if project is None:
        return fail(f"no readable .shinka/PROJECT.md above {rule}: relog cannot confirm generation 0 has no score, so "
                    "it refuses (verdict-first). Fix PROJECT.md, then relog.")
    hits = scored(project)
    if hits:
        return fail(f"generation 0 already has a score ({hits[0]}): a changed rule now means a new wave with a new "
                    "rule, not a relog (verdict-first).")
    old = sha256(rule)
    stem, ext = os.path.splitext(os.path.basename(rule))
    archived = f"{stem}.superseded-{old[:8]}{ext}"
    shutil.copy2(rule, os.path.join(os.path.dirname(rule), archived))
    shutil.copyfile(new, rule)
    history = [{"sha256": old, "logged_at": rec.get("logged_at"), "superseded_at": now(), "reason": reason,
                "archived_as": archived}] + list(rec.get("history", []))
    rec = new_record(rule, history)
    write_record(rule, rec)
    print(json.dumps({"relogged": rule, **rec}))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="rule_sha.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("log", help="record a rule's sha256 before generation 0")
    p.add_argument("rule")
    p = sub.add_parser("verify", help="check a rule (default: every [verdict] rules entry) is unchanged")
    p.add_argument("rule", nargs="?")
    p = sub.add_parser("relog", help="replace a logged rule before generation 0, keeping the old one")
    p.add_argument("rule")
    p.add_argument("--from", dest="from_", required=True, help="file holding the new rule")
    p.add_argument("--reason", required=True, help="why the rule changed, for the plan and the record")
    args = ap.parse_args(argv)
    return {"log": cmd_log, "verify": cmd_verify, "relog": cmd_relog}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
