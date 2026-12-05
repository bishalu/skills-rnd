#!/usr/bin/env bash
# Opt a git project in or out of skills from this repo, one symlink per skill.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  link.sh link <name>... [--project DIR]     link skills into DIR/.claude/skills/<name>
  link.sh unlink <name>... [--project DIR]   remove those links and their exclude lines
  link.sh list [--project DIR]               list the skills in manifest.json
  link.sh --help

DIR defaults to the current directory and must be inside a git work tree. The
link goes at the work tree's top level: <top>/.claude/skills/<name>.

link, per name:
  1. adds "/.claude/skills/<name>" to the repo's info/exclude (once; never
     committed, never shared), before anything is linked
  2. creates <top>/.claude/skills/<name> -> the skill's absolute path
     (an external source from manifest.json "sources" links to its own path)
  3. confirms git ignores the link; if not, removes it and exits non-zero
  Re-linking the same name is a no-op. An existing real file or directory at
  the link path is never overwritten.

unlink removes only a symlink, and drops the exclude line unless another
worktree of the same repo still has that link. It refuses while the project's
.claude/settings.local.json still names the skill (its link or its folder
here): run `project-settings.py remove <name>` first.

Each new worktree needs its own `link.sh link`: links are never committed.

Exit codes: 0 ok, 1 refused or failed, 2 bad usage.

Examples:
  scripts/link.sh link shinka search-router --project ~/code/myproject
  cd ~/code/myproject && /path/to/skills-rnd/scripts/link.sh unlink shinka
  scripts/link.sh list --project ~/code/myproject
EOF
}

die() { echo "link.sh: $*" >&2; exit 1; }
usage_error() { echo "link.sh: $*" >&2; echo "Run 'link.sh --help' for usage." >&2; exit 2; }

SELF=$(readlink -f "${BASH_SOURCE[0]}")
REPO=$(cd "$(dirname "$SELF")/.." && pwd -P)
MANIFEST="$REPO/manifest.json"
[[ -f "$MANIFEST" ]] || die "manifest not found: $MANIFEST"
command -v python3 >/dev/null || die "python3 is required to read manifest.json"
command -v git >/dev/null || die "git is required"

# One line per entry: name<TAB>kind<TAB>path<TAB>summary-or-note. kind is skill or external.
manifest_rows() {
  python3 - "$MANIFEST" <<'PY'
import json, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
for s in m.get("skills", []):
    print("\t".join([s["name"], "skill", s["path"], s.get("summary", "")]))
for s in m.get("sources", []):
    print("\t".join([s["name"], "external", s["path"], s.get("note", "")]))
PY
}

declare -A KIND=() SRC=() DESC=()
NAMES=()
while IFS=$'\t' read -r name kind path desc; do
  [[ -n "$name" ]] || continue
  NAMES+=("$name"); KIND[$name]=$kind; DESC[$name]=$desc
  if [[ $kind == external ]]; then
    case $path in
      "~") path=$HOME ;;
      "~/"*) path="$HOME/${path#\~/}" ;;
    esac
    SRC[$name]=$path
  else
    SRC[$name]="$REPO/$path"
  fi
done < <(manifest_rows)

# ---------- arguments ----------
cmd=""; project=""; names=()
while (($#)); do
  case $1 in
    -h|--help) usage; exit 0 ;;
    --project) (($# >= 2)) || usage_error "--project needs a directory"; project=$2; shift 2 ;;
    --project=*) project=${1#--project=}; shift ;;
    -*) usage_error "unknown option: $1" ;;
    *) if [[ -z $cmd ]]; then cmd=$1; else names+=("$1"); fi; shift ;;
  esac
