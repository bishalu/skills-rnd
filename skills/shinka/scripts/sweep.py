#!/usr/bin/env python3
"""Find the last wave's names in a copied booth (/shinka `next-wave`).

  sweep.py --old-booth OLD [--old TEXT ...] [--no-receipt]

Needles come from the old booth's .shinka/PROJECT.md (its absolute path, its pin and the pin's 7-character short
form, its run_dir, its wave name matched as a word, and its [sweep] stale list), from this booth's [sweep] stale
list, and from each --old. Every text file in this booth is searched except [sweep] exclude, .git and caches; a hit
that matches a [sweep] allow entry ({needle, path, reason}) is listed as justified.

Prints JSON and writes .shinka/sweep.json. Exit 0 when every hit is justified, 1 when any is not, 2 on bad input.
"""
import argparse
import fnmatch
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shinka_project  # noqa: E402

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".pytest_cache", ".venv", "venv"}
MAX_BYTES = 2 * 1024 * 1024
MAX_REPORTED = 200


def literal(text):
    return text, re.compile(re.escape(text))


def word(text):
    return text, re.compile(rf"(?<![A-Za-z0-9]){re.escape(text)}(?![A-Za-z0-9])")


def pin_needles(pin):
    pin = (pin or "").strip()
    if len(pin) < shinka_project.SHORT_SHA:
        return [literal(pin)] if pin else []
    return [literal(pin[:shinka_project.SHORT_SHA])]   # the short form also matches the full sha


def needles_from(old, extra, own_stale):
    out = []
    if old is not None:
        out.append(literal(old.booth))
        out += pin_needles(old.get("project", "pin"))
        if old.get("project", "run_dir"):
            out.append(literal(old.get("project", "run_dir").strip("/")))
        if old.get("project", "wave"):
            out.append(word(old.get("project", "wave")))
        out += [literal(s) for s in old.get("sweep", "stale", [])]
    out += [literal(s) for s in own_stale]
    out += [literal(s) for s in extra]
    seen, uniq = set(), []
    for n in out:
        if n[0] and n[0] not in seen:
            seen.add(n[0])
            uniq.append(n)
    return uniq


def excluded(rel, patterns):
    """True when a booth-relative path matches a glob, or sits under a `dir/**` glob."""
    for p in patterns:
        if fnmatch.fnmatch(rel, p):
            return True
        if p.endswith("/**") and (rel == p[:-3] or rel.startswith(p[:-2])):
            return True
    return False


def files(booth, exclude):
    """(text files to search, files skipped for size), as (path, booth-relative path) pairs."""
    found, skipped = [], []
    for d, dirs, names in os.walk(booth):
        rel_d = os.path.relpath(d, booth)
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS
                   and not excluded(os.path.normpath(os.path.join(rel_d, x)), exclude)]
        for n in names:
            p = os.path.join(d, n)
            rel = os.path.normpath(os.path.relpath(p, booth))
            if excluded(rel, exclude) or (rel.startswith(".shinka" + os.sep) and n.endswith(".json")):
                continue
            if not os.path.isfile(p) or os.path.islink(p):
                continue
            if os.path.getsize(p) > MAX_BYTES:
                skipped.append(rel)
                continue
            found.append((p, rel))
    return found, skipped


def scan(booth, needles, exclude):
    """Every (file, line number, needle, line text) hit in the booth's text files."""
    hits = []
    found, skipped = files(booth, exclude)
    for path, rel in found:
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\x00" in data[:8192]:
            continue
        text = data.decode("utf-8", errors="replace")
        own_config = rel == os.path.join(".shinka", "PROJECT.md")
        in_sweep_table = False
        for i, line in enumerate(text.splitlines(), 1):
            if own_config and line.lstrip().startswith("["):
                in_sweep_table = line.strip() == "[sweep]"
            if in_sweep_table:
                continue                    # the sweep's own needles and justifications name old strings
            for name in outermost(line, needles):
                hits.append({"file": path, "rel": rel, "line": i, "needle": name, "text": line.strip()[:200]})
    return hits, skipped


def outermost(line, needles):
    """Needles matching this line, dropping a match that lies inside a longer needle's match ('w1' in 'runs/w1')."""
    spans = [(m.start(), m.end(), name) for name, rx in needles for m in rx.finditer(line)]
    keep = {name for s, e, name in spans
            if not any(s2 <= s and e <= e2 and (e2 - s2) > (e - s) for s2, e2, _ in spans)}
    return [name for name, _ in needles if name in keep]


def justify(hits, allow):
    bad, ok = [], []
    for h in hits:
        why = next((a for a in allow if a.get("needle") == h["needle"]
                    and fnmatch.fnmatch(h["rel"], a.get("path", "*"))), None)
        (ok if why else bad).append({**h, "reason": why["reason"]} if why else h)
    return bad, ok


def main(argv):
    ap = argparse.ArgumentParser(prog="sweep.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--old-booth", help="the booth this one was copied from (reads its .shinka/PROJECT.md)")
    ap.add_argument("--old", action="append", default=[], help="another stale string (repeatable)")
    ap.add_argument("--no-receipt", action="store_true", help="do not write .shinka/sweep.json")
    args = ap.parse_args(argv)
    try:
        project = shinka_project.load(start=os.getcwd())
        old = shinka_project.load(start=args.old_booth, env={}) if args.old_booth else None
    except shinka_project.ProjectError as e:
        print(f"sweep: {e}", file=sys.stderr)
        return 2
    if old is not None and os.path.samefile(old.booth, project.booth):
        print("sweep: --old-booth is this booth", file=sys.stderr)
        return 2
    needles = needles_from(old, args.old, project.get("sweep", "stale", []))
    if not needles:
        print("sweep: nothing to look for; pass --old-booth or --old", file=sys.stderr)
        return 2
    hits, skipped = scan(project.booth, needles, project.get("sweep", "exclude", []))
    bad, ok = justify(hits, project.get("sweep", "allow", []))
    out = {"booth": project.booth, "old_booth": old.booth if old else None, "needles": [n for n, _ in needles],
           "clean": not bad, "hit_count": len(bad), "hits": bad[:MAX_REPORTED], "justified": ok[:MAX_REPORTED],
           "skipped_large": skipped, "ts": time.time()}
    if not args.no_receipt:
        with open(project.receipt("sweep.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    print(json.dumps(out))
    if bad:
        files_hit = sorted({h["rel"] for h in bad})
        first = bad[0]
        print(f"sweep: {len(bad)} stale hit(s) in {len(files_hit)} file(s); first {first['rel']}:{first['line']} "
              f"({first['needle']}). Change each or justify it in [sweep] allow.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
