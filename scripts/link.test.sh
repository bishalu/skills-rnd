#!/usr/bin/env bash
# Exercises scripts/link.sh in a throwaway directory. Run: scripts/link.test.sh
# Uses $TMPDIR (default /tmp) for scratch and a fake $HOME, so it touches nothing real.
set -euo pipefail

LINK=$(readlink -f "$(dirname "${BASH_SOURCE[0]}")/link.sh")
REPO=$(cd "$(dirname "$LINK")/.." && pwd -P)

T=$(mktemp -d "${TMPDIR:-/tmp}/skills-rnd-link-test.XXXXXX")
T=$(cd "$T" && pwd -P)
trap 'rm -rf "$T"' EXIT

# Hermetic git: no global config, hooks or excludes from the real home.
export HOME="$T/home"
mkdir -p "$HOME/sssf/.claude/skills/sssf"
echo "fake external skill" >"$HOME/sssf/.claude/skills/sssf/SKILL.md"
export GIT_CONFIG_NOSYSTEM=1
export GIT_CEILING_DIRECTORIES="$T"   # the "outside a git tree" case holds even if $TMPDIR sits in a repo
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid

pass=0; fail=0
ok()  { pass=$((pass + 1)); echo "ok   - $*"; }
bad() { fail=$((fail + 1)); echo "FAIL - $*"; }
check() { local d=$1; shift; if "$@"; then ok "$d"; else bad "$d"; fi; }

# run CMD...: captures exit code in RC and combined output in OUT, never aborts the script
run() { set +e; OUT=$("$@" 2>&1); RC=$?; set -e; }

