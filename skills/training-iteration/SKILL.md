---
name: training-iteration
description: Drive a model, benchmark, or measurement programme upward against a scored rubric — for ML training and evaluation work where runs cost hours, the card is serial, and the instrument can be silently wrong. Use for training campaigns, checkpoint selection, benchmark harnesses, retrieval and ranking, distillation, geometry and duration sweeps, cost and latency passes, and any "is this actually better" question whose answer must not be a commit message. Starts two standing loops — an internal scope loop and an external cold-reader loop with fresh context — and enforces a measured cap on its own bookkeeping. For front-end polish that fits one sitting use frontend-iteration; for broad design work with many visual axes use graded-iteration. This one assumes the thing being graded is a number produced by a harness you also wrote, and that the harness is the most likely thing to be wrong.
---

# Training Iteration

A rubric, measured, with the assumption that **your instrument is wrong before your model is**.

This is `graded-iteration` rewritten against the record of long autonomous ML runs: multi-day
sprints with a defect register, several review loops, and a user who caught the largest errors
that every loop missed. Everything below that looks like a rule is a scar. The examples are
illustrative composites of those incidents; the shapes are real, the specific numbers are not.

## The loop

1. **Name the axes**, each with its ground truth. An axis that cannot name what it is scored
   against measures agreement, not quality.
2. **Grade A–F before touching anything.** Nothing below B on a first pass means the rubric
   is protecting something.
3. **Fix the lowest.** One change per measurement.
4. **Re-measure everything**, not just what you touched.
5. **Repeat until nothing is below B**, then stop and say so with the table.

That part is unchanged and it works. What follows is what the record says you must add,
and what you must cut.

---

# The seven laws

Each one is a defect that happened more than once. They are ordered by what they cost.

## 1 · Hold constant everything that is not the variable

**The single most expensive error on record.** A retrieval benchmark swept chunk length
across several harnesses. Every one of them let the *amount of input evidence* scale with the
chunk: one truncated the query to a single chunk, one emitted a fixed two views at any length,
others cropped or padded to the target. So "short chunks score 50 against long chunks' 80"
measured **how much input the query got**, not chunk geometry. The curve steered a sprint and
a multi-hour training run, and review loops read it daily. **The user caught it, from first
principles, in one sentence.**

Corrected — evidence held constant, chunks aggregated — the ordering **inverted**: short
chunks won by several points on the same weights.

> Before any comparison, write down the one thing that differs and the list of things that
> must not. Then check the harness enforces the list. **A comparison that varies two things
> measures neither.**

The general form: when a configuration knob changes, something else usually changes with it
for free. Find that thing. It is the confound.

## 2 · Never claim a state change — read it back

Three instances in one session, all the same shape: prose asserting a state the file does not
carry.

| claim | reality |
|---|---|
| "this entry is 40 lines" | six of six overshot, by about a third |
| "zeros are filtered from the selection mean" | the filter postdated the run by minutes |
| "LAST_VALUE updated" | the edit was never made; the halt rule kept firing |

Each was written in good faith and none was checked. **A control measured by the thing it
controls is not a control.** After any edit that matters, read the value back out of the
file — `wc -l`, re-run the script, `torch.load(...)['epoch']` — and report the number you
read, not the number you intended.

This extends to stop rules. A halt condition that you narrate each cycle while continuing to
work is not a halt condition. Give it a clearing condition that something other than your own
prose can satisfy.

## 3 · An artifact carries what it needs to be re-read, or it is not a result

Five instances. An FP rate quoted without its threshold, its recall, and its channel. The same
rate without its catalog size — then used to overrule a reviewer, when it held only at the
small catalog. A benchmark stamping a hardcoded protocol label that contradicted its own
manifests. A pooled false-positive rate whose three negative sources differed by **7×** in difficulty, with
the composition never reported. A `durations` field stamped into every artifact by a flag that
was passed to nothing.

