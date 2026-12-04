# Verdict and promotion

Read when writing a Shinka task's verdict rule or held-out data, when reading a run's results, or when deciding a
promotion. Writing the rule comes before generation 0 ([setup.md](setup.md), `verdict-first`). The method-agnostic
promotion gate in `../search-router/promotion.md` (the `search-router` skill) applies on top of this file: read it with this one.

- **The runner runs the verdict** `runner-verdict`: straight after the search ends, with no manual start, in this
  order: `rule_sha.py verify`, re-score the top k (`selection`), name the finalists the rule's count allows, judge
  them under the pre-written rule.
- **Fresh held-out data each wave** `fresh-heldout`, built by an agent that reports counts and overlaps only, from
  items no wave has read. A wave that ends before its verdict leaves its held-out set unread, and the next wave may
  use it. Reusing a set that was read needs an owner decision, written into the verdict rule before generation 0 with
  how the set was read (averages only, or item by item); the verdict then reports it as reused. Scoring the
  incumbent and the seeds on it before the search (`seed-scores`, `incumbent-score`) measures noise and the bar, and
  does not count as reading it: no searched program was chosen by it.
- **Generalization gates** `generalize`. A promotion must hold on data the search never read: another model or
  catalogue, another variant of the input, a larger scale, and a fresh set. Pre-register the bar, for example a
  weighted composite that must rise. Include planted candidates the gate must refuse (one memorising search items, one
  with constants fitted to one setting, one reading outside the sandbox). A gate that passes any of them is broken.
- **Measure the incumbent on the verdict before the search** `incumbent-first`. It may already fail the bar: a margin
  chosen on the same folds it is judged on is a selection invariant, not a measurement. Then no searched program can
  pass without beating that failure, and the wave's question changes.
- **Identical held-out numbers across finalists** `identical-finalists` (all equal to the incumbent's) mean nothing
  until a varied input moves them. Finalists that fit an inner check and fall back to the incumbent are the usual
  cause.
- **Test a new verdict check for invariance before it judges anything** `invariance`. Apply a transform that should
  not move the incumbent (a per-line statistic over inputs cut into pieces) on search data, and require the
  incumbent's numbers to stay put.
- **Label every metric by stage** `stage-labels`: screened, search fitness, transfer, verdict. Score only complete sets.
- **Keep the live baseline plain** `plain-baseline`. Report extra charges as columns, never folded into its score.
- **Check the verdict code against the written rule** `rule-parity` at every wave boundary, so no threshold carries
  over from the previous wave.
- **Live parity** `live-parity`. A promoted program reproduces its replay numbers on the serving path, and a changed
  input changes its output.
- **Finalists from re-scored means** `selection`. The best of N children scored on the same sets is biased upward by
  the selection multiplier; re-score the top k on fresh draws and count N, as `promotion.md` says, before naming
  finalists. A fresh draw comes from the search half (a new fold split or search items no child was scored on),
  never from the held-out set. Shinka's two-draw mean (`two-draw`) is not a fresh draw: both draws are on the
  search sets. N is every child the run scored, refused and failed ones included.
