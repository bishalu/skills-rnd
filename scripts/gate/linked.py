#!/usr/bin/env python3
"""The paths a change makes to what a project that links a skill runs, so scripts/check can ask for the owner.

    python3 -I scripts/gate/linked.py BASE HEAD
    python3 -I scripts/gate/linked.py --gate    (lintel.toml's step: BASE, HEAD, GATE_TIER and LINTEL from the gate)

Prints each such path that differs between BASE (a commit, or the empty tree) and HEAD, one per line:
- a symlink or a gitlink in a skill's folder, at BASE or at HEAD: scripts/link.sh links a skill's folder, so either
  can swap in content no other rule here sees. A skill's folder is skills/<name>, or wherever manifest.json puts a
  skill (the owner approved that place), and every rule below that names skills/<name>/ applies there too;
- scripts/link.sh and scripts/project-settings.py, which decide what a project gets;
- a skill's hooks, or skills of its own: any path under skills/<name>/ with a component named hooks or .claude;
- a skill's settings fragment, skills/<name>/project-settings.json, which scripts/project-settings.py merges into the
  project's own settings;
- skills/<name>/SKILL.md when its frontmatter changed in anything but a one-line name: or description: (Claude Code
  runs the hooks: it registers and honours keys such as allowed-tools), and in anything at all once it holds such
  a key, since a broken name: line can unparse the rest; on any change at all when it injects a command's output
  (!`, ```!) on either side, since a description can carry the injection; and on any change when it has no
  frontmatter to be found;
- a file or folder, anywhere, that one of those names at BASE or at HEAD: {{SKILL_FILE_SH:<file>}} or
  {{SKILL_DIR}}/<file> in a fragment, .claude/skills/<name>/<file> or ${CLAUDE_SKILL_DIR}/<file> in what a SKILL.md
  runs (in a fragment too; a one-line name: or description: that needs no owner names nothing), or a symlink's target,
  and what a named symlink points to, followed link by link. A bare {{SKILL_DIR}}, ${CLAUDE_SKILL_DIR} or
  .claude/skills/<name> names the folder. Quotes are dropped and // read as / before a name is read, so a shell-quoted
  spelling names what the shell would run; a name read out of text matches as a prefix, since it stops at the first
  character the patterns do not take, and one cut short with a .. in it could point anywhere, so it names every file;
- manifest.json when it changes where scripts/link.sh or scripts/project-settings.py find a skill: a skill already
  listed moves, a new one lives anywhere but skills/<its name> or has a name that is not one plain path segment, an
  external source is added, moved or removed, or a string in an entry holds a tab or a line break, which link.sh's
  tab-separated rows would split into another entry.
Exits non-zero, printing nothing on stdout, when git cannot answer or manifest.json cannot be read.

--gate is the step lintel's gate runs on both tiers (lintel.toml). It judges what the change does itself, as the gate
judges merges (lintel's python/judged.py): the commit tier the staged snapshot HEAD against its parents (HEAD and any
MERGE_HEAD), the push tier the pushed commits from BASE to HEAD. A merge also needs the owner for a path
no parent's approval covered (composed()): one side's edit, made while no rule covered the file, put together with the
other side's rule, such as a name for it. Each path it finds needs the owner: it fails unless
LINTEL_OWNER=1, and then prints what it allowed.
"""

from __future__ import annotations

import functools
import json
import os
import posixpath
import re
import subprocess
import sys

REL = r"([A-Za-z0-9._/-]*[A-Za-z0-9._-])"
FRAGMENT_NAMES = re.compile(r"\{\{SKILL_FILE_SH:([^}]+)\}\}|\{\{SKILL_DIR\}\}(?:/" + REL + ")?")
SKILL_NAMES = re.compile(r"\.claude/skills/([A-Za-z0-9._-]+)(?:/" + REL + r")?|\$\{?CLAUDE_SKILL_DIR\}?(?:/" + REL + ")?")
INJECTION_MARKS = ("!`", "```!")
# A character after a name read out of text that can carry the path on (a variable, a substitution, a glob): a name
# cut there with a .. in it could resolve anywhere.
CONTINUES = re.compile(r"[^\s)\]},;:|&<>`]")
SYMLINK_HOPS = 40  # as the kernel's limit: a chain longer than this names every file
SEGMENT = re.compile(r"[A-Za-z0-9._-]+")
# A one-line name: or description: whose value is plain text with nothing YAML could read as structure, or one
# double-quoted string.
UNGATED_KEY = re.compile(r"""(name|description):[ \t]+(?:(?![&*!|>{\[%@`'"])(?!.*(?:: | #|---|:[ \t]*$)).*|"(?!.*---)(?:[^"\\]|\\.)*")[ \t]*""")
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


def gated_frontmatter(frontmatter: list[str]) -> list[str]:
    """The frontmatter lines the owner approves: none when all it holds is a one-line name: and description:, else
    all of it, since those lines can break the YAML the rest is parsed from."""
    keys = [m.group(1) for line in frontmatter if (m := UNGATED_KEY.fullmatch(line))]
    ungated = all(UNGATED_KEY.fullmatch(line) and keys.count(line.split(":", 1)[0]) == 1
                  and not ODD_BREAKS.search(line) for line in frontmatter)
    return [] if ungated else frontmatter


