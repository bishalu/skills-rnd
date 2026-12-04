---
name: shinka
description: Rules for setting up, launching, judging and promoting a ShinkaEvolve (LLM evolutionary program search) task in any project. Use before writing a Shinka task's initial program, evaluator, proposer message or run config, before launching, restarting or resuming a Shinka run or starting its next wave, when reading a Shinka run's results, or when deciding whether a searched program is promoted.
hooks:
  PreToolUse:
    - matcher: "Edit|Write|MultiEdit|NotebookEdit|Bash"
      hooks:
        - type: command
          command: 'python3 "$CLAUDE_PROJECT_DIR/.claude/skills/shinka/hooks/guard.py"'
---

# ShinkaEvolve: set up, run, judge, promote

The rules a Shinka task follows, whatever it evolves. Each was paid for by a lost run or a false winner. Every rule
has an id in backticks (`hide`, `drain`): cite rules by id, in code comments and plans too, never by step number.
A rule's recorded cases are in [evidence.md](evidence.md) under its id; read it when a rule's reason is in doubt or
before changing a rule. When a measurement on your own task disagrees with a rule, the measurement is a finding:
record it in evidence.md under the rule's id and change the rule where it lives.

## Where to start

- A new task: [setup.md](setup.md), the ordered setup steps.
- A next wave copied from the last one, whatever changed: [run.md](run.md), `next-wave`, which sends you into
  setup.md at the right step.
- Launching, watching, stopping, restarting or resuming a run: [run.md](run.md).
- A run's results, its finalists, its verdict or a promotion: [verdict.md](verdict.md).
- Reference, opened from the step that needs it: [proposer.md](proposer.md) (proposer message, seeds, search
  shape, proposer settings), [fitness.md](fitness.md) (evaluator, racing, noise, gates),
  [sandbox.md](sandbox.md) (the candidate's jail and its tests).

## Tools: run them, don't read them

Each script reads the booth's `.shinka/PROJECT.md` (setup's `project` step makes it from
[assets/PROJECT.template.md](assets/PROJECT.template.md)), prints JSON, explains a failure on stderr, exits non-zero
when its check fails, and has `--help`. Paths are relative to this skill's folder, which `link.sh` puts at `<project>/.claude/skills/shinka/`.

- `scripts/claude_headless.py`: the proposer's model provider; set
  `SHINKA_HEADLESS_COMMAND="python3 $PWD/.claude/skills/shinka/scripts/claude_headless.py"`, exported from the project root (`hide`,
  `proposer-settings`, `max-tokens`, `drain`). Use it rather than a project copy.
- `scripts/rule_sha.py log|verify|relog`: the verdict rule's sha (`verdict-first`, `rule-parity`).
- `scripts/sweep.py --old-booth OLD`: the last wave's names in a copied booth (`next-wave`).
- `scripts/repin.py plan --new SHA`, then `repin.py check`: what a new pin invalidates (`repin`).
- `hooks/guard.py`: invoking this skill registers it for the rest of the session. It denies edits to a logged
  verdict rule, including shell writes (`verdict-first`).

The scripts' own tests: `python3 -m unittest discover -s .claude/skills/shinka/tests` (from the project root). Scenario evals for the
skill are in [evals/evals.json](evals/evals.json).

Words used throughout:

- A program's **structure** is its components (nodes, stages, functions, prompts) and the connections between them
  (hand-offs, calls, data flow).
- The **loader** is the code that builds and validates a candidate for the system that will run it; its caps and
  refusals are the ones a child must pass.
- A **booth** is the folder a wave runs from: evaluator, seeds, wrapper, tests and run folders. Each wave has its own.
- The **pin** is the commit of the system under test that the evaluator runs.
- The **headless wrapper** is the script Shinka calls as its model provider; it runs `claude -p` with the read
  limits (`hide`), the model clamp and the drain hold.
- The **plan** is the wave's PLAN.md: its checklists, owner decisions, logged shas and log.
- A **canary** is a probe that tries something that must fail (a jail escape, a hidden read) and shows it failing.

## Gotchas

Facts about Shinka and these runs that cost a run before anyone knew them. Each holds in every phase.

- A screened score sits in the same column as a full one. Read the stored stage before quoting any score
  (`two-draw`).
- Shinka stores an evaluation that raised as an incorrect child at 0 (`infra`).
- Shinka's own resample asks again with no word of the error (`precheck`).
- There is no graceful stop, and a resume parks every child the database lacks, scored or not (`drain`).
- The task message and Shinka patches load only when the search process starts (`drain`).
- A bare `Read` allow grants every path on the machine (`hide`).
- `run_shinka_eval` imports the candidate into the evaluator's own process, beside the labels (`score-outside`).
- Shinka 0.0.7's defaults call an embedding API, turn text feedback off, run meta recommendations and a cost bandit;
  a headless provider drops `max_tokens` (`settings`).
- A seed near a cap hands that cap to every child: refused children and flat structure, from one cause (`margins`).
- A gate the seeds already fail scores generation 0 at zero and gives the search nothing to climb (`gates`,
  `seed-scores`).
- Jail limits sized for last wave's data fail at setup and look like infrastructure (`jail-limits`).
- A booth copied from the last wave carries its paths, pins and constants into tests and canaries, so a canary can
  pass or fail on the wrong booth (`next-wave`).
- A changed ask list takes effect only where the evaluator reads it, which may be a different file from the one
  you filtered. Count the first scored set file's asks against the change before trusting a launch (`list-trace`).
- A runner that builds child environments from an allow-list drops a new wave switch without a word. Print the
  environment of every step (fitness, gen 0, held-out) before launch (`env-allowlist`).
- Code moved out of the EVOLVE block by AST segments loses its decorators (a def's segment starts at `def`).
  Compare the rebuilt seed's graph with the original's before seeding it (`fixed-code`).
