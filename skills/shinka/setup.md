# Setup, in order

Read before a new Shinka task's first generation 0, and before a wave that changes the evaluator, the data or the
system pin. A next wave copied from the last one starts in [run.md](run.md), `next-wave`, which says where to enter this list.

Copy this checklist into the wave's plan and tick each step with its evidence (a number, a file, a test name). A step
is done when its check holds, not when its work is written.

```
- [ ] project      .shinka/PROJECT.md filled; claude_headless.py --check prints it
- [ ] fit          four numbers, generation count fits the time
- [ ] verdict-first  rule_sha.py verify passes, logged before generation 0
- [ ] hide         probe denied inside and outside the task folder, evaluator readable
- [ ] sandbox      containment test asserts what it reached; jail limits cover the data
- [ ] seed-scores  spread measured; every seed scores above zero
- [ ] incumbent-score  incumbent's verdict numbers recorded
- [ ] margins      each seed's margin under each cap is a number
- [ ] task-msg     size and order checked
- [ ] settings     wrapper forwards model, effort and max_tokens; Shinka overrides set
- [ ] precheck     refused-then-passing loop test passes
- [ ] preflight    seed score printed through the launcher's exact command
```

1. **Project facts** `project`. Copy [assets/PROJECT.template.md](assets/PROJECT.template.md) to
   `<booth>/.shinka/PROJECT.md` and fill every value: the pin, the run folder, the proposer's allowed and denied
   reads, the drain file, the verdict rules, the files rendered from the pin. Every script and the hook read it, so a
   fact lives here once. Done when `python3 <project>/.claude/skills/shinka/scripts/claude_headless.py --check`, run from
   the booth, prints the project line with its rule counts.
2. **Fit test** `fit`. Shinka earns its cost only when all four hold:
   1. the search target is code with structure, not 1-3 scalars (those go to a grid or `ce-optimize`;
      `search-router` picks between grid, Optuna, a genetic method and Shinka);
   2. one evaluation runs in seconds to minutes on cached data. Measure it as model calls per evaluation, times
      seconds per call, over the concurrent calls the machine allows;
   3. the held-out set is large enough that a winning margin clears the measured noise;
   4. the headroom is measured at the stage being searched, not assumed.

   Done when each of the four is answered with a number, and the generation count fits the time at the measured pace.
   Condition 3 stays provisional until `seed-scores` measures the spread; check it again there.
3. **Verdict first** `verdict-first`. Write the promotion rule and its held-out sets before any held-out score exists
   ([verdict.md](verdict.md)). Log it with `rule_sha.py log RULE`, which writes the sha256 and mtime to
   `RULE.sha.json` and refuses once generation 0 has a score. From then on it never changes: the hook denies edits
   to it. A restart that changes a fact the rule names (the pin, the data) starts the run over with a new rule,
   logged before its own generation 0 (`repin` lists what else a new pin rebuilds). Evidence found before any
   generation-0 score may invalidate the rule: then `rule_sha.py relog RULE --from NEW --reason "..."` archives the
   old rule beside the new one and records why. Done when `rule_sha.py verify` passes ahead of generation 0.
4. **Hide list** `hide`. The proposer can read the evaluator, never the held-out data, its builders, the verdict code
   or outputs, or other runs' folders. Enforce it in the headless wrapper, never as a prompt sentence:
   `scripts/claude_headless.py` allows reads only under PROJECT.md's `[proposer] allow_dirs` and denies its `deny`
   globs and, with `deny_sibling_runs`, every other wave's run folder. A bare `Read` allow grants every path on the
   machine, so a deny list of task paths alone misses copies elsewhere. Done when a probe through the wrapper is
   denied a read of one held-out file inside the task folder and one outside it, and can still read the
   evaluator.
5. **Sandbox** `sandbox`. The candidate runs where it cannot reach files, network or labels, and the trusted process
   computes every score from the data the candidate returns ([sandbox.md](sandbox.md)). Done when a containment test
   tries to cross the boundary and asserts what it reached, and each jail limit is checked against the data the
   jail is given this wave (`jail-limits`).
6. **Noise and seed floor** `seed-scores`. Score each seed at least twice through the real evaluator, and the held-out
   panels twice ([fitness.md](fitness.md), `noise-first`). Every margin in the fitness and the verdict comes from
   this spread. Every seed must score above zero on the search fitness: a seed that a gate scores at zero leaves the
   search nothing to climb (`gates`). Done when the spread is a number in the plan and no seed scores zero.
7. **Incumbent on the verdict** `incumbent-score`. Score the incumbent under the verdict rule before the search
   ([verdict.md](verdict.md), `incumbent-first`). If it already fails the bar, the wave's question changes before
   any proposal is spent. Done when the incumbent's verdict numbers are in the plan.
8. **Seed margins** `margins`. Measure each seed against every cap the loader enforces, with the loader's own
   renderer. A seed near a cap hands that cap to every child, and a structural change spends several caps at once
   (a new component usually needs words where it is routed to, and a new connection). Seeds at their caps produce
   refused children and flat structure, from one cause. Leave headroom, raise a cap the system can afford, or show
   every margin in the prompt ([proposer.md](proposer.md), `show-margins`). Done when each seed's margin under each
   cap is a number.
9. **Task message** `task-msg`. Write it to [proposer.md](proposer.md), `lean-context` and `msg-budget`: 8 KB or
   less, costliest rules first, output format last, each checked rule one line plus its refusal text. Done when its
   size and section order are checked by a measurement, not by eye.
10. **Proposer and Shinka settings** `settings`. Set them from [proposer.md](proposer.md), `proposer-settings`,
    `max-tokens` and `shinka-defaults`. Point `SHINKA_HEADLESS_COMMAND` at `scripts/claude_headless.py` with
    an absolute path (Shinka never expands `~`), such as `$PWD/.claude/skills/shinka/...`
    exported from the project root; it clamps the model, forwards the effort and sets the
    output limit from `[proposer] max_output_tokens`. Export `SHINKA_HEADLESS_TIMEOUT` (seconds, default 1200) above
    the drain hold, or Shinka kills a held call as a failed query; `--check` warns when it is not. Done when one call
    through the wrapper shows the model, the effort and the output limit it actually ran with.
11. **Precheck** `precheck`. Before a child is scored, run the evaluator's own load-time refusals on it, in the
    evaluator's order: parse and screen, integrity, the sandboxed build, the loader's validator, the cap checks.
    Propose a refused child again from the same parent, with the refusal text in the prompt, at most twice, then
    score it as before. Shinka's own resample asks again with no word of the error.
    - The re-proposal keeps everything else the first draw set (its structure kind, or its absence).
    - A parse refusal carries the parser's own message and line.
    - An exception the candidate's own code raises while it builds is a refusal. Only the harness's own failures
      (the jail, a timeout) count as infrastructure, and those let the child through.
    - The evaluator still decides every score.

    Done when a test feeds one refused and then one passing child through the loop, and the second prompt carries
    the refusal.
12. **Preflight through the launcher** `preflight`. Score the seed through the exact evaluator command Shinka will
    run (same interpreter, cwd, environment, user bus). Done when the seed's score is printed before the first
    proposal is spent.

Then launch, and follow [run.md](run.md) from `trace`.
