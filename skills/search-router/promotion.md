# Promotion gate, for any search method

Read before writing a search's verdict rule, before reading its results, and before promoting its winner.

The method-agnostic rules already live in the Shinka skill and apply to every method here: read
`../shinka/verdict.md` (verdict first, fresh held-out sets, generalization gates, planted candidates,
incumbent measured on the verdict before the search, invariance-tested checks, live parity) and
`../shinka/fitness.md` (noise first, margins at 2x the measured spread, paired comparisons, fitness on
the search half, the graded cliff, a score is a pair). Skip only their proposer and runner details.

This file adds what changes when a search runs hundreds or thousands of evaluations.

## The selection multiplier

The best of N candidates scored on the same folds is biased upward by roughly the noise spread times
sqrt(2 ln N). At N = 1,000 that is ~3.7 spreads; at Shinka's N = 50, ~2.8. So:

- **Re-score the top k (5-10) on fresh fold draws** (a new split seed) before choosing the finalist. Keep the best
  mean, not the best first draw. A finalist whose re-score falls inside the incumbent's spread is noise.
- **Re-draw folds during the search** for population methods (every few generations), so a population cannot
  memorise one split. Record which draw each score came from: scores from different draws are not comparable.
- **Count every evaluation the study ran**, failed ones included, in the record. N is part of the result.

## The verdict, per method

- **Pre-register** the bar, the held-out sets and the finalist count (for example the top 3 by re-scored mean) before
  the first trial. Log the rule's sha256.
- **One shot on held-out.** The held-out sets score the finalists once. A study that is re-run, widened or re-seeded
  after a held-out score exists needs a new held-out set.
- **Fresh held-out data** the search never read, and a second setting (another model, catalogue or scale) so a win
  cannot ride on one.
- **Constraints stay constraints.** A hard bar in the product (zero false positives) is a hard bar in the verdict,
  whatever the search used to climb (a graded penalty, an Optuna constraint).
- **Parameter winners**: check the winner is not on a bound of its range (a bound winner means the range was wrong,
  and widening it is a new study). Check its neighbourhood: a winner whose neighbours score far lower is a spike on
  noise.
- **Expression and program winners**: port into the serving code, and confirm the serving path reproduces the
  replay numbers and that a changed input changes the output.

Done when the verdict file names: the rule sha, N, the finalists and their re-scored means, each held-out score, the
incumbent's held-out score, and the promote / no-promote decision with its reason.