> Every number ships its denominator, its threshold, its geometry, and the composition of
> whatever was pooled. **If a later reader must reconstruct the conditions from a directory
> name, the artifact is broken.**

## 4 · Two numbers from different harnesses are not comparable — prove it or do not compare

A teacher read `0.00` on one slice and a student read `0.55`, and the obvious conclusion —
distillation fixed the hole — was wrong: different evaluation paths. The proof was in the same
file, where **one model at one setting read 0.59 under one harness and 0.86 under another**,
a 0.27 gap.

Before comparing, name the harness for both numbers. If they differ, either run one model
through the other's harness or do not make the claim. A cross-harness comparison is the
easiest wrong result to publish because both numbers are individually correct.

## 5 · Fix the class, not the instance

A hardcoded segment-length constant blocked a teacher precompute. It was fixed. Weeks later
the same constant blocked the *student* precompute — the sibling script — and was fixed again.
A grep then found it in **nine scripts, seven with no override at all.**

> When you fix a defect, immediately `grep` for its shape across the repo and report the
> count. Fixing the instance in front of you and moving on is how a class survives for a
> sprint, discovered one blocker at a time.

## 6 · Check for saturation before believing a delta

A headline result rested on a small gallery where **8 of 11 conditions read exactly 1.0000
in both arms**. The comparison could only move on three conditions. Re-run against a larger,
de-saturated gallery, the effect **doubled** — it had been suppressed, not inflated, but either
direction is a wrong answer.

> If a metric is at its ceiling or its floor in both arms, it is not measuring. Report the
> count of saturated cells alongside any aggregate. A mean over saturated cells hides
> everything.

## 7 · A search proves things about strings; an absence proves nothing about behaviour

Two shapes, both recurring.

**Concluding absence from an incomplete search — 5+ instances**, including three in a single day.
The sharpest: a grep for a flag returned no invocation, so a whole programme stage was declared
blocked. **The code passed it as a default value**, so it never appeared as a flag.

> `grep -rn` from the repo root or do not make the claim — and when the claim is *"this never
> ran"*, check the code path, not the string.

**An absence rendered as a number — 3 occurrences in 2 days.** `default=0.0` produced
`recall = 0.0000` for a target the threshold grid never reached; the same defect then appeared
in a second harness and was stamped `ok: true`; then a skipped callback printed a recall of
`0.0000` **fifteen times** and was read as a measurement.

> Standing check: grep the measurement path for `default=0`, `or 0`, `fillna(0)`, `except: pass`,
> and for any metric initialised to zero that a skipped branch can leave in place. **A zero that
> means "not computed" and a zero that means "nothing retrieved" must not share a printer.**

## 8 · The ratchet: no new rule without retiring one

Fifteen standing rules accumulated over sixty-odd firings; exactly one was ever retired. Rules
are cheap to add after a failure and nobody audits the total, so the apparatus outgrows the
work.

> Answering a failure with new machinery is the default and usually wrong. Prefer applying an
> existing discipline to a new surface. **If you add a rule, name the one you retired.** If you
> cannot retire one, say plainly that the ratchet is running.

---

# Two loops, fired by events — not by a clock

`graded-iteration` starts four standing cron loops on a cadence table. **Drop the table.** The
measured outcome of running five clock-fired loops for four days:

- **The internal loops did not catch the two largest errors.** The user did, both times.
- **Crons fire only while the session is idle, so the loop you value most starves.** One loop
  fired **zero times in half a day** at an 8-hour cadence, crowded out by the shorter ones. A
  cadence table is a request, not a schedule.
- **A loop that repairs defects it introduced scores as productive.** Three of one day's five
  instrument failures were self-inflicted, each made while fixing the previous one. The
  tighten-on-recent-fixes rule cannot tell repair from progress, and had to be overridden by
  hand.
- **The cadence governor duplicated its own job**, ran two copies at one cadence, and exempted
  itself from its own doubling rule.
