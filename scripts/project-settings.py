#!/usr/bin/env python3
"""Opt a git project in or out of a linked skill's hooks and permission rules.

Usage:
  project-settings.py apply <name>... [--project DIR] [--dry-run]
  project-settings.py remove <name>... [--project DIR] [--dry-run]
  project-settings.py show <name>... [--project DIR]
  project-settings.py --help

A skill that needs settings carries skills/<name>/project-settings.json. apply merges it into
<top>/.claude/settings.local.json, the project's own settings file that Claude Code reads and
git never sees; remove takes back exactly what apply added; show prints the fragment as it
would be merged. --dry-run prints the unified diff and writes nothing.

Paths in the fragment name the skill in this checkout of skills-rnd (the link's target), not the
link: the link sits in the project's tree, where a merged branch can replace it with files of
its own, and the hook and the allowed driver must not run what a branch brought in.

apply, per name:
  1. refuses unless <top>/.claude/skills/<name> is this repo's link to the skill (link.sh link
     first): a registered hook whose file is missing makes Claude Code refuse every Bash call
  2. adds "/.claude/settings.local.json" to the repo's info/exclude when git does not already
     ignore it, and refuses (writing nothing) if git still would not ignore it
  3. unions permissions and autoMode lines, and joins each hook to the event's matcher beside
     the hooks already there; a hook of this skill whose path moved is updated, never doubled
  4. records the rules and lines it added (not those already there) in the worktree's git dir,
     <git-dir>/project-settings/<name>.json; remove takes back only those, and the skill's hooks by their path

Lists are unioned, never replaced, and a rerun changes nothing. A rule the owner had before
apply stays after remove. A settings file that is not a
JSON object of the expected shape is left byte-identical and the run fails.

This is separate from link.sh on purpose: a hook can refuse commands, so it never arrives as
a side effect of linking a skill. Each worktree needs its own apply, like its own link.

Exit codes: 0 ok, 1 refused or failed, 2 bad usage.

Examples:
  scripts/project-settings.py apply dispatch-sandbox-agents --project ~/code/app --dry-run
  scripts/project-settings.py apply dispatch-sandbox-agents milestone-supervisor --project ~/code/app
  scripts/project-settings.py remove milestone-supervisor --project ~/code/app
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SETTINGS = ".claude/settings.local.json"
ENTRY = "/" + SETTINGS


class Refused(Exception):
    pass


def git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False)


def skills() -> dict[str, Path]:
    manifest = json.loads((REPO / "manifest.json").read_text(encoding="utf-8"))
    return {s["name"]: REPO / s["path"] for s in manifest.get("skills", [])}


def fragment(name: str, top: Path) -> dict:
    """The skill's fragment with its placeholders expanded for this project.

    {{SKILL_DIR}} is the skill in this checkout of skills-rnd; {{SKILL_FILE_SH:rel}} is the file rel
    under it, shell-quoted, for a hook command. Never the project's link (see the module docstring).
    """
    path = skills()[name] / "project-settings.json"
    if not path.is_file():
        raise Refused(f"{name}: has no project-settings.json; nothing to apply")
    link = str(skills()[name].resolve())
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"\{\{SKILL_FILE_SH:([^}]+)\}\}",
                 lambda m: json.dumps(shlex.quote(f"{link}/{m.group(1)}"))[1:-1], raw)
    raw = raw.replace("{{SKILL_DIR}}", json.dumps(link)[1:-1])
    frag = json.loads(raw)
    frag.pop("_comment", None)
    return frag


def hook_identity(name: str, command: str) -> str:
    """What marks a hook as this skill's wherever it was registered from: /skills/<name>/<file>.

    Matches the skills-rnd path and a link path (/.claude/skills/<name>/...) alike.
    """
    m = re.search(rf"/skills/{re.escape(name)}/[^'\s\";]+", command)
    return m.group(0) if m else command


def ledger_path(top: Path, name: str) -> Path:
    """Where apply records what it added: the worktree's own git dir, never committed or shared."""
    p = Path(git(top, "rev-parse", "--git-path", f"project-settings/{name}.json").stdout.strip())
    return p if p.is_absolute() else top / p


