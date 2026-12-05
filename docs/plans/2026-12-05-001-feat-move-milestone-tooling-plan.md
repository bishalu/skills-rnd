---
title: Move the milestone tooling into skills-rnd - Plan
type: feat
date: 2026-12-05
artifact_contract: ce-unified-plan/v1
product_contract_source: owner decision (milestones are R&D, opt-in per project)
execution: code
---

# Move the milestone tooling into skills-rnd - Plan

## Goal Capsule

- **Objective:** a project that wants unattended sandbox work (milestone runs or ad-hoc sandbox dispatch) opts in to
  it explicitly, and every other session on the machine no longer loads those skills, their hooks or their
  permission rules.
- **Means:** move `milestone-supervisor` and `dispatch-sandbox-agents` from agent-skill-stack into this repo, link
  them per project with `scripts/link.sh`, add a per-project opt-in for their hooks and settings (KTD3), then
  remove them from the stack (KTD4).
- **Authority:** the owner's decision in the task; this repo's README and `link.sh` conventions; the stack's
  AGENTS.md for its gate.
- **Stop conditions:** a moved test that fails here and passed in the stack; a stack check that needs a change to
  the gate itself; private names, paths, account IDs or emails in new content.
- **Execution profile:** two PRs, opened ready and not merged. This repo's PR merges first; the stack PR second;
  the live re-pin waits for the owner and for no milestone run being active.

## Product Contract

### Summary

The two skills, their tests, scripts, templates and both hooks (`sandbox_ce_gate.py` on the host,
`ce_lifecycle_guard.py` seeded into sandboxes) move to `skills/` here. The stack stops building, installing and
registering them, and its docs, router and eval stop naming them as installed.

### Requirements

- **R1.** `skills/milestone-supervisor/` and `skills/dispatch-sandbox-agents/` hold the stack's files at the source
  commit byte for byte, except path text that named the global install.
- **R2.** `manifest.json` lists both; `link.sh link milestone-supervisor dispatch-sandbox-agents` works unchanged.
- **R3.** A project opts in to the gate hook and the supervisor's permission rules separately from linking, writes
  them only into its own git-ignored `.claude/settings.local.json`, can preview the change, and can remove exactly
  what was added. Nothing that refuses commands arrives as a side effect of a link.
- **R4.** The moved tests pass here: pytest over both skills, plus tests for the opt-in script.
- **R5.** The stack no longer ships the skills (src/, `build.py`, curation, MANIFEST, DEVIATIONS), no longer has
  `install.sh --hooks`, and its snippets no longer carry milestone permissions, the autoMode line or the
  "Milestone runs" CLAUDE.md section.
- **R6.** A re-pinned live install does not leave a hook pointing at a deleted file (that would block every Bash
  call) nor the exact rules and environment line the old snippet wrote.
- **R7.** Stack docs (README, ARCHITECTURE, CONCEPTS, UPDATING, AGENTS, CREDITS), `engineering-router`,
  `host-ticket-runner` and the routing eval no longer present the two skills as installed; where they are named,
  they say the skills live in skills-rnd.
- **R8.** No private project names, paths, account IDs or emails in new content in either public repo.

### Scope Boundaries

- Not changing what the skills, driver or hooks do.
- Not re-pinning the live install, and not touching any project's `.claude/`.
- `docs/plans/` and `eval/results/` in the stack are historical records and stay as written.

## Planning Contract

### Key Technical Decisions

- **KTD1 Copy, not a history merge.** The stack's history of these paths carries private project names in commit
  messages and old blobs, and a personal email as author on 20 commits. A `subtree split` would publish them again
  in a new repo. Copy the tree at the source commit and name that commit in the commit message.
- **KTD2 Paths follow the link.** Docs that said `~/.claude/skills/milestone-supervisor/...` now say the
  project's link, `<root>/.claude/skills/milestone-supervisor/...`. The driver finds its siblings through
  `readlink -f "${BASH_SOURCE[0]}"`, so it needs no change.
