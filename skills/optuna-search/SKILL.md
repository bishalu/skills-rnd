---
name: optuna-search
description: Rules for setting up, running and judging an Optuna study (TPE, GP/Bayesian, CMA-ES, NSGA-II samplers; pruning; constraints; journal storage). Use before writing an Optuna objective or search space, choosing a sampler or pruner, launching or resuming a study, or reading a study's best trial.
---

# Optuna: tune parameters with a sampler

For genomes of up to ~30 scalars and categoricals (the route comes from `search-router`). Every winner ends at the
promotion gate in `../search-router/promotion.md`.

## Setup, in order

Each step ends when its check holds.

1. **Version.** `python -c "import optuna; print(optuna.__version__)"` in the environment that will run it. Install
   into the project's venv only with the owner's approval; APIs differ between 4.x and 5.x (constraints are a sampler
   `constraints_func` in 4.x, `trial.set_constraint` in 5.x). Done when the version is in the study record.
2. **Objective.** A function of the trial alone, scoring on the search folds only, deterministic for a fixed seed.
   Infrastructure failures raise (the trial is marked FAIL and is not a score); a candidate's own failure returns the
   worst score or raises `TrialPruned`. Done when the incumbent's parameters score twice to the same number.
3. **Space.** Each range spans what the incumbent's measurements say is meaningful, not a guess: `log=True` for
   scale-like parameters, `step` only where the harness quantises, conditional parameters inside the branch that uses
   them. Done when every range has a reason in the record.
4. **Incumbent as trial 0.** `study.enqueue_trial(incumbent_params)` before `optimize`, so the baseline is a row of
   the same table under the same fitness.
5. **Sampler**, seeded:
   - TPE (`multivariate=True`, `group=True` for conditional spaces) is the default.
   - `GPSampler` for <= ~10 continuous dims and <= ~200 trials of an expensive objective.
   - `CmaEsSampler` for continuous spaces with many trials (no categoricals, no constraints, one objective).
   - `NSGAIISampler` (or TPE/GP, which also take several directions) when you want the front between objectives,
     such as recall against cost.
   - Hard constraints (a false-positive count that must be 0) go through the sampler's constraint interface, never
     as a penalty folded into the objective.

   Done when the choice and its reason are in the record.
6. **Pruning** only when intermediate values predict the final one (a training curve). A zero-tolerance metric scored
   on a partial set does not; leave pruning off there.
7. **Storage.** One study per wave and per data version (a score is a pair): `JournalStorage(JournalFileBackend(path))`
   when more than one process writes, SQLite for one. Done when a killed study resumes from storage.
8. **Width.** `n_jobs` or parallel workers times the objective's peak memory stays under the machine's budget; one
   GPU objective at a time.

## Running

- Watch the best-so-far curve. A plateau over the last third of the budget means stop, or the space is wrong.
- `optuna.importance.get_param_importances` after ~50 trials: a parameter with no importance can be fixed, which
  makes the next study smaller. Changing the space is a new study, not a resume.
- Never look at held-out data mid-study, and never widen a range because of a held-out score.

## Judging

The best trial is a maximum over N trials, not a measurement. Re-score the top 5-10 on new fold draws, check the
winner is not on a bound and that its neighbours score close to it, then take the finalists to the gate
(`search-router/promotion.md`). Report N, the sampler, and the incumbent's row beside the winner's.
