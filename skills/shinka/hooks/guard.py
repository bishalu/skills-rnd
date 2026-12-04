#!/usr/bin/env python3
"""PreToolUse hook for /shinka: a logged verdict rule cannot be edited (`verdict-first`).

A rule is locked when RULE.sha.json sits beside it (written by scripts/rule_sha.py), or, for booths logged before
that script, when a verdict_rule*.md file's sha256 matches a rule_sha.json in its folder. Edit, Write, MultiEdit
and NotebookEdit on a locked rule (or on its .sha.json record) are denied, and so are shell commands that write
or delete it (redirects, sed/perl -i, tee, cp or install onto it, mv, rm, truncate, git checkout/restore, and rm or
mv of a folder that holds one). Commands are read line by line, heredoc bodies are skipped, a `cd` moves the base
for later paths, and a line whose quotes do not balance is still scanned word by word. Reads pass. rule_sha.py
itself passes: it is the sanctioned way to replace a rule before generation 0.

Reads the hook JSON on stdin; prints a deny decision on stdout or nothing. Any error of its own fails open (exit 0,
message on stderr), so a guard bug never blocks unrelated work.
"""
import fnmatch
import hashlib
import json
import os
import re
import shlex
import sys

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SEPARATORS = {";", "&&", "||", "|", "&", "(", ")"}
REDIRECTS = {">", ">>", ">|", "&>", "&>>", "1>", "2>"}
DELETE_OR_MOVE = {"mv", "rm", "unlink", "shred", "truncate"}
COPY_ONTO = {"cp", "install", "rsync", "ln"}
WRITERS = {"sed", "perl", "tee", "dd", "git", *DELETE_OR_MOVE, *COPY_ONTO}
RECORD = ".sha.json"
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")   # not a <<< here-string
ROUGH_TOKEN = re.compile(r"&&|\|\||>>|&>>?|>\||[;&|()<>]|[^\s;&|()<>]+")
PERL_ARG_SWITCHES = set("eEMmIxCdD0l")   # the rest of the cluster is this switch's value
WALK_LIMIT = 20000


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def locked(path):
    """Return the record that locks `path`, or None. A record locks itself while its rule exists."""
    if os.path.isfile(path + RECORD):
        return path + RECORD
    if path.endswith(RECORD) and os.path.isfile(path) and os.path.isfile(path[:-len(RECORD)]):
        return path
    if not fnmatch.fnmatch(os.path.basename(path), "verdict_rule*.md"):
        return None
    legacy = os.path.join(os.path.dirname(path), "rule_sha.json")
    try:
        with open(legacy, encoding="utf-8") as f:
            logged = json.load(f).get("sha256")
        return legacy if logged == sha256(path) else None
    except (OSError, ValueError, AttributeError):
        return None


def resolve(word, cwd):
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(word)))


def lines(command):
    """The command's lines with backslash continuations joined and heredoc bodies dropped."""
    out, delim = [], None
    for line in command.replace("\\\n", " ").splitlines():
        if delim is not None:
            if line.strip() == delim:
                delim = None
            continue
        out.append(line)
        m = HEREDOC.search(line)
        if m:
            delim = m.group(2)
    return out


def tokens(line):
    try:
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:   # unbalanced quotes: scan the words anyway rather than let the line through
        return [t.strip("'\"") for t in ROUGH_TOKEN.findall(line)]


def segments(command):
    for line in lines(command):
        seg = []
        for tok in tokens(line):
            if tok in SEPARATORS:
                if seg:
                    yield seg
                seg = []
            else:
                seg.append(tok)
        if seg:
            yield seg


def first_locked(paths):
    for p in paths:
        record = locked(p)
        if record:
            return p, record
    return None


def locked_inside(paths):
    """The first locked rule under any folder in `paths` (rm -r, mv of a run folder)."""
    for d in paths:
        if not os.path.isdir(d) or os.path.islink(d):
            continue
        seen = 0
        for root, dirs, files in os.walk(d):
            dirs[:] = [x for x in dirs if x != ".git"]
            for name in files:
                found = first_locked([os.path.join(root, name)])
                if found:
                    return found
            seen += len(files)
            if seen > WALK_LIMIT:
                break
    return None


def perl_inplace(args):
    for a in args:
        if not a.startswith("-") or a.startswith("--"):
            continue
        for c in a[1:]:
            if c == "i":
                return True
            if c in PERL_ARG_SWITCHES:
                break
    return False


def bash_target(command, cwd):
    """(locked file, its record) for the first locked rule a shell command would write, or None."""
    base = cwd
    for seg in segments(command):
        if any(os.path.basename(w) == "rule_sha.py" for w in seg):
            continue
        found = first_locked(resolve(seg[i + 1], base) for i, w in enumerate(seg[:-1]) if w in REDIRECTS)
        if found:
            return found
        words = [w for w in seg if w not in REDIRECTS and not w.startswith("<")]
        while words and "=" in words[0] and not words[0].startswith("-"):
            words = words[1:]                      # FOO=bar cmd ...
        if words and words[0] in ("sudo", "command", "env"):
            words = words[1:]
        if words and words[0] in ("cd", "pushd") and len(words) == 2 and words[1] != "-":
            base = resolve(words[1], base)         # later segments run from there
            continue
        if not words or os.path.basename(words[0]) not in WRITERS:
            continue
        cmd, args = os.path.basename(words[0]), words[1:]
        paths = [resolve(a, base) for a in args if not a.startswith("-")]
        if cmd == "sed" and any(a.startswith("-i") or a == "--in-place" for a in args):
            found = first_locked(paths)
        elif cmd == "perl" and perl_inplace(args):
            found = first_locked(paths)
        elif cmd in ("tee", *DELETE_OR_MOVE):
            found = first_locked(paths) or (cmd != "tee" and locked_inside(paths))
        elif cmd in COPY_ONTO and paths:
            dest = paths[-1]                        # only the destination is written
            onto = [os.path.join(dest, os.path.basename(p)) for p in paths[:-1]] if os.path.isdir(dest) else [dest]
            found = first_locked(onto)
        elif cmd == "dd":
            found = first_locked(resolve(a[3:], base) for a in args if a.startswith("of="))
        elif cmd == "git" and args and args[0] in ("checkout", "restore", "mv", "rm", "stash"):
            found = first_locked(paths) or (args[0] in ("mv", "rm") and locked_inside(paths))
        if found:
            return found
    return None


def deny(path, record):
    script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "rule_sha.py")
    reason = (f"/shinka verdict-first: {path} is a logged verdict rule (locked by {record}). The rule never changes "
              f"after it is logged. Before generation 0 has a score, replace it with `python3 "
              f"{script} relog RULE --from NEW --reason ...`; after that, a changed "
              "fact starts a new wave with a new rule.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def main():
    payload = json.load(sys.stdin)
    tool = payload.get("tool_name")
    inp = payload.get("tool_input") or {}
    cwd = payload.get("cwd") or os.getcwd()
    found = None
    if tool in EDIT_TOOLS:
        p = inp.get("file_path") or inp.get("notebook_path")
        if p:
            found = first_locked([resolve(p, cwd)])
    elif tool == "Bash" and inp.get("command"):
        found = bash_target(inp["command"], cwd)
    if found:
        deny(*found)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # fail open: a guard bug must not block unrelated work
        print(f"shinka guard: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(0)
