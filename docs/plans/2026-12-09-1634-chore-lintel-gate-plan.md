---
title: Lintel gate for skills-rnd - Plan
type: chore
date: 2026-12-09
artifact_contract: ce-unified-plan/v1
product_contract_source: ce-plan-bootstrap
execution: code
---

# Lintel gate for skills-rnd - Plan

## Goal Capsule

- Objective: a commit or push to skills-rnd that adds a secret, a new lint finding, a loosened baseline, a broken test suite or an unapproved change to the gate is refused before it leaves the machine, while the projects that link skills from this repo see no change at all.
- Means: lintel v0.2.2 as the `.lint-config` submodule plus agent-skill-stack's `scripts/check` gate, adapted to this repo's suites (KTD1).
- Authority: the owner's request for this work, then agent-skill-stack `main` (closest sibling), then lintel v0.2.2's `python/README.md`.
- Stop conditions: a requirement that cannot hold without touching the owner's own checkout, or a gate that would change what `scripts/link.sh` or `scripts/project-settings.py` install into a project.
- Execution profile: two stacked PRs, opened ready for review and never merged by the agent.

## Product Contract

### Summary

skills-rnd holds about 327 pytest tests and 51 `link.test.sh` checks but no gate and no CI. This adds the house gate that agent-skill-stack and repo-template already run.

### Problem Frame

Agents edit this repo unattended, and its hooks and scripts are linked into other projects. Nothing stops a secret, a regression or a weakened check from being committed and pushed, and the repo is public.

### Requirements

- R1. lintel v0.2.2 (`25579ce`) is pinned as the `.lint-config` submodule.
- R2. Findings present today are recorded only in config: Ruff per-file ignores in `ruff.toml`, ast-grep and shellcheck counts in `.lintel-baseline.json`. Both only shrink without the owner.
- R3. The commit tier checks the staged files: lintel's baseline guard, gitleaks on the staged diff, Ruff, lintel's ast-grep rules and shellcheck, and the agent guard's tests when `.claude/hooks/` changed.
- R4. The push tier checks each pushed commit the same way, runs gitleaks over the pushed commits, then the agent guard's tests, `link.test.sh` and pytest, all offline.
- R5. `run-milestones.test.sh` (about 20 minutes) stays out of the hooks; AGENTS.md says how to run it by hand.
- R6. `./scripts/check --install` writes plain pre-commit and pre-push hooks and initialises the submodule. A branch whose HEAD has no `scripts/check` stays ungated, including in linked worktrees that share the hooks.
- R7. A linked worktree without its own `.lint-config` uses the main worktree's when that is a clean checkout of the pinned commit.
- R8. A merge is judged only on its own edits (`scripts/gate/judged.py`); there is no pre-merge-commit hook, so a clean merge is judged at push.
- R9. Every refusal says what to do and links a section of AGENTS.md.
- R10. AGENTS.md is a map of at most 100 lines and carries the threat-model sentence; CLAUDE.md is exactly `@AGENTS.md`.
- R11. `.claude/settings.json` denies agent edits to gate files, and `.claude/hooks/guard_bash.py` refuses hook skipping, refuses `LINTEL_OWNER` in command text, and refuses `git commit`, `git push` and `git merge` when `LINTEL_OWNER` is set in its own environment.
- R12. The repo's own `.claude/` gate files, AGENTS.md and CLAUDE.md never reach a linked project, and `link.sh` installs exactly what it did before; `link.test.sh` proves both.

### Scope Boundaries

- No CI workflow; the gate is local hooks only.
- No changes to the skills' behaviour, to `link.sh` or to `project-settings.py`.
- The owner's own checkout is never touched; the owner runs `--install` there when they choose.
- `skills/shinka/tests` keep their current runner and are not added to the push tier.

### Outstanding Questions

- Deferred, owner's call: a commit inside an agent-sandbox worktree of this repo is refused (no lintel, read-only `.git/modules`, separate tool caches). That matches agent-skill-stack today and fails closed.
- Deferred, owner's call: skill-owned hooks (`skills/*/hooks/`) and `skills/*/project-settings.json` are not owner-gated; gating them adds friction to everyday skill work.
- Deferred: the gate is now copied in three repos; moving its repo-independent part into lintel would end hand-porting fixes.

## Planning Contract

### Key Technical Decisions

- KTD1. Copy agent-skill-stack's `scripts/check`, `scripts/gate/baseline.py`, `scripts/gate/judged.py`, their tests and the agent guard, then adapt: drop its doc-reference check and `build/` handling, swap in this repo's suites. Copying keeps one gate design across the owner's repos, so a fix in one ports to the others.
- KTD2. The push tier runs `link.test.sh` before pytest. `check_test.py` drives real pushes, so its module-scoped clone commits a failing `link.test.sh` on its `start` branch: every push from the clone stops at that suite instead of recursing into pytest, as agent-skill-stack's clone pushes stop at 'build/ is missing'.
- KTD3. guard_bash's environment check fires only for `git commit`, `git push` and `git merge`, the commands whose hooks would read the inherited approval. Its tests run the hook with `LINTEL_OWNER` removed from the environment, so an owner commit (which runs the guard tests with `LINTEL_OWNER=1`) does not flip their expectations.
- KTD4. Gate files: `scripts/check`, `scripts/gate/`, `.shellcheckrc`, plus everything lintel's baseline guard already owns (`ruff.toml`, `sgconfig.yml`, `.gitmodules`, the pin, `.claude/`).
- KTD5. Ruff `target-version` matches the oldest Python the skills' scripts run on; chosen at implementation from the syntax the code already uses.

