# Fitness and noise

Read when writing a Shinka task's evaluator, its fitness, its racing or its noise margins. Judging the finished run
is [verdict.md](verdict.md).

- **Measure the noise first** `noise-first`. Score the seed at least twice, and the held-out panels twice. Set every
  margin at 2x the measured spread, never at an assumed one.
- **Race** `race`. Score a candidate on one set first. Stop it when it lands far below the best, and cap that screened
  score. A candidate near the best gets a second draw and keeps the mean. Racing bars come from the candidate's own
  island; record which island and how it was found (own row, parent, none). Find the parent by its code with
  trailing whitespace ignored, since the proposer's copy and the stored row can differ in it. A child with no island
  races on the whole database's bars and is screened against the wrong leader. A screened score is never reported
  as a child's score. A child whose structure changed skips the screen and is scored in full: a new component is
  untuned on its first set, and the screen stops it against a tuned parent.
- **Price every route at its cost, and measure what each route does** `route-cost`. A route the fitness exempts from
  cost (calls, latency, tokens) draws work it was not built for. Report each route's share of the work, its calls, and
  how its turns end, and check that a cost term large enough to change a ranking stands behind the behaviour the owner
  calls expensive. A cost term capped far below the correctness terms prices nothing.
- **Paired comparisons** `paired`. Compare arms on the same items, not by their means.
- **Fitness on the search half only** `search-half`. Fit and score on disjoint folds within it, and spread fitness
  over more than one set or model so a win cannot ride on one.
- **Refuse gaming in code** `refuse-gaming`. Every exploit found becomes a refusal or a scored penalty, never a prompt
  sentence. Watch for code doing what a model component should, drift toward the scorer's phrasing, and helpers that
  cut text to fit a cap. Caps refuse; they never cut silently.
- **Refuse candidates, not the baseline** `baseline-exempt`. A check that refuses a candidate's behaviour records the
  same behaviour in the trusted baseline as a column, so it cannot stop generation 0.
- **Grade the cliff** `cliff`. A zero-tolerance fitness that scores 0 when no threshold reaches zero failures gives the
  search nothing to climb. Score past the cliff (one margin step above the zero-failure margin) and grade failures
  below every passing program.
- **Gates: hard in the verdict, graded in the search** `gates`. A pass/fail gate the seeds already fail scores
  generation 0 at zero. Keep the hard gate in the verdict, and give the search a graded penalty that points toward
  it, for example `(limit / rate)^2` once the rate passes the limit. Anchor a gate's limit on the reference
  population (the behaviour the score was built to reach), pooled over sets, not on today's system: a limit taken
  from today's system can pull the search back to the behaviour the score was rebuilt to leave, and a per-set limit
  fails sets the reference itself would fail.
- **A score is a pair** `score-pair` (number, labels and data version). Re-score every candidate before comparing
  across a label or harness change.
