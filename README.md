# skills-rnd

Experimental research-and-development skills for Claude Code. They are drafts: rules distilled from a few projects,
not tested across many, and they change without notice. Nothing here loads by default. Each project opts in to the
skills it wants with `scripts/link.sh`, one symlink per skill.

These skills are not part of [agent-skill-stack](https://github.com/bishalu/agent-skill-stack) and are not installed
by it.

Claude Code loads every skill under `~/.claude/skills` in every session, and each one costs part of the skill-listing
budget whether or not the session needs it. The skills here are domain-specific (job applications, ML training,
parameter and program search, front-end polish, unattended sandboxed agents), so they stay out of the global folder. A project opts in with a
symlink at `<project>/.claude/skills/<name>`, which Claude Code picks up as a project skill.

## Skills

| Name | What it covers |
|---|---|
| `training-iteration` | Rubric loop for ML training and evaluation work |
| `genetic-search` | Genetic algorithms, genetic programming, CMA-ES, MAP-Elites, PBT |
| `optuna-search` | Setting up, running and judging an Optuna study |
| `shinka` | ShinkaEvolve program search: setup, runs, verdicts, promotion |
| `search-router` | Picks the search method and defines the promotion gate |
| `frontend-iteration` | Screenshot-graded polish loop for one UI element |
| `milestone-supervisor` | Supervises a spec's numbered milestones built unattended in agent-sandbox runs |
| `dispatch-sandbox-agents` | Dispatches one-off jobs and tickets to agent-sandbox runs; ships the CE gate hook |

`manifest.json` is the source of truth; `scripts/link.sh list` prints it.

## Opting a project in and out

```bash
# from anywhere: link into a project
scripts/link.sh link shinka search-router optuna-search --project ~/code/myproject

# or from inside the project (DIR defaults to the current directory)
cd ~/code/myproject
/path/to/skills-rnd/scripts/link.sh link training-iteration

# opt out
/path/to/skills-rnd/scripts/link.sh unlink training-iteration

# what is available, and what this project links
/path/to/skills-rnd/scripts/link.sh list
```

What `link` does, per skill:

1. Refuses unless the directory is inside a git work tree.
2. Adds `/.claude/skills/<name>` to the repository's `info/exclude` (found with
   `git rev-parse --git-path info/exclude`, so it works in worktrees too), once. This file is local to your clone and
   never committed, so the opt-in does not leak into the project's history or onto teammates.
3. Creates `<top>/.claude/skills/<name>` as a symlink to this repo's `skills/<name>`.
4. Confirms with `git check-ignore` that git ignores the link. If it does not (for example a `.gitignore` negation),
   it removes the link and exits non-zero.

Re-linking is a no-op. An existing real file or directory at the link path is never overwritten, and a symlink that
points somewhere else is left alone until you `unlink` it. `unlink` removes only symlinks; it drops the exclude line
unless another worktree of the same repository still links that skill.

Edits made through a link change this repo, since the link points here. Commit them here.

### Worktrees

The link itself is never committed, so it does not travel with the branch. **Each new worktree of an opted-in project
needs `link.sh link` run again** inside it. The exclude line is shared by all worktrees of a repository, so a second
worktree's link is ignored immediately.

### Tests

```bash
scripts/link.test.sh
uv run --with pytest --with duckdb pytest -q scripts skills/dispatch-sandbox-agents skills/milestone-supervisor
bash skills/milestone-supervisor/run-milestones.test.sh   # the driver, about 20 minutes; run it alone
```

The first two also run in the pre-push hook. `./scripts/check --install` sets up the commit and push gate; see
[AGENTS.md](AGENTS.md) for what it checks.

Runs `link.sh` against throwaway repositories under `$TMPDIR` (default `/tmp`) with a fake `$HOME`: a plain repo, a
`git worktree`, refusal outside a git tree, refusal over a real directory and over a foreign symlink, an un-ignorable
path, idempotent re-link, unlink, and a clean `git status --porcelain` after linking.

## Hooks and permission rules