done
[[ -n $cmd ]] || { usage >&2; exit 2; }
case $cmd in
  link|unlink) ((${#names[@]})) || usage_error "$cmd needs at least one skill name" ;;
  list) ((${#names[@]} == 0)) || usage_error "list takes no names" ;;
  *) usage_error "unknown command: $cmd" ;;
esac

for n in "${names[@]}"; do
  [[ -n "${KIND[$n]+x}" ]] || die "unknown skill '$n'. Valid names: ${NAMES[*]}"
done

# ---------- the project ----------
dir=${project:-$PWD}
[[ -d $dir ]] || die "not a directory: $dir"
dir=$(cd "$dir" && pwd -P)

in_git_tree() { [[ $(git -C "$1" rev-parse --is-inside-work-tree 2>/dev/null) == true ]]; }

if [[ $cmd == list ]]; then
  top=""
  if in_git_tree "$dir"; then top=$(git -C "$dir" rev-parse --show-toplevel); fi
  for n in "${NAMES[@]}"; do
    mark=""
    [[ ${KIND[$n]} == external ]] && mark=" (external: ${SRC[$n]})"
    state=""
    if [[ -n $top ]]; then
      if [[ -L "$top/.claude/skills/$n" ]]; then state="[linked]   "; else state="[-]        "; fi
    fi
    printf '%s%-22s %s%s\n' "$state" "$n" "${DESC[$n]}" "$mark"
  done
  exit 0
fi

in_git_tree "$dir" || die "$dir is not inside a git work tree; refusing (the link must be git-ignored)"
top=$(git -C "$dir" rev-parse --show-toplevel)
exclude=$(git -C "$dir" rev-parse --git-path info/exclude)
[[ $exclude == /* ]] || exclude="$dir/$exclude"

has_line() { [[ -f $exclude ]] && grep -qxF -- "$1" "$exclude"; }

add_line() {
  has_line "$1" && return 0
  mkdir -p "$(dirname "$exclude")"
  # keep the file newline-terminated before appending
  if [[ -s $exclude && -n $(tail -c1 "$exclude") ]]; then printf '\n' >>"$exclude"; fi
  printf '%s\n' "$1" >>"$exclude"
}

drop_line() {
  has_line "$1" || return 0
  local tmp
  tmp=$(mktemp "$exclude.XXXXXX")
  grep -vxF -- "$1" "$exclude" >"$tmp" || true
  cat "$tmp" >"$exclude"   # rewrite in place: keeps the file's own mode and inode
  rm -f "$tmp"
}

# Is <name> still linked in a worktree of this repo other than $top?
linked_elsewhere() {
  local n=$1 wt
  while IFS= read -r wt; do
    [[ $wt == "$top" ]] && continue
    [[ -L "$wt/.claude/skills/$n" ]] && return 0
  done < <(git -C "$dir" worktree list --porcelain | sed -n 's/^worktree //p')
  return 1
}

do_link() {
  local n=$1 src=${SRC[$1]} dest="$top/.claude/skills/$1" entry="/.claude/skills/$1"
  [[ -e $src ]] || die "$n: source does not exist: $src"
  src=$(cd "$src" && pwd -P)
  if [[ -L $dest ]]; then
    local cur
    cur=$(readlink "$dest")
    [[ $cur == "$src" ]] || die "$n: $dest is already a symlink to $cur; run 'link.sh unlink $n' first"
  elif [[ -e $dest ]]; then
    die "$n: $dest exists and is not a symlink; refusing to overwrite it"
  fi
  add_line "$entry"
  if [[ ! -L $dest ]]; then
    mkdir -p "$top/.claude/skills"
    ln -s "$src" "$dest"
  fi
  if ! git -C "$top" check-ignore -q ".claude/skills/$n"; then
    rm -f "$dest"
    die "$n: git does not ignore .claude/skills/$n even with '$entry' in $exclude (a .gitignore negation, or the path is tracked?); link removed"
  fi
  echo "linked $n: $dest -> $src"
}

do_unlink() {
  local n=$1 dest="$top/.claude/skills/$1" entry="/.claude/skills/$1"
  # A hook or rule left pointing into a removed link fails on every call it matches (a missing
  # hook script makes Claude Code refuse every Bash command), so the settings go first.
  if [[ -L $dest && -f "$top/.claude/settings.local.json" ]] \
      && grep -qF -e "/.claude/skills/$n/" -e "${SRC[$n]}/" "$top/.claude/settings.local.json"; then
    die "$n: $top/.claude/settings.local.json still names skill $n; run 'project-settings.py remove $n' first"
  fi
  if [[ -L $dest ]]; then
    rm -f "$dest"
    echo "unlinked $n: removed $dest"
  elif [[ -e $dest ]]; then
    die "$n: $dest is not a symlink; refusing to remove it"
  else
    echo "$n: not linked in $top"
  fi
  if linked_elsewhere "$n"; then
    echo "$n: kept '$entry' in $exclude (another worktree still links it)"
  else
    drop_line "$entry"
  fi
}

for n in "${names[@]}"; do
  if [[ $cmd == link ]]; then do_link "$n"; else do_unlink "$n"; fi
done