- **KTD3 `scripts/project-settings.py`.** Per-skill fragments `skills/<name>/project-settings.json` hold the hook
  and the permission rules, with `{{SKILL_DIR}}` for the skill in the skills-rnd checkout the link points at (not
  the link: a merged branch can replace a link in the project's tree, and the gate must not run its files). `apply <name>...` unions
  them into `<top>/.claude/settings.local.json` (excluded through `info/exclude` like a link, confirmed with
  `git check-ignore`), `--dry-run` prints a unified diff and writes nothing, `remove <name>...` drops only the entries apply
  added (recorded per worktree in the git dir), so the owner's own identical rules stay. Only the milestone-supervisor
  fragment grants `agent-sandbox run`/`enter` (they take `--mount`, `--direct` and a command): the owner's decision
  ("opt-in projects only"), so a linked project keeps the no-prompt launch flow and nothing global grants them. It refuses when the skill is not linked (a registered hook whose file is missing blocks every
  Bash call). `link.sh unlink` refuses while `settings.local.json` still names the skill's folder.
- **KTD4 The stack retires what it wrote, before the gate's script can go.** `scripts/retire-settings.py` removes the
  `PreToolUse` command `--hooks` wrote for `sandbox_ce_gate.py`, every permission rule and environment line any
  release's snippet wrote for the two skills, and the `agent-sandbox run`/`enter` verbs (ungated without the hook),
  and prints each removal; entries the owner changed are left and named. `build.py` runs it before deleting the
  install's `build/`, and a full `install.sh` before removing links. `--config-only` removes no link and may run
  mid-run, so it defers whatever is still linked (refined after review).
- **KTD5 The eval drops the cases.** The three corpus cases and one held-out case that require or allow the two
  skills are removed and the names leave every `forbid` list; ROUTING-EVAL.md states the new counts and why.
- **KTD6 The learning moves with its module.** `docs/solutions/security-issues/ce-gate-merge-detection-silent-bypass.md`
  is copied here with paths updated; the stack keeps its copy, re-pointed at skills-rnd, since its prevention
  rules are cited for the stack's own gate.

## Implementation Units

### U1. Copy the skills into skills-rnd (R1, R2, R8)

- **Files:** `skills/milestone-supervisor/**`, `skills/dispatch-sandbox-agents/**`, `manifest.json`, `README.md`,
  `NOTICE.md` (the "ideas borrowed" credits move from the stack's CREDITS.md).
- **Approach:** `cp -a` from the stack at the source commit; then the KTD2 path edits in SKILL.md, LOGGING.md,
  SETUP.md and the gate's docstring.
- **Verification:** `diff -r` against the stack shows only the path edits; a grep for private names is empty.

### U2. Project opt-in for hooks and settings (R3)

- **Files:** `scripts/project-settings.py`, `scripts/project-settings_test.py`,
  `skills/dispatch-sandbox-agents/project-settings.json`, `skills/milestone-supervisor/project-settings.json`,
  `scripts/link.sh`, `scripts/link.test.sh`, README.
- **Test scenarios:** apply into an existing settings file keeps the owner's hooks and keys and joins the Bash
  matcher; a rerun is a no-op; `--dry-run` writes nothing and prints the line; a wrong-shaped or invalid file is
  left byte-identical and the run fails; refusal when the skill is not linked; the registered command runs from a
  path with spaces; `remove` drops only what apply added; the file is git-ignored and `git status` stays clean; no
  fragment grants an exec-capable prefix or an edit over the driver folder or `.milestones/config`; `unlink`
  refuses while settings still name the skill.

### U3. Run the moved tests here (R4)

- `uv run --with pytest pytest -q skills/dispatch-sandbox-agents skills/milestone-supervisor scripts`
- `bash scripts/link.test.sh`; `run-milestones.test.sh` only alone, under `nice -n 19`, when the host is idle.

### U4. Remove from the stack (R5, R6)

- **Files:** delete `src/milestone-supervisor/`, `src/dispatch-sandbox-agents/`; `scripts/build.py`,
  `curation.json`, `scripts/render-docs.py` (then regenerate MANIFEST.md, DEVIATIONS.md, VERIFICATION.md),
  `scripts/install.sh` (no `--hooks`, the KTD4 retirement), `src/settings-snippet.json`, `src/claude-md-snippet.md`,
  `scripts/bootstrap.sh`, `scripts/bootstrap.test.sh`, `ruff.toml` and `.lintel-baseline.json` entries for the
  deleted files.
- **Test scenarios:** bootstrap.test.sh: `--hooks` is a usage error; an install over a home whose settings carry
  the old gate entry and the old rules removes them and keeps the owner's own hooks and rules; an owner-edited
  variant is kept; the snippet still grants nothing exec-capable.

### U5. Re-point docs, router and eval (R7)

- **Files:** README.md, ARCHITECTURE.md, CONCEPTS.md, UPDATING.md, AGENTS.md, CREDITS.md,
  `src/engineering-router/SKILL.md`, `src/host-ticket-runner/SKILL.md`, `src/host-ticket-runner/htr.py` (comment),
  `eval/corpus.jsonl`, `eval/heldout.jsonl`, ROUTING-EVAL.md, the docs/solutions learning.

## Verification Contract

- skills-rnd: U3's commands.
- agent-skill-stack: `./scripts/check` at each commit (hooks installed with `./scripts/check --install`), then
  `./scripts/check --pre-push` (needs `build/`: `./scripts/sync.sh` or `python3 scripts/build.py`), which runs
  bootstrap.test.sh, check-listing.test.sh and pytest over `scripts/` and `eval/rescore_test.py`.
- Both: `grep -rn` for the two skill names over the stack shows only historical records and skills-rnd pointers.

## Definition of Done

- Both PRs open and ready, not merged; bodies say merge skills-rnd first, and that the live re-pin waits for the
  owner and for no active milestone run.
- U3 and the stack checks pass, or each failure is named in the PR body with its cause.
- No experimental or dead code left in either diff.

## Assumptions

- Claude Code reads `hooks`, `permissions` and `autoMode` from a project's `.claude/settings.local.json`.
- Running `./scripts/check` may need `LINTEL_OWNER=1` for deleting gate-registered baseline entries; if so the
  stack PR body says so.
- Document review was skipped at the caller's request for a lightweight plan; the code review covers both diffs.