Some skills need more than a link: `dispatch-sandbox-agents` ships `sandbox_ce_gate.py`, a `PreToolUse` hook on Bash
that refuses sandbox launches and landings that skip the Compound Engineering lifecycle, and `milestone-supervisor`
needs permission rules and an auto-mode line so its driver can launch unattended runs. A hook that refuses
commands never arrives with a link, so this is a second, explicit step per project:

```bash
cd ~/code/myproject
/path/to/skills-rnd/scripts/link.sh link milestone-supervisor dispatch-sandbox-agents
/path/to/skills-rnd/scripts/project-settings.py apply dispatch-sandbox-agents milestone-supervisor --dry-run
/path/to/skills-rnd/scripts/project-settings.py apply dispatch-sandbox-agents milestone-supervisor

# opt out: settings first, then the links
/path/to/skills-rnd/scripts/project-settings.py remove dispatch-sandbox-agents milestone-supervisor
/path/to/skills-rnd/scripts/link.sh unlink milestone-supervisor dispatch-sandbox-agents
```

`apply` merges each skill's `project-settings.json` into the project's `.claude/settings.local.json`, which Claude
Code reads for that project and git never sees (it adds the path to `info/exclude`, like a link, and refuses when
git would not ignore it). Lists are unioned, a hook joins the existing matcher beside the owner's own hooks, a rerun
changes nothing, and `--dry-run` prints the diff. It refuses a skill that is not linked. The paths it writes name the skill in this checkout,
not the link: the link sits in the project's tree, where a merged branch can replace it, and the gate and the allowed
driver must not run what a branch brought in. A hook command whose script is missing would make Claude Code refuse every Bash call, so the
gate's command checks for its file first: with the file gone (this checkout on a branch without the skill) it refuses
only commands that name `agent-sandbox`, and says why. `link.sh unlink` refuses while the settings still name the
skill. `remove` takes back only what `apply` added (recorded in the worktree's git dir), so rules the owner
already had stay. Like links, the settings are per worktree.

The gate's in-sandbox half, `hooks/ce_lifecycle_guard.py`, is seeded into each sandbox's own Claude home from
agent-sandbox's templates, not registered here; see `skills/dispatch-sandbox-agents/SKILL.md`.

Two rules from the milestone supervisor hold in any project that links it: agents and subagents it launches run on
Opus at most, and no host `/login` runs while a milestone sandbox does (it revokes the token the agent inside holds).

These two skills came from [agent-skill-stack](https://github.com/bishalu/agent-skill-stack), where their history up
to the move stays.

## Manifest format

```json
{
  "version": 1,
  "skills": [
    { "name": "shinka", "tier": "rnd", "path": "skills/shinka", "summary": "One neutral line." }
  ],
  "sources": [
    { "name": "sssf", "tier": "rnd", "external": true, "path": "~/sssf/.claude/skills/sssf",
      "note": "lives in its own repo; link on request" }
  ]
}
```

- `skills`: skills that live in this repo. `name` is the link name and the folder under `skills/`; `path` is relative
  to the repo root.
- `sources`: skills that live elsewhere and can be linked the same way. `path` may start with `~`, which `link.sh`
  expands to `$HOME`. `link.sh` refuses to link a source whose path does not exist.
- `tier` is `rnd` for everything here.

## External source: sssf

`sssf` is not stored in this repo. It lives in its own repository,
[super-simple-software-factory](https://github.com/bishalu/super-simple-software-factory), and the manifest expects a
clone at `~/sssf`. Link it like any other name (`link.sh link sssf`) only in projects that need it; edit its `path`
in `manifest.json` if your clone lives elsewhere.

## Layout

```
skills/<name>/      the skills, one folder each
manifest.json       names, paths and one-line summaries
scripts/link.sh     link, unlink, list
scripts/link.test.sh
scripts/project-settings.py        a linked skill's hooks and rules, per project
scripts/project-settings_test.py
scripts/check                      the commit and push gate (AGENTS.md)
scripts/gate/                      what the gate judges: baselines, merges
```

## License

MIT, see [LICENSE](LICENSE). Third-party sources and credits are listed in [NOTICE.md](NOTICE.md).