- **Every consequential cadence decision was an override of the arithmetic**, at six separate
  firings. The rule never once produced the right answer unaided.
- **Cadence is the wrong lever when the bottleneck is a GPU.** A 12-hour training run does not
  care how often review fires.

So: **two loops, triggered by events.**

> **Fire when: the card is about to be committed · a run finishes · a result artifact lands ·
> nothing new has appeared under the results directory for a long stretch.**
>
> That last trigger is the honest one. `ls -lt` over the results directory: if nothing new is
> there, the stretch produced nothing, whatever the write-ups say.

### Loop prompts carry paths and a question. They carry NO FACTS.

This is the single highest-cost lesson about loops. A loop prompt is a static string; the work
moves. **Six documented staleness incidents in three days**, and one of them actively taught a
retracted result as fact at cadence until a human caught it. Another named a prerequisite that
was never true, and the measurement was treated as blocked for a day while the harness that
could do it sat in the repo. Another carried a fixed defect as open for **three cycles**,
because correcting a cron prompt in prose does not change the cron.

If a fact belongs in the prompt, it belongs in a file the prompt names. When prompt and script
disagree, **the script wins** — say so, and fix the prompt by recreating the job.

### Loop 1 · Scope — internal

- **Coverage first, before anything else.** For each objective component, name the axis and
  **the last pass that produced a result** — a file under the results directory, not a
  document. A component whose axes were worked but produced nothing is the finding; write it
  up and stop there.
- What is the task now versus at the first grade? New surface gets rows.
- Which rows are stale, unmeasurable, or protecting something? Retire them, say why.
- What has not moved in three passes?
- **Converging or circling?** You are allowed to conclude the rubric is measuring the wrong
  thing and stop the work.

### Loop 2 · Cold reader — external, and not optional

**Spawn an agent with no shared context.** On this record it is the highest-yield component of
the whole system, and `graded-iteration` treats it as an optional device. It found a structural
blocker four internal loops had missed, twice; found a defect class in a second harness; and
found an entire objective component quietly deleted from the scorecard.

Give it the objective and the raw evidence — git log, mtimes, what ran, result files — and
forbid it from reading anything describing intent. A reviewer who shares your context shares
your blind spot.

**Then verify every claim before acting, and report which way each went.** The same reader also:

- read a top-level `elapsed_s` as covering three components when two were `from_cache: true`,
  turning a 3-hour job into a claimed 23-minute one;
- read a *removal note* in a docstring as evidence the removed flag was still live;
- **contradicted its own previous firing**, calling work it had demanded four hours earlier
  "work serving no component".

Reporting only its hits wastes the check. It judges by filename and surface — exactly what makes
it good on artifacts whose names lie and unreliable on names that merely look odd. Check it with
content hashes and `torch.load(...)['epoch']`.

### The cap, measured

**~40 lines per firing into the rubric, and MEASURE the delta** — `wc -l` before and after,
report the number you read. A self-assessed cap overshot by 37% across six consecutive entries.

**Keep the rubric a table.** Firing narrative goes to a dated log the loops never re-read. One
rubric reached thousands of lines against about a hundred result files, and independent outside
audits called the run "the apparatus, not the model." Volume, not frequency, was the binding
constraint — the cap cut per-firing prose several-fold while result output stayed flat.

---

# The pre-card gate

**Nothing gets the GPU until these print.** Each line is an incident.

1. **`GPU_VERDICT: FREE`, from one authoritative script** that knows this host's measured idle
   floor. Never re-derive a threshold — every script that did got it wrong. One hand-picked
   "busy" threshold sat below the host's real idle memory floor and silently killed a large
   queued job; its predecessor read FREE with a job resident. Some drivers and virtualised hosts
   report the compute-app list *intermittently* empty — **a check that is right most of the time
   trains you to believe it.** If the script says treat as busy, treat as busy.
