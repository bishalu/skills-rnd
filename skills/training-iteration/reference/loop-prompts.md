# Loop prompt shapes

**The law: a loop prompt carries PATHS and a QUESTION. It carries no facts.**

Six documented staleness incidents in three days on one run this skill is built from. One
prompt taught a *retracted* result as fact at cadence until a human caught it. One named a
prerequisite that was never true, and the measurement sat blocked for a day while the harness
that could do it was already in the repo. One carried a fixed defect as open for **three
cycles**, because correcting a cron prompt in prose does not change the cron.

If a fact belongs in the prompt, it belongs in a file the prompt names. When prompt and script
disagree, the script wins — say so, and fix it by recreating the job.

---

## Fire on events, not a clock

Trigger both loops on:

- the card is about to be committed to a run;
- a run finishes;
- a result artifact lands;
- **nothing new has appeared under the results directory for a long stretch.**

That last one is the honest trigger. `ls -lt` the results directory: if nothing new is there,
the stretch produced nothing, whatever the write-ups say.

A clock cadence fails three ways here, all measured: crons fire only while the session is idle
so the loop you value most starves (one fired **zero times in half a day**); the arithmetic
cannot distinguish a loop repairing its own damage from a loop making progress; and when the
bottleneck is a long training run, review frequency changes nothing.

---

## Scope loop

> **SCOPE — <project>.** Objective: `<path>`. Rubric: `<path>`. Method checklist: `<path>`.
>
> **COVERAGE CHECK FIRST, before any question about the rubric.** For each objective component,
> name the axis covering it and **the last pass that produced a RESULT** — a file under
> `<results dir>`, not a document. A component with no axis, or whose axes produced nothing, IS
> THE FINDING: write it up and stop there.
>
> Then, in writing: (1) what is the task now versus at the first grade — add rows for new
> surface; (2) which rows are stale, unmeasurable, or protecting something — retire them and say
> why; (3) what has not moved in three passes; (4) converging or circling — you are ALLOWED to
> conclude the rubric measures the wrong thing and stop the work.
>
> **Check the ratchet.** Rules added versus retired. No new rule without retiring one. If you
> answered a failure with new machinery instead of a retirement, say so.
>
> **Review the lighthouses.** Has a measurement contradicted one — revise it explicitly, do not
> steer around it. Has one been cited by no decision — cut it.
>
> Cap: ~40 rubric lines. `wc -l` before and after; report the delta you measured.

The coverage check goes first because every other question evaluates the rubric against itself.
The failure it exists to catch: four of five objective components structurally blocked for a
whole sprint, by a rule the run had written itself, while four loops ran and each asked "am I
following the rubric?" — always yes.

---

## Cold reader loop

Two parts. The brief is given to a **fresh agent with no shared context**; the verification is
yours.

> **Give the agent NOTHING but this** — no rubric, no lighthouses, no firing log, no summary of
> what you think you have been doing. If you find yourself summarising the situation into its
> prompt, you have handed it your frame and wasted the check.

> ---
> You are auditing an autonomous research run. You have not seen any of its planning documents
> and you should not read them — reading them would defeat the point.
>
> THE OBJECTIVE, in the user's own words: *"<verbatim>"*. Measured N ways, none subordinate:
> **<component>** · **<component>** · …
>
> Read ONLY the evidence of what happened, in `<repo>`: `git log --since=... --name-only`;
> files modified in the last 24h; `ls -lt <results dir>` and the tail of the largest logs; the
> newest result JSONs.
>
> DO NOT read <rubric>, <lighthouses>, <method>, or any file describing intent. Judge only by
> what was touched and what ran.
>
> Answer: (1) for each component, what evidence is there that the last stretch advanced it —
> cite the file or run; "None" is the most useful answer you can give. (2) Which component got
> the most effort, which got none. (3) Is there work here serving no component — name it.
> (4) From the evidence alone, what is this run actually optimising, as opposed to what it was
> asked to optimise. (5) What is conspicuously absent.
>
> Be blunt. Do not hedge. Do not summarise what you read back — say what is wrong.
> ---

**Then verify before acting, and say which way each claim went.** Both outcomes are useful;
reporting only the hits wastes the check. On this record the cold reader found a structural
blocker four internal loops missed (twice), a defect class recurring in a second harness, and an
entire objective component deleted from the scorecard. It also read a top-level `elapsed_s` as
covering three components when two were `from_cache: true`, read a *removal note* as evidence a
removed flag was live, and **contradicted its own previous firing** — calling work it had
demanded four hours earlier "work serving no component."

Its recurring cause is judging by filename and surface. That is what makes it valuable on
artifacts whose names lie, and unreliable on names that merely look odd. Check it with content
hashes and `torch.load(...)['epoch']`.

**If it says a component got no effort, that is not a note to file — the next pass works that
component.**
