# Failure classes, with counts

Every class here happened and was caught in long autonomous ML runs whose defect register
reached dozens of entries. The examples are illustrative composites: the shapes and the counts
of recurrence are real, the specific names and numbers are not. The point of counting is that
a defect seen twice is a class, and a class needs a sweep, not a patch.

Use this as a checklist against a *finished* result, before it leaves the repo.

---

## A · The instrument measured something adjacent to the question

**The most expensive class. Four instances of one shape in a single programme.**

A chunk-length sweep in a retrieval benchmark varied chunk length while letting the *amount of
input evidence* vary with it:

| harness | what it did | effect |
|---|---|---|
| per-chunk retrieval script | embedded the query's chunks, then kept only the first | query truncated to ONE chunk |
| a second evaluator | exactly two views at any chunk length | the short run got half the input of the long run |
| a detailed evaluator | cropped the query to the chunk length | evidence ∝ chunk length |
| a windowed evaluator | padded a short query into a long window | mostly padding, scored 0.0000 |

The resulting curve — long chunks near 80, short chunks near 50 — was quoted for days as a
geometry finding and called "the largest un-actioned loss on record." It said *less input
retrieves worse*.

**Corrected with evidence held constant and chunks aggregated, the ordering inverted:** short
chunks beat long by several points on unchanged weights.

**Detection:** state the one variable and the invariants before running. Ask what changes *for
free* when the knob moves.

---

## B · A control that reports on itself

**Five instances.** Every one written in good faith.

1. `"this entry is 40 lines"` — a self-assessed footer. Six of six entries overshot, by about
   **a third**.
2. `"zeros are filtered from the selection mean"` — the filter's mtime postdated the run's last
   log line by **minutes**. The run used the unfiltered mean.
3. `"LAST_VALUE updated"` — the edit was never made. The halt rule kept firing for an hour.
4. A single proxy gap as the only in-loop false-positive signal — the same run's
   pre-registration named it as the mistake to avoid.
5. A HALT rule narrated every cycle while work continued. **Reporting a stop rule is not
   obeying it.**

**Detection:** after any edit that matters, read the value back out of the artifact and report
what you read.

---

## C · A knob that never reaches the code

**Four instances.** It recurred *after* being written up in the defect register.

- A `--durations` flag declared, printed, and stamped into every artifact — **passed to no
  evaluator**. Found inside the very instrument built to prevent this.
- A negatives manifest selected with a config comment explaining it enables "the false-positive
  half of any selection" — in a trainer with **no false-positive code path at all** (a grep for
  the relevant metric names returned nothing).
- A selection-tolerance flag, built to absorb a metric's known variance, landing **minutes
  after** the run it was designed for. The best epoch was rejected for a drop well inside that
  tolerance.
- Machinery built in the *teacher* trainer and absent from the *student* trainer — twice, for
  two different features.

**Detection:** trace the flag from CLI to the line that consumes it. If you cannot, it is
decoration. Check the trainer that produces the **shipped** artifact, not the one where the
code was written.

---

## D · The same constant in sibling scripts

A hardcoded segment-length constant blocked a teacher precompute; fixed. Later it blocked the
*student* precompute; fixed again. A grep then found it in **nine scripts — seven with no override at all.**

**Detection:** on fixing any defect, grep its shape repo-wide and report the count in the same
breath as the fix.

---

## E · The artifact cannot be re-read

**Five instances.**

- An FP rate with no threshold, recall, or channel — three different quantities shared one name.
- The same rate with no catalog size, then used to overrule a reviewer; it held only at the
  small catalog and was noise at production scale.
- A protocol label hardcoded in the evaluator, stamped onto a run whose manifests both said
  otherwise.
- A pooled FP rate over three negative sources differing **7×** in difficulty, composition never
  reported. One source carried nearly all the mass; the headline read as if it were about
  another.
- A stale `durations` stamp that a later reviewer read as live, because nothing marked it void.

**Detection:** every number ships denominator, threshold, geometry, and pooled composition.

---

## F · Cross-harness comparison

**Three instances.** A teacher's `0.00` on one slice against a student's `0.55` looked like
distillation fixing a hole. Different evaluation paths. The disproof sat in the same file: **one
model, one setting, 0.59 under one harness and 0.86 under another.**

**Detection:** name the harness for both numbers. If they differ, run one model through the
other's harness or drop the claim.

---

## G · Saturation

A headline rested on a gallery where **8 of 11 conditions read exactly 1.0000 in both arms** —
the comparison could only move on three. De-saturated, the effect **doubled**.

**Detection:** report the count of ceiling/floor cells beside any aggregate.

---

## H · Reading the wrong field

- A bare `grep '"overall"'` returned `recall_at_10` where `recall_at_1` was meant — a claimed
  small win that was actually a large loss. Caught before reporting, barely.
- A reviewer read a top-level `elapsed_s` as covering three components; two were
  `from_cache: true`. A multi-hour job was reported as a short one.
- A reviewer read a *removal note* in a docstring as proof the removed flag was live.

**Detection:** address the field by path, not by substring. `d['recall_at_1']['overall']`.

---

## I · The apparatus outgrows the work

Fifteen standing rules over sixty firings, **one ever retired**. A rubric of thousands of lines
against a dozen result files. A ranking script whose own header documented it as internally inconsistent,
maintained for cycles. A loop that repaired defects introduced by its own previous firing and
scored that as productivity. A loop prompt that taught a fixed defect as open for **three
cycles**, because correcting it in prose does not change the scheduled prompt.

**Detection:** the ratchet (law 8), the measured line cap, and an outside reader who is asked
what serves no component — and believed over your own accounting.

---

## Cross-cutting: who caught what

| caught by | what |
|---|---|
| **the user** | the evidence-proportionality defect (class A) — the sprint's largest |
| **the user** | that short windows must *stack*, which produced the inversion |
| **cold reader (fresh context)** | a structural blocker four internal loops missed, twice |
| **internal loops** | instrument defects, mostly ones they had introduced |

The internal loops read artifacts the run itself produced and asked "am I following the
rubric?" — always yes. **That is why the cold reader is a first-class loop and not an
enhancement.**
