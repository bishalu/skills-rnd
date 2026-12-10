# AGENTS.md

Map of this repo: experimental Claude Code skills that projects opt into one symlink at a time. Rules live in checks,
not here: if `./scripts/check` passes, the conventions it covers are met. Read [README.md](README.md) for what each
skill is and how a project links it.

## Commands
| Do | Run |
|---|---|
| Set up (once per clone) | `./scripts/check --install` (also fetches lintel into `.lint-config`) |
| **Before saying "done"** | `./scripts/check` (the commit hook runs the same), then `./scripts/check --pre-push` |
| Link tests | `bash scripts/link.test.sh` |
| Python tests | `uvx --with duckdb==2.0.1 pytest@8.4.2 -q scripts skills/dispatch-sandbox-agents skills/milestone-supervisor` |
| Milestone driver tests | `bash skills/milestone-supervisor/run-milestones.test.sh`: several minutes, so no hook runs it. Run it by hand, alone, after changing `run-milestones.sh` |

Run test suites under `nice -n 19`. Never link a skill into a real project to test something: the suites link into
throwaway repos with a fake `$HOME`.

## Checks
`./scripts/check` checks only what a commit or push carries, in a temporary worktree, never the rest of the tree:

| Tier | Runs |
|---|---|
| Commit (staged files) | lintel's `baseline_guard` (lint config, suppressions), `scripts/gate/baseline.py guard`, gitleaks on the staged diff, then on changed files Ruff, lintel's ast-grep rules and shellcheck (`baseline.py check`), shell coverage, lintel's doc check, and the agent-guard tests when `.claude/hooks/` changed |
| Push (each pushed commit) | the same over the pushed range, gitleaks over the pushed commits, then the agent-guard tests, `link.test.sh`, and pytest over `scripts/`, `skills/dispatch-sandbox-agents` and `skills/milestone-supervisor`, all offline |

`skills/shinka/tests` are not in the gate; run them with that skill's own instructions.

## Baselines
Findings that existed when lintel was adopted are recorded in config, never in the source:
- Ruff: `[lint.extend-per-file-ignores]` in `ruff.toml` lists the codes each file had. A new file gets no entry.
- lintel's ast-grep rules and shellcheck (warning and above): `.lintel-baseline.json`, counts per file and rule.
  A count above it fails: fix the code. A count below it asks you to run
  `python3 -I scripts/gate/baseline.py prune <files>` and stage the result, so the baseline shrinks.

## Hooks
`./scripts/check --install` writes plain `pre-commit` and `pre-push` hooks into `.git/hooks` and fetches the pinned
tools (Ruff, ast-grep, shellcheck, pytest and duckdb through `uvx`; gitleaks into git's common dir). They are not the
pre-commit framework, which stashes unstaged changes while it runs. A branch whose HEAD has no `scripts/check` is
not gated, in any worktree; on one that has it, a missing or non-executable `scripts/check` blocks the commit. A push
from a checkout without it is refused when it carries a commit that has it: push that from a gated branch.
There is no pre-merge-commit hook: a merge with conflicts is checked when you commit it, and a clean merge when you
push it. A merge is judged only on what it changes itself (`scripts/gate/judged.py`): a file equal to what a parent
brought in, or to git's own merge of both sides, was checked on that side, so merging `main` in needs no owner. A
conflict resolution, or taking back a copy the other side never changed, is checked like any edit. The push tier
also judges every other pushed commit against its own parent, so a later commit cannot put back what a clean merge
of `main` replaced.
`.lint-config` must be a clean checkout of the pinned commit. Linked worktrees share these hooks; one whose
`.lint-config` is not initialised uses the main worktree's when that is one, and otherwise is told to run
`git submodule update --init .lint-config`.
The gate stops accidental and drive-by changes, not deliberate local subversion: crafted refs, merge drivers or
hand-written merge state can get past it, as can anyone who skips hooks, so those are not treated as gate bugs.

## When a check blocks you
Read the error: it says what to do and links back here. Fix the code. A deliberate secret-shaped test fixture line
ends with a `gitleaks:allow` comment. Baseline entries, suppressions, lint config, `scripts/check`, `scripts/gate/`,
`.shellcheckrc`, anything under `.claude/`, and what a project that links a skill runs need the owner, who approves
with `LINTEL_OWNER=1`. That last is a skill's `hooks/`, its `project-settings.json`, its `SKILL.md` frontmatter
beyond a one-line `name:` and `description:`, all of a `SKILL.md` that injects a command (`` !` ``), the files
those name, a symlink under `skills/`, `scripts/link.sh`, `scripts/project-settings.py`, and a `manifest.json` change
to where a skill links (`scripts/gate/linked.py`).
Agents never set it or skip hooks (`.claude/hooks/guard_bash.py` refuses `--no-verify`, `SKIP=` and the rest, and
refuses `git commit`, `push` and `merge` while `LINTEL_OWNER` is in the session's environment). If a rule is wrong, say so,
so it gets fixed in [lintel](https://github.com/bishalu/lintel/blob/v0.2.2/python/README.md).

## Where things live
- `skills/<name>/`: one skill each; `manifest.json` lists them. A link points at the folder, so anything added there
  reaches every project that links the skill.
- `skills/<name>/project-settings.json` and `skills/<name>/hooks/`: what `scripts/project-settings.py` registers in
  a project. The repo's own `.claude/`, this file and `CLAUDE.md` are for work on this repo and never reach a linked
  project; `scripts/link.test.sh` checks that.
- `scripts/link.sh`, `scripts/project-settings.py`: opt a project in and out.
- Lessons from past work: `docs/solutions/`. Plans: `docs/plans/`.

## When the owner corrects you
A mistake that happened twice becomes a check (a lintel rule, a test, or a `scripts/gate/` step), not a sentence
here. A lesson no check can carry goes to `ce-compound` (`docs/solutions/`).