2. **Is there a serving-side lever that answers this without training?** Ask before every
   commitment. One project's best result came from changing how queries were aggregated at
   serve time: **several points on existing weights, no retraining** — which made a long
   training run largely beside the point.
3. **Smoke output read line by line as a measurement, not an exit code.** A smoke printed a
   metric of `0.0000`; the run launched a minute later; six epochs on, one third of the selection
   metric had been a constant the whole time. **Confirm every metric the run will SELECT on has
   moved off its initialiser.**
4. **The instrument reports its own size.** Gallery windows per item, negative-pool n,
   threshold-grid coverage against the actual score distribution. One grid topped out at 0.70
   while **every negative item scored above it**, so nine thresholds returned one outcome
   and it was read as a recall figure.
5. **Timing from two points above the fixed setup cost.** Estimates by argument failed six times
   on one row, once by 100×: a 3-step smoke projected days; at 200 steps the same job projected
   about an hour. **A sample smaller than the setup cost measures the setup cost.**
6. **The degenerate case is correct.** An aggregating scorer given one window per query must
   return *exactly* the per-window number. If it does not, every downstream number is
   decoration. Unit-test the scoring rule against hand-built cases first — ten minutes bought
   trust in every later result, including one case where the naive rule is wrong on all
   three windows and the voter is right.

# Provenance is a contract enforced at the writer

Seven provenance failures in two days. Two teacher caches from different models sat one step
from being merged into a long run — *nothing would have errored, training would have
completed, the result would have been meaningless.* Two vector indexes became permanently
unusable because the checkpoint that built them was gone, which blocked the catalog-size arm of
every retrieval experiment.

> Every derived artifact stamps the **content hash of what produced it**, plus geometry,
> denominator and exclusions — and the consumer **refuses on mismatch**. That refusal is the
> only guard in this record that was built before its incident recurred.

# Other ML-specific rules

**Names are not epochs.** Three checkpoint filenames were one hardlinked file. Read
`torch.load(...)['epoch']`; prefer content hashes to role labels.

**A training callback is not a benchmark.** One callback read 1.00 where deployment read 0.15.
Selection metrics living only in the training loop select on a quantity nobody ships.

**Selection must be able to see the objective.** If the objective has five components and the
trainer selects on one, the other four cannot influence anything, however carefully they are
measured afterwards. Check the trainer that produces the **shipped** artifact, not the one where
the machinery was written. One selector ran `argmax` over a positives-only manifest — and had
chosen every checkpoint the project ever shipped — while the stated objective was a
false-positive ceiling.

**Tolerances come from measured variance.** A no-regression gate used 0.005 on a metric whose
median epoch-to-epoch move was over 30× larger. It rejected the best epoch of a run for a drop
well inside the metric's own noise.

**Anchor to a floor.** A random-init control of the same architecture already agreed with the
teacher at 0.02; the trained student read 0.045. Without the floor, "0.045" reads as either
success or failure depending on mood.

**Kill on flat convergence, not on a budget** — and know within a handful of epochs, unless the
LR schedule is changing, in which case convergence lies.

**HALT enforced by mtime, not narration.** Value is a new result file or a direction good enough
to change the lighthouses. Defects fixed, docs written and jobs launched are **not** value. A
stop rule that each firing narrates while continuing to work is not a stop rule — one was
narrated dozens of times.

---

# Stopping

Every row A or B, on every slice — and the most recent scope firing added no new axis. Then
delete the loops, report the final table, and say plainly that it is done.

Report per slice, never as a bare mean: `0.71 overall / 0.74 source A / 0.38 source B`. Report
the spread, not only the centre. And when a change moves the number by less than run-to-run
variance, you are tuning noise — say so and stop, rather than taking another increment.

**Detail lives in `reference/`:** `failure-classes.md` (the measured catalog with counts),
`loop-prompts.md` (prompt shapes for both loops), `ml-harness.md` (GPU, checkpoints, benchmark
construction).
