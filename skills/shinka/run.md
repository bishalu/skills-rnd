# Running a search

Read when launching, watching, stopping, restarting or resuming a Shinka run, or starting the next wave from the
last one. Setup comes first ([setup.md](setup.md)); results and promotion are [verdict.md](verdict.md).

## Launch and trace

- **Trace the first children** `trace`. After launch and after every restart, follow children through every
  mechanism until each mechanism has fired at least once (three children at least), comparing what was drawn or
  decided with what was recorded: the structure kind drawn and the kind checked, the island assigned and the bars it
  raced on, the precheck stage and the score stage. A mechanism that passes its tests can still drop its input in the
  live loop. Done when each mechanism's first live use matches.

## While it runs

- **Judge a child by its two-draw mean** `two-draw`. A near-best first draw often falls on the second, and a one-set
  screen is not a draw. "The best child" means the best stored mean. Read the stored stage before quoting any score:
  a screened row sits in the same score column as a full one.
- **Watch structure as well as score** `structure-watch`. Log the components and connections each child adds and
  removes against its parent, and which structure kind it was asked for, at the moment it is asked. Flat structure
  means the seed margins (`margins`) or the structure mechanisms in [proposer.md](proposer.md) are missing. Before
  calling a shortfall chance, count where each draw went.
- **Infrastructure failures stop the evaluation, never score it** `infra`. An evaluator that meets a usage limit or
  an outage raises as soon as failures cross its threshold, not at the end of a set; the arm is scored again
  afterwards. Keep the raise from becoming a stored child: Shinka stores a raised evaluation as an incorrect child
  at 0. Rerun the failed set on a fresh serve process first; hold proposals only if that fails too. Before calling a
  failure infrastructure or the program's, rescore the child alone outside the search: one sick evaluation process
  looks like a bad program, and stopping the whole run for it loses more than the child.
- **Reuse scores, never rescore by default** `reuse`. A score whose program bytes, scorer and system version are
  unchanged carries to a restart or a new wave; record where it came from. Rescore when any of the three changed.
- **Back up** `backup`. Back up any file you change in a live search folder, and keep each wave in its own folder.
- **Temp paths** `temp-paths`. Point tests and CLIs at temp paths, never at the project's live data files.

## Stop, restart, resume

- **Restart only between stored children** `drain`. Shinka writes a child to its database after the child's last
  draw, and a resume parks every child the database lacks, scored or not. There is no graceful stop, and the task
  message and Shinka patches load only when the search process starts (after generation 0, in a runner that scores
  it first, so a patch made during generation 0 needs no restart). To stop without loss, drain: create PROJECT.md's
  `[proposer] drain_file` (`claude_headless.py` holds each new proposal while it exists), let the running
  evaluations store, then stop by pid. A held proposal counts against `SHINKA_HEADLESS_TIMEOUT`, so finish the
  drain inside it. Done when no evaluation is running and every child with metrics has its database row.
- **Stop by pid** `pid`. Stop and wait by pid, process group or lock, never by process name. A sandboxed child in its
  own session can outlive its parent's group for a few seconds.
- **Park before a resume** `resume`. Park result folders that have no metrics, so Shinka does not abort on "already
  exists". Then trace again (`trace`).

## Next wave from the last one

- **Runbook** `next-wave`. A wave usually starts as a copy of the last wave's booth. Copy this into the new wave's
  plan and tick each line:

  ```
  - [ ] copy the booth into its own folder; the old wave stays untouched
  - [ ] in the copy's .shinka/PROJECT.md: the new wave, run_dir and drain_file; old constants in [sweep] stale
  - [ ] repin if the pin moved (repin.py plan --new SHA, rebuild, repin.py check), or record that it did not
  - [ ] sweep.py --old-booth OLD: every hit (old pin, booth path, run folder, wave name, [sweep] stale) is
        changed, or justified in [sweep] allow
  - [ ] tests, probes and canaries take paths from the environment or one config file, never literals
  - [ ] setup.md, entered at: fit if the data or the evaluation cost changed; verdict-first if only the pin
        or the rule's facts changed; seed-scores if only the seeds changed. Every step from there on runs.
        Its sandbox step's canary and containment tests must print which booth they probed.
  - [ ] the full test suite, then a dry run (the launcher end to end for one generation, proposals stubbed),
        then preflight and launch
  ```

  A canary that probes the old booth fails or passes for the wrong reason, and a stale path looks like a breach.
  Done when every line is ticked with its evidence and `.shinka/sweep.json` says clean.
- **Re-pin the environment** `repin`. A new pin invalidates what was built or rendered from the old one.
  `repin.py plan --new SHA` lists it: PROJECT.md's `[repin] derived` files, the verdict rules, and the project's own
  `[repin] steps` (printed, never run). Rebuild the environment from the pin (for example `git archive` of the
  pinned commit and the venv's `.pth` pointing at it), re-head the seeds onto it (re-apply each seed's program to the
  new pin's code), and re-render anything the booth renders from the system, such as tuning briefs. The rule, the
  margins and the task message are rebuilt by setup.md's own steps (`verdict-first`, `margins`, `task-msg`), entered
  at `verdict-first` or earlier. A logged rule whose sha is unchanged and whose text names no pin holds at the new
  pin without a relog; one that names the old pin needs a relog before generation 0, or a new rule. Done when
  `repin.py check` passes.