exclude_of() {
  local p
  p=$(git -C "$1" rev-parse --git-path info/exclude)
  [[ $p == /* ]] || p="$1/$p"
  echo "$p"
}
count_line() { local f; f=$(exclude_of "$1"); [[ -f $f ]] || { echo 0; return; }; grep -cxF -- "$2" "$f" || true; }

# ---------- a plain repo ----------
P="$T/proj"
git init -q -b main "$P"
echo hi >"$P/README"
git -C "$P" add README && git -C "$P" commit -qm init
before=$(git -C "$P" status --porcelain)

run "$LINK" link genetic-search search-router --project "$P"
check "link two skills in a plain repo exits 0" test "$RC" -eq 0
check "link is a symlink to the repo's skill" test "$(readlink "$P/.claude/skills/genetic-search")" = "$REPO/skills/genetic-search"
check "second skill linked too" test -L "$P/.claude/skills/search-router"
check "exclude line written once" test "$(count_line "$P" /.claude/skills/genetic-search)" -eq 1
check "git ignores the link" git -C "$P" check-ignore -q .claude/skills/genetic-search
check "git status shows nothing new after link" test "$(git -C "$P" status --porcelain)" = "$before"
check "git status --ignored lists it as ignored only" \
  bash -c "git -C '$P' status --porcelain --ignored | grep -q '^!! .claude/'"

# ---------- idempotent re-link ----------
run "$LINK" link genetic-search --project "$P"
check "re-link exits 0" test "$RC" -eq 0
check "re-link keeps one exclude line" test "$(count_line "$P" /.claude/skills/genetic-search)" -eq 1
check "re-link keeps the same target" test "$(readlink "$P/.claude/skills/genetic-search")" = "$REPO/skills/genetic-search"

# ---------- default project is the current directory, including a subdirectory ----------
mkdir -p "$P/sub/dir"
(cd "$P/sub/dir" && run "$LINK" link optuna-search; echo "$RC" >"$T/rc")
check "link from a subdirectory with no --project exits 0" test "$(cat "$T/rc")" -eq 0
check "subdirectory link lands at the top level" test -L "$P/.claude/skills/optuna-search"
check "status still clean" test "$(git -C "$P" status --porcelain)" = "$before"

# ---------- external source from the manifest ----------
run "$LINK" link sssf --project "$P"
check "external source links" test "$RC" -eq 0
check "external link points at the expanded ~ path" \
  test "$(readlink "$P/.claude/skills/sssf")" = "$HOME/sssf/.claude/skills/sssf"

# ---------- a worktree (.git is a file there) ----------
W="$T/proj-wt"
git -C "$P" worktree add -q -b wt "$W"
check "worktree .git is a file" test -f "$W/.git"
wt_before=$(git -C "$W" status --porcelain)
run "$LINK" link genetic-search genetic-search --project "$W"
check "link in a worktree exits 0" test "$RC" -eq 0
check "worktree link created" test -L "$W/.claude/skills/genetic-search"
check "worktree link ignored" git -C "$W" check-ignore -q .claude/skills/genetic-search
check "worktree status shows nothing new" test "$(git -C "$W" status --porcelain)" = "$wt_before"
check "main checkout status still clean" test "$(git -C "$P" status --porcelain)" = "$before"
check "worktree shares one exclude line" test "$(count_line "$W" /.claude/skills/genetic-search)" -eq 1

# ---------- unlink ----------
run "$LINK" unlink genetic-search --project "$P"
check "unlink exits 0" test "$RC" -eq 0
check "unlink removed the main checkout's link" test ! -e "$P/.claude/skills/genetic-search"
check "unlink kept the exclude line while the worktree still links it" \
  test "$(count_line "$P" /.claude/skills/genetic-search)" -eq 1
check "worktree link untouched" test -L "$W/.claude/skills/genetic-search"
check "worktree status still clean after main unlink" test "$(git -C "$W" status --porcelain)" = "$wt_before"
run "$LINK" unlink genetic-search --project "$W"
check "unlink in the last worktree drops the exclude line" \
  test "$(count_line "$P" /.claude/skills/genetic-search)" -eq 0
check "skill source still exists after unlink" test -f "$REPO/skills/genetic-search/SKILL.md"
run "$LINK" unlink genetic-search --project "$P"
check "unlink of a name that is not linked exits 0" test "$RC" -eq 0

# ---------- refusals ----------
N="$T/not-a-repo"; mkdir -p "$N"
run "$LINK" link shinka --project "$N"
check "refuses outside a git work tree" test "$RC" -ne 0
check "no link created outside a git tree" test ! -e "$N/.claude"
check "message says why" grep -q "not inside a git work tree" <<<"$OUT"

mkdir -p "$P/.claude/skills/shinka"
echo mine >"$P/.claude/skills/shinka/keep.txt"
run "$LINK" link shinka --project "$P"
check "refuses over an existing real directory" test "$RC" -ne 0
check "real directory left as it was" test -f "$P/.claude/skills/shinka/keep.txt" -a ! -L "$P/.claude/skills/shinka"
run "$LINK" unlink shinka --project "$P"
check "unlink refuses a real directory" test "$RC" -ne 0
check "real directory still there after unlink" test -f "$P/.claude/skills/shinka/keep.txt"

ln -s /nonexistent/elsewhere "$P/.claude/skills/frontend-iteration"
run "$LINK" link frontend-iteration --project "$P"
check "refuses to replace a symlink that points elsewhere" test "$RC" -ne 0
check "foreign symlink left as it was" test "$(readlink "$P/.claude/skills/frontend-iteration")" = /nonexistent/elsewhere

run "$LINK" link no-such-skill --project "$P"
check "unknown name fails" test "$RC" -ne 0
check "unknown name message lists the valid names" grep -q "Valid names: .*shinka" <<<"$OUT"
check "unknown name creates nothing" test ! -e "$P/.claude/skills/no-such-skill"

# a .gitignore negation that defeats the exclude: the link must be rolled back
printf '!/.claude/skills/training-iteration\n' >"$P/.gitignore"
git -C "$P" add .gitignore && git -C "$P" commit -qm negation
run "$LINK" link training-iteration --project "$P"
check "refuses when git would not ignore the link" test "$RC" -ne 0
check "un-ignored link was removed" test ! -e "$P/.claude/skills/training-iteration" -a ! -L "$P/.claude/skills/training-iteration"

# ---------- this repo's own agent files never reach a linked project ----------
# The repo's .claude/ (the commit gate's settings and guard hook), AGENTS.md and CLAUDE.md are for work on this
# repo. A project that links every skill and applies every skill's settings gets the skills and their own
# hooks, and nothing else.
L="$T/leak"
git init -q -b main "$L"
git -C "$L" commit -q --allow-empty -m init
mapfile -t ALL < <(python3 -c 'import json, sys; print("\n".join(s["name"] for s in json.load(open(sys.argv[1]))["skills"]))' "$REPO/manifest.json")
run "$LINK" link "${ALL[@]}" --project "$L"
check "linking every skill exits 0" test "$RC" -eq 0
run python3 "$REPO/scripts/project-settings.py" apply dispatch-sandbox-agents milestone-supervisor --project "$L"
check "applying every skill's project settings exits 0" test "$RC" -eq 0
check "the project's .claude holds only skills/ and settings.local.json" \
  test "$(find "$L/.claude" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort | paste -sd' ')" = "settings.local.json skills"
links_ok=1
for n in "${ALL[@]}"; do
  [[ $(readlink "$L/.claude/skills/$n") == "$REPO/skills/$n" ]] || links_ok=0
done
check "each link is exactly the manifest skill's folder" test "$links_ok" -eq 1
check "the project has exactly one link per manifest skill" \
  test "$(find "$L/.claude/skills" -mindepth 1 -maxdepth 1 | wc -l)" -eq "${#ALL[@]}"
check "no linked skill carries a .claude/ path, AGENTS.md or CLAUDE.md" \
  test -z "$(find -L "$L/.claude/skills" \( -path '*/.claude' -o -name AGENTS.md -o -name CLAUDE.md \) -print -quit)"
check "the project's settings name none of this repo's own agent files" \
  bash -c "! grep -qE 'guard_bash|LINTEL_OWNER|AGENTS\.md|$REPO/\.claude/' '$L/.claude/settings.local.json'"
check "the project's settings name this repo's skills" grep -qF "$REPO/skills/" "$L/.claude/settings.local.json"
check "the project's settings name only skills/ paths in this repo" \
  bash -c "! grep -oE '$REPO/[^\" ]*' '$L/.claude/settings.local.json' | grep -qv '^$REPO/skills/'"
check "the project shows nothing new to git" test -z "$(git -C "$L" status --porcelain)"

# ---------- help, usage, list ----------
run "$LINK" --help
check "--help exits 0" test "$RC" -eq 0
check "--help mentions worktrees" grep -qi "worktree" <<<"$OUT"
run "$LINK"
check "no command is a usage error (2)" test "$RC" -eq 2
run "$LINK" link
check "link with no names is a usage error (2)" test "$RC" -eq 2
run "$LINK" list --project "$P"
check "list exits 0" test "$RC" -eq 0
check "list marks a linked skill" grep -q '^\[linked\] *search-router' <<<"$OUT"
check "list shows the external source" grep -q 'sssf.*external' <<<"$OUT"

echo
echo "$pass passed, $fail failed"
((fail == 0))