def read_ledger(top: Path, name: str) -> dict:
    p = ledger_path(top, name)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def shaped(settings: object, frag: dict) -> dict:
    if not isinstance(settings, dict):
        raise Refused(f"{SETTINGS}: the top level is not an object; leaving the file untouched")
    for section, body in frag.items():
        have = settings.get(section, {})
        if not isinstance(have, dict):
            raise Refused(f"{SETTINGS}: {section} is not an object; leaving the file untouched")
        for key in body:
            if key in have and not isinstance(have[key], list):
                raise Refused(f"{SETTINGS}: {section}.{key} is not a list; leaving the file untouched")
            if section == "hooks":
                for m in have.get(key, []):
                    if not isinstance(m, dict) or not isinstance(m.get("hooks", []), list):
                        raise Refused(f"{SETTINGS}: a {key} matcher is not an object with a hooks list; "
                                      "leaving the file untouched")
    return settings


def apply(settings: dict, name: str, frag: dict, ledger: dict, said: list[str]) -> None:
    for section, body in frag.items():
        dst = settings.setdefault(section, {})
        for key, items in body.items():
            have = dst.setdefault(key, [])
            if section != "hooks":
                mine = ledger.setdefault(section, {}).setdefault(key, [])
                for item in items:
                    if item not in have:
                        have.append(item)
                        mine.append(item)
                        said.append(f"{name}: added {section}.{key} {item[:80]}")
                    elif item not in mine:
                        said.append(f"{name}: {section}.{key} {item[:80]} was already there; remove will keep it")
                continue
            for want in items:
                same = [m for m in have if m.get("matcher") == want.get("matcher")]
                for entry in want["hooks"]:
                    ident = hook_identity(name, entry["command"])
                    mine = [h for m in same for h in m.setdefault("hooks", [])
                            if isinstance(h, dict) and ident in str(h.get("command", ""))]
                    if mine:
                        for h in mine:
                            if h.get("command") != entry["command"]:
                                h["command"] = entry["command"]
                                said.append(f"{name}: updated the {key} hook's command")
                    elif same:
                        same[0]["hooks"].append(copy.deepcopy(entry))
                        said.append(f"{name}: added the {key} hook to the existing {want.get('matcher')} matcher")
                    else:
                        new = {k: v for k, v in want.items() if k != "hooks"}
                        new["hooks"] = [copy.deepcopy(entry)]
                        have.append(new)
                        same = [new]
                        said.append(f"{name}: added a {want.get('matcher')} matcher carrying the {key} hook")


def remove(settings: dict, name: str, frag: dict, ledger: dict, said: list[str]) -> None:
    for section, body in frag.items():
        dst = settings.get(section, {})
        for key, items in body.items():
            have = dst.get(key, [])
            if section != "hooks":
                added = ledger.get(section, {}).get(key, [])
                for item in items:
                    if item in have and item not in added:
                        said.append(f"{name}: kept {section}.{key} {item[:80]} (there before apply)")
                        continue
                    while item in have:
                        have.remove(item)
                        said.append(f"{name}: removed {section}.{key} {item[:80]}")
                continue
            idents = [hook_identity(name, e["command"]) for want in items for e in want["hooks"]]
            for m in list(have):
                hooks = m.get("hooks", [])
                kept = [h for h in hooks if not (isinstance(h, dict)
                                                  and any(i in str(h.get("command", "")) for i in idents))]
                if len(kept) != len(hooks):
                    said.append(f"{name}: removed the {key} hook from the {m.get('matcher')} matcher")
                    m["hooks"] = kept
                    if not kept:
                        have.remove(m)


def project_top(project: str) -> Path:
    d = Path(project).resolve()
    if not d.is_dir():
        raise Refused(f"not a directory: {d}")
    r = git(d, "rev-parse", "--show-toplevel")
    if r.returncode != 0:
        raise Refused(f"{d} is not inside a git work tree; refusing (the settings file must be git-ignored)")
    return Path(r.stdout.strip())


def linked(top: Path, name: str) -> bool:
    link = top / ".claude" / "skills" / name
    return link.is_symlink() and link.resolve() == skills()[name].resolve()