def surface(text: str | None, injects: bool) -> tuple[object, ...]:
    """What in a SKILL.md needs the owner to change: the frontmatter but for each one-line name: and description:,
    and all of it when either side injects a command (a description can carry the injection). Nothing for an absent
    file; all of a file whose frontmatter cannot be found."""
    if text is None:
        return ((), "" if injects else None)
    parts = split_skill_md(text)
    if parts is None or injects:
        return ("whole", text)
    frontmatter, body = parts
    return (tuple(gated_frontmatter(frontmatter)), body if injects else None)


def runs_text(text: str | None) -> str:
    """The part of a SKILL.md Claude Code runs or obeys, which is what surface() gates: its gated frontmatter, and all
    of it when it injects a command or has no frontmatter. A name read out of ungated text would count as the owner's
    approval of the file it names (covers()), and nobody approved it."""
    if text is None:
        return ""
    parts = split_skill_md(text)
    if parts is None or any(mark in text for mark in INJECTION_MARKS):
        return text
    return "\n".join(gated_frontmatter(parts[0]))


def unquoted(text: str) -> str:
    """text as the shell reads a path out of it: quotes dropped and // read as /."""
    return re.sub("/{2,}", "/", text.replace('"', "").replace("'", ""))


def cut_with_dots(text: str, match: re.Match[str]) -> bool:
    """Whether a name read out of text stops at a character that can carry the path on, with a .. in its token."""
    rest = text[match.end():]
    token = text[match.start():match.end()] + re.split(r"\s", rest, maxsplit=1)[0]
    return bool(rest) and bool(CONTINUES.match(rest)) and ".." in token


def skill_text_names(text: str, skill: str, homes: dict[str, str]) -> set[str]:
    """The files or folders text names by a project's link path or ${CLAUDE_SKILL_DIR}, as paths in this repo ("" for
    every file). homes: each skill's folder by name, from manifest.json."""
    text = unquoted(text)
    names: set[str] = set()
    for match in SKILL_NAMES.finditer(text):
        if cut_with_dots(text, match):
            names.add("")
        elif match.group(1):
            names.add(name_in(homes.get(match.group(1), f"skills/{match.group(1)}"), match.group(2)))
        else:
            names.add(name_in(skill, match.group(3)))
    return names


def name_in(folder: str, rel: str | None) -> str:
    """folder/rel as a repo path; the folder itself when rel is empty."""
    rel = (rel or "").strip().lstrip("/")
    return posixpath.normpath(posixpath.join(folder, rel)) if rel else folder


@functools.cache
def tree(ref: str) -> dict[str, tuple[str, str]]:
    """Every file at ref: its mode and object id, by path."""
    found: dict[str, tuple[str, str]] = {}
    for entry in git("ls-tree", "-r", "-z", "--full-tree", ref).split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            mode, _, sha = meta.split()
            found[path] = (mode, sha)
    return found


def homes(ref: str) -> dict[str, str]:
    """Where manifest.json at ref puts each skill it lists, by name, as a repo path (absent when outside the repo)."""
    found: dict[str, str] = {}
    for (kind, name), path in links(ref)[0].items():
        folder = posixpath.normpath(path)
        if kind == "skills" and not folder.startswith(("/", "../")) and folder != "..":
            found[name] = folder
    return found


def skill_of(path: str, folders: set[str]) -> tuple[str, list[str]] | None:
    """The skill folder path is in, and path's parts inside it: skills/<name>/..., or a folder manifest.json puts a
    skill in (folders); None outside every skill."""
    for folder in sorted(folders, key=len, reverse=True):
        if folder == ".":
            return folder, path.split("/")
        if path.startswith(folder + "/"):
            return folder, path[len(folder) + 1:].split("/")
    parts = path.split("/")
    if parts[0] == "skills" and len(parts) > 2:
        return "/".join(parts[:2]), parts[2:]
    return None


def is_named(path: str, named: tuple[set[str], set[str]]) -> bool:
    prefixes, targets = named
    return (any(n in (".", "") or path.startswith(n) for n in prefixes)
            or any(path == n or path.startswith(n + "/") for n in targets))


def follow_symlinks(symlinks: dict[str, str], prefixes: set[str], targets: set[str]) -> None:
    """Add what each named symlink points to, and a name through a symlinked folder at that folder's target, link by
    link; a chain longer than SYMLINK_HOPS names every file."""
    for _ in range(SYMLINK_HOPS):
        before = len(prefixes) + len(targets)
        for link, target in symlinks.items():
            if is_named(link, (prefixes, targets)):
                targets.add(target)
            prefixes |= {target + n[len(link):] for n in prefixes if n.startswith(link + "/")}
            targets |= {target + n[len(link):] for n in targets if n.startswith(link + "/")}
        if len(prefixes) + len(targets) == before:
            return
    prefixes.add("")


