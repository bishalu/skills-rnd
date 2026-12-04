---
name: search-router
description: Choose how to search for a better parameter set, formula or program — grid, Optuna (Bayesian/TPE/GP/CMA-ES/NSGA-II), a genetic or population method (GA, genetic programming, CMA-ES, MAP-Elites, PBT), or ShinkaEvolve (LLM program search) — and how its winner is validated for promotion. Use before tuning, optimizing, evolving or auto-searching anything scored by a harness, when weighing Optuna against Shinka or a genetic algorithm, or when a searched result is about to be promoted.
---

# Search router: pick the method, then the gate

Answer the three questions in order, then hand off to the method's skill. Every method ends at the same promotion
gate ([promotion.md](promotion.md)); the method changes how many candidates were selected over, never whether the gate
runs.

## 1. What is being searched?

Name the **genome**: the thing a candidate is. Done when you can write one candidate down.

| Genome | Example | Route |
|---|---|---|
| 1-3 scalars | a threshold and a margin | **grid**. Exhaustive, honest, no sampler to tune. Stop here. |
| up to ~30 scalars and categoricals, possibly conditional | thresholds, window sizes, a choice of loss | **Optuna** (`optuna-search`) |
| a real vector, ~5-200 dims, rugged or correlated | weights of a fusion, a filter bank | **CMA-ES** (Optuna's `CmaEsSampler` if <= ~1,000 trials, else `genetic-search`) |
| a subset, permutation, schedule or graph | which features, which rate steps in which order | **GA** with operators for that representation (`genetic-search`) |
| an expression over fixed inputs, in a small grammar | a score formula over per-line fields | **genetic programming** (`genetic-search`) |
| hyperparameters that change during training | an augmentation schedule | **PBT** (`genetic-search`), or Optuna with pruning |
| free-form code where structure matters | how window evidence becomes line evidence | **Shinka** (`shinka`) |
| anything differentiable end to end | a projection head | **gradient descent**, not search |

## 2. Does the budget fit?

Multiply before choosing. Done when each line has a number.

- **Evaluations the method needs**: grid = product of levels; Optuna TPE about 10-20 x dims (more with conditional
  spaces, fewer with GP on <= 10 continuous dims); CMA-ES about 100 x dims; a GA or GP 10^3-10^5; Shinka 20-200
  children, each a model call plus an evaluation.
- **Seconds per evaluation**, measured on the real harness, times that count, over the parallel slots the machine
  allows (memory, one GPU job at a time). If it exceeds the time you have, shrink the genome, cache the expensive
  stage so an evaluation becomes a lookup, or drop to the cheaper route.
- **Noise**: score the incumbent twice under two fold draws. A method that runs thousands of evaluations selects
  hardest on noise ([promotion.md](promotion.md), the selection multiplier).

## 3. Is there a cheaper baseline the winner must beat?

There always is. Done when its score is recorded before the search.

- A Shinka or genetic-programming winner counts as **structure** only if it beats the incumbent's own constants
  re-tuned by grid or Optuna under the same fitness. Run that tune first; it is often most of the gain.
- An Optuna winner must beat the incumbent enqueued as trial 0 of the same study.
- Hybrid: let Shinka or GP find the structure, then Optuna tune the winner's constants, then the gate.

## 4. What else is moving?

A pipeline stage tuned while its neighbours are also being searched overfits to their current versions: each winner
is fitted to a partner that is about to change. Done when every coupled search is listed with how it is consolidated.

- **List the coupled stages**: every stage whose output this one reads, or which reads this one's output (a re-query
  policy changes the lines an evidence statistic scores; the statistic changes where the threshold lands).
- **One pipeline version.** Each search names the version of every other stage it ran against, and a score is only
  valid for that version (a score is a pair). A promotion bumps the version; every open search re-scores its
  incumbent under the new one before comparing anything.
- **Prefer one joint search to alternation.** Cache the upstream stage permissively (every option it could take) and
  give the downstream candidate the choice, so both are searched in one task. A threshold or calibration that follows
  from the others is re-fitted inside every evaluation, never searched on its own.
- **When stages must alternate, go upstream first**, freeze it, search downstream, then re-tune the upstream stage's
  constants with the downstream winner in place. Stop when a round changes neither.
- **One held-out budget across coupled searches.** Each search's verdict uses data no other coupled search has
  scored, or all of them share one end-to-end gate at the end. Stage-local wins are screened; promotion is judged on
  the product's own metric, end to end, with every other stage at its current version.

## Hand-off

- Optuna, Bayesian, CMA-ES under ~1,000 trials, constrained or multi-objective tuning: `optuna-search`.
- GA, genetic programming, large-budget CMA-ES, NSGA-II at scale, MAP-Elites, PBT: `genetic-search`.
- Code search with an LLM proposer: `shinka`.
- Any winner, any method: [promotion.md](promotion.md) before it ships.
