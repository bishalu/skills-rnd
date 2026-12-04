# skills-rnd

Experimental research-and-development skills for Claude Code. They are drafts: rules distilled from a few projects,
not tested across many, and they change without notice. Nothing here loads by default. Each project opts in to the
skills it wants with `scripts/link.sh`, one symlink per skill.

These skills are not part of [agent-skill-stack](https://github.com/bishalu/agent-skill-stack) and are not installed
by it.

Claude Code loads every skill under `~/.claude/skills` in every session, and each one costs part of the skill-listing
budget whether or not the session needs it. The skills here are domain-specific (job applications, ML training,
parameter and program search, front-end polish), so they stay out of the global folder. A project opts in with a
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
```

Runs `link.sh` against throwaway repositories under `$TMPDIR` (default `/tmp`) with a fake `$HOME`: a plain repo, a
`git worktree`, refusal outside a git tree, refusal over a real directory and over a foreign symlink, an un-ignorable
path, idempotent re-link, unlink, and a clean `git status --porcelain` after linking.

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
```

## License

MIT, see [LICENSE](LICENSE). Third-party sources and credits are listed in [NOTICE.md](NOTICE.md).