def ensure_ignored(top: Path) -> None:
    if git(top, "check-ignore", "-q", SETTINGS).returncode == 0:
        return
    exclude = Path(git(top, "rev-parse", "--git-path", "info/exclude").stdout.strip())
    if not exclude.is_absolute():
        exclude = top / exclude
    exclude.parent.mkdir(parents=True, exist_ok=True)
    before = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    if ENTRY not in before.splitlines():
        sep = "" if not before or before.endswith("\n") else "\n"
        exclude.write_text(before + sep + ENTRY + "\n", encoding="utf-8")
    if git(top, "check-ignore", "-q", SETTINGS).returncode != 0:
        exclude.write_text(before, encoding="utf-8")
        raise Refused(f"git does not ignore {SETTINGS} even with '{ENTRY}' in {exclude} "
                      "(a .gitignore negation, or the file is tracked?); nothing written")


def write(target: Path, text: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".settings.", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if target.exists():
            os.chmod(tmp, target.stat().st_mode & 0o777)
        os.replace(tmp, target)  # a running Claude Code session reads this file
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv: list[str]) -> int:
    cmd, names, project, dry = "", [], os.getcwd(), False
    args = list(argv)
    while args:
        a = args.pop(0)
        if a in ("-h", "--help"):
            print(__doc__.strip())
            return 0
        if a == "--dry-run":
            dry = True
        elif a == "--project":
            if not args:
                return usage("--project needs a directory")
            project = args.pop(0)
        elif a.startswith("--project="):
            project = a.split("=", 1)[1]
        elif a.startswith("-"):
            return usage(f"unknown option: {a}")
        elif not cmd:
            cmd = a
        else:
            names.append(a)
    if cmd not in ("apply", "remove", "show"):
        return usage(f"unknown command: {cmd}" if cmd else "a command is required")
    if not names:
        return usage(f"{cmd} needs at least one skill name")
    if dry and cmd == "show":
        return usage("--dry-run applies to apply and remove")
    known = skills()
    for n in names:
        if n not in known:
            return refuse(f"unknown skill '{n}'. Valid names: {' '.join(known)}")
    try:
        top = project_top(project)
        frags = {n: fragment(n, top) for n in names}
        if cmd == "show":
            for n, f in frags.items():
                print(f"== {n}")
                print(json.dumps(f, indent=2, ensure_ascii=False))
            return 0
        if cmd == "apply":
            for n in names:
                if not linked(top, n):
                    raise Refused(f"{n}: {top}/.claude/skills/{n} is not a link to {known[n]}; "
                                  f"run 'link.sh link {n}' first")
        target = top / SETTINGS
        raw = target.read_text(encoding="utf-8") if target.exists() else ""
        try:
            settings = json.loads(raw) if raw.strip() else {}
        except ValueError:
            raise Refused(f"{SETTINGS}: not valid JSON; leaving the file untouched") from None
        said: list[str] = []
        ledgers = {n: read_ledger(top, n) for n in names}
        for n, f in frags.items():
            shaped(settings, f)
            (apply if cmd == "apply" else remove)(settings, n, f, ledgers[n], said)
        after = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
        if not raw.strip() and settings == {}:
            after = raw
        for line in said or [f"{' '.join(names)}: no change"]:
            print(line)
        if dry:
            sys.stdout.writelines(difflib.unified_diff(
                raw.splitlines(True), after.splitlines(True),
                fromfile=str(target), tofile=f"{target} (after {cmd})"))
            print("dry run: nothing written")
            return 0
        if after != raw:
            if cmd == "apply":
                ensure_ignored(top)
            write(target, after)
            print(f"wrote {target}")
        for n in names:
            p = ledger_path(top, n)
            if cmd == "remove":
                p.unlink(missing_ok=True)
            elif ledgers[n] != read_ledger(top, n):
                write(p, json.dumps(ledgers[n], indent=2, ensure_ascii=False) + "\n")
        return 0
    except Refused as e:
        return refuse(str(e))


def usage(msg: str) -> int:
    print(f"project-settings.py: {msg}\nRun 'project-settings.py --help' for usage.", file=sys.stderr)
    return 2


def refuse(msg: str) -> int:
    print(f"project-settings.py: {msg}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
