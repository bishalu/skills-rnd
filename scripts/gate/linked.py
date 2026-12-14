#!/usr/bin/env python3
"""The paths a change makes to what a project that links a skill runs, so scripts/check can ask for the owner.

    python3 -I scripts/gate/linked.py BASE HEAD
    python3 -I scripts/gate/linked.py --gate    (lintel.toml's step: BASE, HEAD, GATE_TIER and LINTEL from the gate)

Prints each such path that differs between BASE (a commit, or the empty tree) and HEAD, one per line:
- a symlink or a gitlink under skills/, at BASE or at HEAD: scripts/link.sh links a skill's folder, so either can
  swap in content no other rule here sees;
- scripts/link.sh and scripts/project-settings.py, which decide what a project gets;
- a skill's hooks, or skills of its own: any path under skills/<name>/ with a component named hooks or .claude;
- a skill's settings fragment, skills/<name>/project-settings.json, which scripts/project-settings.py merges into the
  project's own settings;
- skills/<name>/SKILL.md when its frontmatter changed in anything but a one-line name: or description: (Claude Code
  runs the hooks: it registers and honours keys such as allowed-tools), and in anything at all once it holds such
  a key, since a broken name: line can unparse the rest; when it injects a command's output (!`, ```!) on either
  side and anything outside the frontmatter changed; and on any change when it has no frontmatter to be found;
- a file or folder, anywhere, that one of those names at BASE or at HEAD: {{SKILL_FILE_SH:<file>}} or
  {{SKILL_DIR}}/<file> in a fragment, .claude/skills/<name>/<file> or ${CLAUDE_SKILL_DIR}/<file> in what a SKILL.md
  runs (in a fragment too), or a symlink's target. A bare {{SKILL_DIR}}, ${CLAUDE_SKILL_DIR} or .claude/skills/<name>
  names the folder, and a name read out of text matches as a prefix, since it stops at the first character the
  patterns do not take;
- manifest.json when it changes where scripts/link.sh or scripts/project-settings.py find a skill: a skill already
  listed moves, a new one lives anywhere but skills/<its name> or has a name that is not one plain path segment, an
  external source is added, moved or removed, or a string in an entry holds a tab or a line break, which link.sh's
  tab-separated rows would split into another entry.
Exits non-zero, printing nothing on stdout, when git cannot answer or manifest.json cannot be read.

--gate is the step lintel's gate runs on both tiers (lintel.toml). It judges what the change does itself, as the gate
judges merges (lintel's python/judged.py): the commit tier the staged snapshot HEAD against its parents (HEAD and any
MERGE_HEAD), the push tier the pushed commits from BASE to HEAD. Each path it finds needs the owner: it fails unless
LINTEL_OWNER=1, and then prints what it allowed.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import sys

FRAGMENT = re.compile(r"skills/[^/]+/project-settings\.json")
SKILL_MD = re.compile(r"skills/[^/]+/SKILL\.md")
REL = r"([A-Za-z0-9._/-]*[A-Za-z0-9._-])"
FRAGMENT_NAMES = re.compile(r"\{\{SKILL_FILE_SH:([^}]+)\}\}|\{\{SKILL_DIR\}\}(?:/" + REL + ")?")
SKILL_NAMES = re.compile(r"\.claude/skills/([A-Za-z0-9._-]+)(?:/" + REL + r")?|\$\{?CLAUDE_SKILL_DIR\}?(?:/" + REL + ")?")
INJECTION_MARKS = ("!`", "```!")
SEGMENT = re.compile(r"[A-Za-z0-9._-]+")
# A one-line name: or description: whose value is plain text with nothing YAML could read as structure, or one
# double-quoted string.
UNGATED_KEY = re.compile(r"""(name|description):[ \t]+(?:(?![&*!|>{\[%@`'"])(?!.*(?:: | #|---|:[ \t]*$)).*|"(?:[^"\\]|\\.)*")[ \t]*""")
ODD_BREAKS = re.compile("[\x0b\x0c\x1c-\x1e\x85  ]")
LINKED_MODES = {"120000", "160000"}
MANIFEST = "manifest.json"
INSTALLERS = {"scripts/link.sh", "scripts/project-settings.py"}


class Links:
    """Where manifest.json says each skill and external source lives, {(kind, name): path}, and whether any string in
    an entry holds a tab or a line break."""

    @staticmethod
    def validate_python(data: object) -> tuple[dict[tuple[str, str], str], bool]:
        if not isinstance(data, dict):
            sys.exit(f"linked.py: {MANIFEST} is not a JSON object")
        links: dict[tuple[str, str], str] = {}
        split = False
        for kind in ("skills", "sources"):
            entries = data.get(kind, [])
            if not isinstance(entries, list):
                sys.exit(f"linked.py: {MANIFEST} {kind} is not a list")
            for entry in entries:
                if not (isinstance(entry, dict) and isinstance(entry.get("name"), str)
                        and isinstance(entry.get("path"), str)):
                    sys.exit(f"linked.py: {MANIFEST} has a {kind} entry without a string name and path")
                links[(kind, entry["name"])] = entry["path"]
                split = split or any(isinstance(v, str) and re.search(r"[\t\n\r]", v) for v in entry.values())
        return links, split


class FragmentStrings:
    """Every string in a settings fragment but its top-level _comment, which scripts/project-settings.py drops; None
    when it is not a JSON object."""

    @staticmethod
    def validate_python(data: object) -> list[str] | None:
        if not isinstance(data, dict):
            return None
        found: list[str] = []
        stack: list[object] = [v for k, v in data.items() if k != "_comment"]
        while stack:
            item = stack.pop()
            if isinstance(item, str):
                found.append(item)
            elif isinstance(item, dict):
                stack.extend(item.keys())
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
        return found


def git(*args: str) -> str:
    run = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if run.returncode != 0:
        sys.exit(f"linked.py: git {' '.join(args)} failed: {run.stderr.strip()}")
    return run.stdout


def show(ref: str, path: str) -> str | None:
    """The file at ref, or None where ref has none."""
    run = subprocess.run(["git", "cat-file", "-p", f"{ref}:{path}"], capture_output=True, text=True, check=False)
    return run.stdout if run.returncode == 0 else None


def split_skill_md(text: str) -> tuple[list[str], str] | None:
    """A SKILL.md's frontmatter lines and the text after it, or None when no frontmatter can be found. Lines split on
    \\n alone, as Claude Code does. The opening --- may follow a BOM and blank lines and carry trailing blanks; only a
    line that is exactly --- closes it, so a doubtful closer keeps more of the file in the frontmatter."""
    lines = [line.removesuffix("\r") for line in text.split("\n")]
    start = 0
    if lines:
        lines[0] = lines[0].removeprefix("﻿")
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start == len(lines) or lines[start].strip() != "---":
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i] == "---"), None)
    if end is None:
        return None
    return lines[start + 1:end], "\n".join(lines[end + 1:])


def surface(text: str | None, injects: bool) -> tuple[object, ...]:
    """What in a SKILL.md needs the owner to change: the frontmatter but for each one-line name: and description:,
    plus the rest of the file when either side injects a command. Nothing for an absent file; all of a file whose
    frontmatter cannot be found."""
    if text is None:
        return ((), "" if injects else None)
    parts = split_skill_md(text)
    if parts is None:
        return ("whole", text)
    frontmatter, body = parts
    keys = [m.group(1) for line in frontmatter if (m := UNGATED_KEY.fullmatch(line))]
    gated = [line for line in frontmatter
             if not (UNGATED_KEY.fullmatch(line) and keys.count(line.split(":", 1)[0]) == 1
                     and not ODD_BREAKS.search(line))]
    if gated:
        gated = frontmatter  # its name: and description: lines can break the YAML the rest is parsed from
    return (tuple(gated), body if injects else None)


def runs_text(text: str | None) -> str:
    """The part of a SKILL.md Claude Code runs or obeys: its frontmatter, and all of it when it injects a command or
    has no frontmatter."""
    if text is None:
        return ""
    parts = split_skill_md(text)
    if parts is None or any(mark in text for mark in INJECTION_MARKS):
        return text
    return "\n".join(parts[0])


def skill_text_names(text: str, skill: str) -> set[str]:
    """The files or folders text names by a project's link path or ${CLAUDE_SKILL_DIR}, as paths in this repo."""
    names: set[str] = set()
    for match in SKILL_NAMES.finditer(text):
        if match.group(1):
            names.add(name_in(f"skills/{match.group(1)}", match.group(2)))
        else:
            names.add(name_in(skill, match.group(3)))
    return names


def name_in(folder: str, rel: str | None) -> str:
    """folder/rel as a repo path; the folder itself when rel is empty."""
    rel = (rel or "").strip().lstrip("/")
    return posixpath.normpath(posixpath.join(folder, rel)) if rel else folder


def named_files(ref: str) -> tuple[set[str], set[str]]:
    """What a settings fragment, what a SKILL.md runs, or a symlink under skills/ names at ref: the names read out
    of text, which may be cut short at a character the patterns stop at and so match as a prefix, and symlink
    targets, which are exact."""
    prefixes: set[str] = set()
    targets: set[str] = set()
    for entry in git("ls-tree", "-r", "-z", ref, "--", "skills").split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        mode, _, sha = meta.split()
        skill = "/".join(path.split("/")[:2])
        if mode == "120000":
            target = git("cat-file", "-p", sha)
            if not target.startswith("/"):
                targets.add(posixpath.normpath(posixpath.join(posixpath.dirname(path), target)))
        elif FRAGMENT.fullmatch(path):
            try:
                strings = FragmentStrings.validate_python(json.loads(show(ref, path) or ""))
            except ValueError:
                strings = None
            if strings is None:
                prefixes.add(skill)
                continue
            text = "\n".join(strings)
            for match in FRAGMENT_NAMES.finditer(text):
                prefixes.add(name_in(skill, match.group(1) or match.group(2)))
            prefixes |= skill_text_names(text, skill)
        elif SKILL_MD.fullmatch(path):
            prefixes |= skill_text_names(runs_text(show(ref, path)), skill)
    return prefixes, targets


def links(ref: str) -> tuple[dict[tuple[str, str], str], bool]:
    text = show(ref, MANIFEST)
    if text is None:
        return {}, False
    try:
        return Links.validate_python(json.loads(text))
    except ValueError as e:
        sys.exit(f"linked.py: {MANIFEST} at {ref} is not valid JSON: {e}")


def moves_a_link(base: str, head: str) -> bool:
    (before, _), (after, split) = links(base), links(head)
    if split:
        return True
    for key, path in after.items():
        kind, name = key
        if key in before:
            if before[key] != path:
                return True
        elif (kind == "sources" or not SEGMENT.fullmatch(name) or name in (".", "..")
              or posixpath.normpath(path) != f"skills/{name}"):
            return True
    return any(key[0] == "sources" and key not in after for key in before)


def linked_modes(base: str, head: str) -> set[str]:
    """Paths under skills/ that are a symlink or a gitlink on either side of the change."""
    fields = git("diff", "-z", "--raw", "--no-renames", "--no-abbrev", "--ignore-submodules=none",
                 base, head, "--", "skills").split("\0")
    return {path for meta, path in zip(fields[0::2], fields[1::2]) if LINKED_MODES & set(meta.lstrip(":").split()[:2])}


def runs_in_linked_projects(path: str, named: tuple[set[str], set[str]], base: str, head: str) -> bool:
    if path == MANIFEST:
        return moves_a_link(base, head)
    if path in INSTALLERS:
        return True
    prefixes, targets = named
    if any(n in (".", "") or path.startswith(n) for n in prefixes):
        return True
    if any(path == n or path.startswith(n + "/") for n in targets):
        return True
    if not path.startswith("skills/"):
        return False
    inner = path.split("/")[2:]
    if "hooks" in inner or ".claude" in inner or FRAGMENT.fullmatch(path):
        return True
    if not SKILL_MD.fullmatch(path):
        return False
    old, new = show(base, path), show(head, path)
    injects = any(mark in (text or "") for text in (old, new) for mark in INJECTION_MARKS)
    return surface(old, injects) != surface(new, injects)


def linked(base: str, head: str) -> list[str]:
    """The paths between base and head that change what a project that links a skill runs."""
    (base_prefixes, base_targets), (head_prefixes, head_targets) = named_files(base), named_files(head)
    named = (base_prefixes | head_prefixes, base_targets | head_targets)
    modes = linked_modes(base, head)
    changed = git("diff", "-z", "--name-only", "--no-renames", "--ignore-submodules=none", base, head).split("\0")
    return [path for path in filter(None, changed) if path in modes or runs_in_linked_projects(path, named, base, head)]


def judged_bases(lintel: str, ref: str, head: str, specs: list[str]) -> list[str]:
    """lintel's judged.py: the commits to compare head with, so each listed commit is judged on its own changes."""
    run = subprocess.run(["python3", "-I", os.path.join(lintel, "python", "judged.py"), ref, head, *specs],
                         capture_output=True, text=True, check=False)
    if run.returncode != 0:
        sys.exit(f"linked.py: lintel's judged.py could not judge {head}: {run.stderr.strip()}")
    return run.stdout.split()


def gate() -> int:
    """The gate step: what this commit or push changes in linked projects needs the owner."""
    head, tier, lintel = os.environ["HEAD"], os.environ["GATE_TIER"], os.environ["LINTEL"]
    if tier == "commit":  # BASE is the checkout's HEAD by name; the snapshot's own parents are what it is judged on
        parents = git("rev-list", "--parents", "-n1", head).split()[1:]
        ref = parents[0]
        specs = [" ".join([head, *parents])] if len(parents) > 1 else []
    else:
        ref = os.environ["BASE"]
        merges = git("rev-list", "--min-parents=2", head, "--not", "--remotes").split()
        specs = git("rev-list", "--parents", head, "--not", "--remotes").splitlines() if merges else []
    bases = judged_bases(lintel, ref, head, specs) if specs else [ref]
    found = list(dict.fromkeys(path for base in bases for path in linked(base, head)))
    if not found:
        return 0
    if "LINTEL_OWNER" in os.environ and os.environ["LINTEL_OWNER"] == "1":
        sys.stdout.write(f"LINTEL_OWNER=1 allowed: {' '.join(found)}\n")
        return 0
    sys.stdout.write(f"These change what a project that links a skill runs: {' '.join(found)}. That needs the owner "
                     f"(LINTEL_OWNER=1). Restore them: git checkout {ref} -- <path>\n")
    return 1


def main() -> None:
    if sys.argv[1:] == ["--gate"]:
        try:
            sys.exit(gate())
        except SystemExit as stop:
            if isinstance(stop.code, str):
                sys.stdout.write(stop.code + "\nCould not work out what this change does to what linked projects run "
                                 "(the git error is above).\n")
                sys.exit(2)
            raise
    if len(sys.argv) != 3:
        sys.exit("usage: linked.py BASE HEAD | --gate")
    for path in linked(*sys.argv[1:]):
        sys.stdout.write(path + "\n")


if __name__ == "__main__":
    main()
