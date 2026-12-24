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
`./scripts/check` is lintel's shared gate ([The gate](https://github.com/bishalu/lintel/blob/v0.3.1/python/README.md#the-gate)).
It checks only what a commit or push carries, in a temporary worktree, never the rest of the tree. lintel runs its
own checks on every tier: owner approval (baselines, suppressions, lint config, owner paths), gitleaks, then on
changed files Ruff, lintel's ast-grep rules and shellcheck (`.lintel-baseline.json`), shell coverage and lintel's
doc check. [`lintel.toml`](lintel.toml) adds this repo's steps:

| Tier | Repo steps |
|---|---|
| Commit (staged files) | `scripts/gate/linked.py --gate`: what a project that links a skill runs needs the owner |
| Push (each pushed commit) | the same, then `link.test.sh`, and pytest over `scripts/`, `skills/dispatch-sandbox-agents` and `skills/milestone-supervisor`, all offline |

`skills/shinka/tests` are not in the gate; run them with that skill's own instructions.

## Baselines
Findings that existed when lintel was adopted are recorded in config, never in the source:
- Ruff: `[lint.extend-per-file-ignores]` in `ruff.toml` lists the codes each file had. A new file gets no entry.
- lintel's ast-grep rules and shellcheck (warning and above): `.lintel-baseline.json`, counts per file and rule.
  A count above it fails: fix the code. A count below it passes and prints the prune command; the baseline is an
  owner path, so the owner runs `python3 -I .lint-config/python/file_baseline.py prune --shellcheck <files>` and
  commits it.

## Hooks
`./scripts/check --install` writes lintel's `pre-commit` and `pre-push` hooks into `.git/hooks`, the vendored
agent guard, and the pinned tools (Ruff, ast-grep, shellcheck, pytest and duckdb through `uvx`; gitleaks into git's
common dir). How the hooks, linked worktrees, merges and pushes are judged, and the threat model:
[lintel's Hooks](https://github.com/bishalu/lintel/blob/v0.3.1/python/README.md#hooks) and
[Owner approval](https://github.com/bishalu/lintel/blob/v0.3.1/python/README.md#owner-approval).
`scripts/gate/linked.py` judges merges the same way, and also refuses a merge that puts a file one side named
together with an edit the other side made while it was unnamed.

## When a check blocks you
Read the error: it says what to do and links back here. Fix the code. Baseline entries, suppressions, lint config,
`lintel.toml`, `scripts/check`, `scripts/gate/`, `.shellcheckrc`, `.gitleaks.toml`, `.gitleaksignore`, anything
under `.claude/`, and what a project that links a skill runs need the owner, who approves with `LINTEL_OWNER=1`.
That last is a skill's `hooks/`, its `project-settings.json`, its `SKILL.md` frontmatter beyond a one-line `name:`
and `description:`, all of a `SKILL.md` that injects a command (`` !` ``), the files those name (and what a named
symlink points to), a symlink under a skill's folder, `scripts/link.sh`, `scripts/project-settings.py`, and a
`manifest.json` change to where a skill links (`scripts/gate/linked.py`); the same rules apply wherever
`manifest.json` puts a skill.
Agents never set it or skip hooks (`.claude/hooks/guard_bash.py`, lintel's guard, refuses `--no-verify`, `SKIP=` and
the rest). The gate ignores `gitleaks:allow` comments: build a secret-shaped test fixture at runtime instead. If a
rule is wrong, say so, so it gets fixed in [lintel](https://github.com/bishalu/lintel/blob/v0.3.1/python/README.md).
If the guard says this session inherited `LINTEL_OWNER`, stop: the owner restarts Claude from a shell without it.

## Where things live
- `skills/<name>/`: one skill each; `manifest.json` lists them. A link points at the folder, so anything added there
  reaches every project that links the skill.
- `skills/<name>/project-settings.json` and `skills/<name>/hooks/`: what `scripts/project-settings.py` registers in
  a project. The repo's own `.claude/`, this file and `CLAUDE.md` are for work on this repo and never reach a linked
  project; `scripts/link.test.sh` checks that.
- `scripts/link.sh`, `scripts/project-settings.py`: opt a project in and out.
- Lessons from past work: `docs/solutions/`. Plans: `docs/plans/`.

## When the owner corrects you
A mistake that happened twice becomes a check (a lintel rule, a test, or a `lintel.toml` step), not a sentence
here. A lesson no check can carry goes to `ce-compound` (`docs/solutions/`).