@functools.cache
def named_files(ref: str) -> tuple[set[str], set[str]]:
    """What a settings fragment, what a SKILL.md runs, or a symlink in a skill's folder names at ref, and what a named
    symlink anywhere points to: the names read out of text, which may be cut short at a character the patterns stop
    at and so match as a prefix, and symlink targets, which are exact."""
    prefixes: set[str] = set()
    targets: set[str] = set()
    symlinks: dict[str, str] = {}
    folders = homes(ref)
    for path, (mode, sha) in tree(ref).items():
        found = skill_of(path, set(folders.values()))
        if mode == "120000":
            target = git("cat-file", "-p", sha)
            if not target.startswith("/"):
                symlinks[path] = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                if found:
                    targets.add(symlinks[path])
        elif found and found[1] == ["project-settings.json"]:
            try:
                strings = FragmentStrings.validate_python(json.loads(show(ref, path) or ""))
            except ValueError:
                strings = None
            if strings is None:
                prefixes.add(found[0])
                continue
            text = unquoted("\n".join(strings))
            for match in FRAGMENT_NAMES.finditer(text):
                prefixes.add("" if cut_with_dots(text, match) else name_in(found[0], match.group(1) or match.group(2)))
            prefixes |= skill_text_names(text, found[0], folders)
        elif found and found[1] == ["SKILL.md"]:
            prefixes |= skill_text_names(runs_text(show(ref, path)), found[0], folders)
    follow_symlinks(symlinks, prefixes, targets)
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
    """Paths in a skill's folder that are a symlink or a gitlink on either side of the change."""
    folders = sorted({"skills", *homes(base).values(), *homes(head).values()})
    fields = git("diff", "-z", "--raw", "--no-renames", "--no-abbrev", "--ignore-submodules=none",
                 base, head, "--", *folders).split("\0")
    return {path for meta, path in zip(fields[0::2], fields[1::2]) if LINKED_MODES & set(meta.lstrip(":").split()[:2])}


def runs_in_linked_projects(path: str, named: tuple[set[str], set[str]], base: str, head: str) -> bool:
    if path == MANIFEST:
        return moves_a_link(base, head)
    if path in INSTALLERS or is_named(path, named):
        return True
    found = skill_of(path, {*homes(base).values(), *homes(head).values()})
    if found is None:
        return False
    inner = found[1]
    if "hooks" in inner or ".claude" in inner or inner == ["project-settings.json"]:
        return True
    if inner != ["SKILL.md"]:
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


def covers(ref: str, path: str, merge: str) -> bool:
    """Whether a rule at ref covers path, so the copy ref and merge share was judged under it: manifest.json and the
    installers always; a file named there; in a skill's folder there, its hooks, .claude, project-settings.json, or a
    symlink or gitlink. A SKILL.md nothing names is judged by surface() alone, which lets a prose edit through, so in
    a skill's folder it counts only while the merge does not name it either."""
    if path == MANIFEST or path in INSTALLERS or is_named(path, named_files(ref)):
        return True
    found = skill_of(path, set(homes(ref).values()))
    if found is None:
        return False
    inner = found[1]
    if inner == ["SKILL.md"] and not is_named(path, named_files(merge)):
        return True
    return ("hooks" in inner or ".claude" in inner or inner == ["project-settings.json"]
            or tree(ref).get(path, ("",))[0] in LINKED_MODES)


def composed(merge: str) -> list[str]:
    """The paths a merge changes in what linked projects run that neither side approved: for each parent, linked()
    flags the path between that parent and the merge, or the parent holds the merge's copy while no rule there
    covers it. That is one side's edit, made while no rule covered the file, put together with the other side's rule
    (a name, a command block in a SKILL.md, a skill folder manifest.json moves). Neither side's approval covered it."""
    parents = git("rev-list", "--parents", "-n1", merge).split()[1:]
    if len(parents) < 2:
        return []
    candidates = {path for parent in parents
                  for path in git("diff", "-z", "--name-only", "--no-renames", "--ignore-submodules=none", parent,
                                  merge).split("\0") if path}
    flagged = {parent: set(linked(parent, merge)) for parent in parents}
    return sorted(path for path in candidates
                  if all(path in flagged[parent]
                         or (tree(parent).get(path) == tree(merge).get(path) and not covers(parent, path, merge))
                         for parent in parents))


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
        merges = [head] if len(parents) > 1 else []
        specs = [" ".join([head, *parents])] if merges else []
    else:
        ref = os.environ["BASE"]
        merges = git("rev-list", "--min-parents=2", head, "--not", "--remotes").split()
        specs = git("rev-list", "--parents", head, "--not", "--remotes").splitlines() if merges else []
    bases = judged_bases(lintel, ref, head, specs) if specs else [ref]
    found = list(dict.fromkeys([*(path for base in bases for path in linked(base, head)),
                                *(path for merge in merges for path in composed(merge))]))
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
