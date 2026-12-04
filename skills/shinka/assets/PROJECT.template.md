# Shinka project facts: <task name>

The facts the /shinka scripts and hook read for this booth. Copy this file to `<booth>/.shinka/PROJECT.md` and fill
every value before setup's first step. It lives in the booth, so a next wave's copy carries it, and `sweep.py` checks
it like any other file. Paths are relative to the booth (the folder that holds `.shinka/`) unless absolute.

The block is for scripts. Write what a person needs beside it, below the block: the loader and its caps, the
renderer command, the slots, the owner's standing rules for this task.

```toml
[project]
name = "my-task"                  # short name, used in receipts
wave = "w1"                       # this wave
pin = ""                          # commit of the system under test (full or short git sha)
run_root = "runs"                 # every wave's run folders live here
run_dir = "runs/w1"               # this wave's run folder (Shinka's results_dir is inside it)

[proposer]                        # read by scripts/claude_headless.py (hide, proposer-settings, max-tokens, drain)
allow_dirs = ["."]                # the only folders the proposer may Read, Grep or Glob
deny = [                          # globs inside allow_dirs it may never read
  "runs/**",                      # other programs' results and every verdict output
  "data/heldout*",
  "**/verdict_rule*.md",
  "**/VERDICT*.md",
]
deny_sibling_runs = true          # also deny every folder in run_root except run_dir
max_output_tokens = 64000         # must hold the largest EVOLVE block at the measured bytes per token
drain_file = "runs/w1/DRAIN"      # while it exists, new proposals wait
drain_max_hours = 8               # keep SHINKA_HEADLESS_TIMEOUT above this hold, in seconds
token_log = "runs/w1/proposer_tokens.jsonl"   # one line per call: prompt bytes and usage

[verdict]                         # read by scripts/rule_sha.py (verdict-first)
rules = ["runs/w1/verdict_rule.md"]
scored_markers = [                # any existing match means generation 0 has a score: no first log, no relog
  "runs/w1/**/gen_0/results/metrics.json",
]

[sweep]                           # read by scripts/sweep.py (next-wave)
stale = []                        # strings a next wave must not carry: old constants, counts, names
allow = []                        # justified hits, e.g. { needle = "w1", path = "PLAN.md", reason = "history" }
exclude = ["runs/**", "backups/**", "data/**"]   # not swept: outputs and data. Code, tests and config are.

[repin]                           # read by scripts/repin.py (repin)
derived = ["seeds/**", "task_sys_msg.md"]        # files rendered from the pin, rebuilt after it changes
steps = []                        # this project's rebuild commands with {old} and {new}; printed, never run
```

## For people

- Loader and caps:
- Margins command (prints each cap as used/limit):
- Launch command:
- Slots and pace:
- Owner rules for this task:
