# Harness construction for training and measurement work

The premise of this skill: **the harness is more likely to be wrong than the model.** Everything
here is a way that turned out to be true.

---

## Building a benchmark

**Geometry is derived, never a literal.** An evaluator hardcoded a protocol label naming one
chunk length. The first run at a different length stamped the old label onto output whose
manifests both said otherwise. Derive it from the data — `float(ref_df["chunk_length"].iloc[0])`
— so the label cannot disagree with the thing it labels.

**Stamp what makes results comparable, not just what makes them reproducible.** The same
evaluator built exactly two query views regardless of chunk length, so a short-chunk run carried
**half the input** of a long-chunk run and the same number of votes. Both numbers were individually
correct; the comparison was meaningless. The fix was a field: `evidence = views × chunk_length`,
with a note that two results compare only when it matches.

**A variant benchmark ships manifests, never stores.** When deriving a short-chunk benchmark from a
long-chunk one, copy the manifests and change the one column; do **not** copy the `.npz` reference store.
Those are embeddings from a specific checkpoint at a specific geometry, and carrying one into a
new geometry is how a mismatch becomes silent. Check whether the store is rebuilt per checkpoint
anyway — in one project it was, which made the whole variant cost one column.

**Saturation check before believing any delta.** A headline rested on a gallery where 8 of 11
conditions read exactly 1.0000 in both arms. Report the count of ceiling and floor cells beside
every aggregate.

---

## Aggregation and voting

If the serving path aggregates evidence, the benchmark must too, and the rule must be tested.

**Offset-consistent voting**, the standard rule: each query window votes for
`(item, quantised_offset)` where offset is `gallery_window_index − query_window_index`;
similarities are summed per bin; the argmax wins. Quantise by the hop so bins line up with the
index. A true match puts every pair on one constant offset.

**Test it against hand-built cases before spending the card.** Three cases suffice, and the third
is the one that matters:

| case | naive per-window argmax | offset voting |
|---|---|---|
| consistent-moderate vs one high spike | — | picks the consistent item |
| both consistent, one strictly stronger | — | picks the stronger |
| **incoherent-high (0.90 × 3) vs coherent-low (0.45 × 3)** | **wrong on all three** | **right** |

**And check the degenerate case.** With one window per query there is nothing to aggregate, so the
aggregated number must equal the per-window number *exactly*. If it does not, the implementation
is wrong and everything downstream is decoration.

---

## Comparing configurations

**Name the one variable and the invariants, then check the harness enforces them.** When a knob
moves, something usually moves with it for free — that free thing is the confound. In a chunk-length
programme, four separate harnesses let the *amount of input* scale with the chunk length, so the
curve measured input quantity and was quoted as geometry for days.

**Two numbers from different harnesses are not comparable.** Name the harness for both. If they
differ, run one model through the other's harness or drop the claim. One illustrative case: one
model at one setting read **0.59** under one evaluation path and **0.86** under another.

**Report per slice, never as a bare mean.** `0.71 overall / 0.74 source A / 0.38 source B`. A
pooled false-positive rate over three negative sources hid that one source carried nearly all the
mass — one source false-positived at over 90% where another sat near a third, and the pooled
number read like a statement about the easy source.

---

## Checkpoints and selection

**Read epochs from the file.** `torch.load(path, map_location="cpu")["epoch"]`. Three role-named
checkpoints once turned out to be one hardlinked file; a fourth, in a different directory, was byte-identical
to the champion and misled a reviewer into voiding a valid result.

**Selection tolerances come from measured variance.** Compute the metric's median epoch-to-epoch
move first. A gate using 0.005 on a metric that moved over 30× that per epoch rejected the best
epoch of a run for a drop well inside its own noise — and the fix landed minutes after that run
ended.

**Check the trainer that produces the shipped artifact.** Machinery written in one trainer does
not exist in its sibling. In one project a three-component selection gate and a windowed validation both
lived only in the teacher trainer while the student trainer — the one producing what ships —
selected on single-component recall.

**Keep periodic checkpoints.** They convert a selection bug from fatal to post-hoc: when the gate
turns out to be wrong, every even epoch is still on disk and selection can be redone without the
card.

---

## Caches and derived data

**Adopt geometry from the upstream artifact; do not assert it against a local constant.** A guard
that only *detects* a mismatch blocks work it could resolve. One script's hardcoded segment length
made a whole measurement structurally impossible for models trained at any other length, and its guard reported the mismatch
correctly for weeks without fixing it. Adopting removes the second place the number can be wrong.

**Join on keys, never on position.** Two caches whose row counts differ by a fraction of a percent
look positionally aligned; a handful of items failed to decode on one pass. A positional join would
have silently mispaired every row after the first missing item.

**A diagnostic must survive the case it exists to detect.** The check proving a positional join
would have been wrong *crashed* on unequal lengths — which is exactly the condition that proves
it. Unequal length is the finding; report it, don't die of it.

---

## Cost is a component, not a footnote

Recall gains bought with index growth are trades, not wins. Short chunks with aggregation won
several points in one project at **about 10× the index**. Measure and report the cost beside the
gain, or the result is not actionable.

Measure the right cost. Several passes measured *search* latency — an approximate-nearest-neighbour
index is nearly flat with catalog size — while the actual bottleneck was **embedding**, by orders
of magnitude. An evaluation running at a few percent GPU and several cores of CPU is a decode-bound
pipeline, and no amount of index tuning touches it.