### Assumptions

- `uvx` can fetch the pinned Ruff, ast-grep, shellcheck, pytest and duckdb once at `--install`, and gitleaks 8.30.1 downloads with its checksum; afterwards everything runs offline.
- The linked-project leak can only happen through what `link.sh` and `project-settings.py` read (`skills/<name>/` and `skills/<name>/project-settings.json`), so asserting on a linked project's tree and settings is sufficient proof.

### Sequencing

PR1 (U1) on `chore/lintel-adopt-baselines` from `main`; PR2 (U2-U4) on `chore/lintel-gate-hooks` from PR1's branch, based on it.

## Implementation Units

### U1. lintel pin and baselines

- Goal: R1, R2.
- Files: `.gitmodules`, `.lint-config`, `ruff.toml`, `sgconfig.yml`, `.lintel-baseline.json`, `scripts/gate/baseline.py`, `scripts/gate/baseline_test.py`, this plan.
- Approach: add the submodule at the tag commit; generate the Ruff ignores from `ruff check` over every tracked Python file; list extensionless shell scripts under `languageGlobs.bash`; `LINTEL_OWNER=1 baseline.py write`.
- Test scenarios: Ruff passes over every tracked Python file; `baseline.py check` over every tracked file reports nothing grown or shrunk; `shell_coverage.py` passes; `baseline_test.py` passes.
- Verification: the four commands above exit 0.

### U2. The gate script and hooks

- Goal: R3-R9.
- Dependencies: U1.
- Files: `scripts/check`, `scripts/gate/judged.py`, `scripts/check_test.py`.
- Approach: KTD1, KTD2. Suites in order: agent guard tests, `link.test.sh`, pytest (with a pinned duckdb, so `views_test.py` and the duckdb cases of `grade_test.py` run instead of skipping) over `scripts`, `skills/dispatch-sandbox-agents`, `skills/milestone-supervisor`.
- Test scenarios (`scripts/check_test.py`): a staged secret is refused; unstaged work is untouched; a linked worktree is gated; a linked worktree without lintel borrows the main one's and refuses a dirty or plain copy; a branch without `scripts/check` in a linked worktree is not gated; a gate edit needs the owner; a missing gate blocks the hook; merge cases from agent-skill-stack (clean merge of main, stale copy, forged merge, conflict resolution, renamed gate file); push cases (stale copy after a clean merge, deletion in an unrelated-root merge, oldest pushed commit as base, clean merge reaches the suites).
- Verification: `check_test.py` passes; a real commit and push of PR2 pass through the installed hooks; hook timings recorded.

### U3. Agent guard and settings

- Goal: R11.
- Files: `.claude/settings.json`, `.claude/hooks/guard_bash.py`, `.claude/hooks/test_guard_bash.py`.
- Approach: agent-skill-stack's guard plus KTD3.
- Test scenarios: existing deny and allow tables; with `LINTEL_OWNER=1` in the hook's environment, `git commit -m x`, `git push`, `git merge main`, `git -C x commit`, `bash -c 'git push'` are denied while `git status` and `git log` pass; without it the same commits pass.
- Verification: `python3 -I .claude/hooks/test_guard_bash.py` passes.

### U4. Agent map and leak proof

- Goal: R5, R10, R12.
- Files: `AGENTS.md`, `CLAUDE.md`, `README.md`, `scripts/link.test.sh`.
- Approach: AGENTS.md modelled on agent-skill-stack's; README's test section points at it. `link.test.sh` gains a section that links every manifest skill into a fresh project and applies the two skills' project settings.
- Test scenarios: the project's `.claude/` holds only `skills/` and `settings.local.json`; each link resolves to `skills/<name>` exactly; nothing in the project names `guard_bash.py`, `LINTEL_OWNER`, AGENTS.md or the repo's `.claude/settings.json`; no linked skill directory contains a `.claude/` path.
- Verification: `link.test.sh` passes with the new checks counted.

## Verification Contract

- `./scripts/check` (commit tier) and `./scripts/check --pre-push` both pass on PR2's tip.
- `nice -n 19` for every suite run.
- `bash skills/milestone-supervisor/run-milestones.test.sh` is run by hand, not by the gate.

## Definition of Done

- Both PRs open, ready for review, PR2 based on PR1, neither merged.
- PR bodies say gate files were committed with `LINTEL_OWNER=1` under the owner's approval.
- No private project names, paths, emails or account ids in new content.
- No experimental leftovers in either diff.
