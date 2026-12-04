---
name: genetic-search
description: Rules for population-based search without an LLM proposer — genetic algorithms (DEAP, pymoo), genetic programming and symbolic regression (DEAP gp, PySR), CMA-ES at scale (pycma, evosax), NSGA-II/III, differential evolution, MAP-Elites (pyribs) and population-based training. Use before choosing a genome, operators or population size, launching or resuming an evolutionary run, or reading its hall of fame.
---

# Genetic and population search

For genomes Optuna handles badly: subsets, permutations, schedules, expression trees, large real vectors, or a
diverse archive (the route comes from `search-router`). Every winner ends at the promotion gate in
`../search-router/promotion.md`.

## Pick the method by genome

| Genome | Method | Library |
|---|---|---|
| real vector, 5-200 dims, one objective | CMA-ES | `pycma`; `evosax` for batched GPU evaluation |
| real vector, cheap, box bounds | differential evolution | `scipy.optimize.differential_evolution` (no new install) |
| bitstring / subset | GA, uniform crossover, bit-flip mutation | DEAP, pymoo |
| permutation / order | GA with order crossover (OX, PMX) and swap mutation | DEAP, pymoo |
| 2-3 objectives, want the front | NSGA-II (NSGA-III beyond 3) | pymoo |
| expression over fixed inputs | genetic programming / symbolic regression | DEAP `gp`, PySR (needs Julia) |
| many good, different solutions | MAP-Elites over behaviour descriptors | pyribs |
| training-time hyperparameter schedules | population-based training | Ray Tune PBT, or a hand loop over checkpoints |

Operators must preserve the representation: one-point crossover on a permutation makes invalid children.

## Setup, in order

Each step ends when its check holds.

1. **Evaluation in milliseconds.** These methods need 10^3-10^5 evaluations. Cache every expensive stage so fitness
   is array arithmetic on cached data, and evaluate a whole population in one batch. Done when one generation's
   measured time times the generation count fits the budget.
2. **Fitness on the search folds**, with the folds re-drawn every few generations and the draw recorded with each
   score. A hard product bar (zero false positives) is a constraint (feasibility first, then the objective) or a
   graded penalty that ranks every failure below every pass, never a cliff that scores 0.
3. **Seed the population with the incumbent** (and small mutations of it), so generation 0 already contains the
   baseline.
4. **Sizes.** CMA-ES default lambda = 4 + 3 ln(n); GA populations 50-500 with elitism of 1-5%; GP with a depth limit
   (~6-8) and parsimony pressure against bloat. Seed every random generator. Done when sizes and seeds are in the
   record.
5. **GP specifics.** The primitive set is the inputs the serving code has, with protected division and log; constants
   are ephemeral or fitted per individual, and their count is capped so the tree cannot store a lookup table. The
   output is an expression to port into code, so keep only primitives the serving path can compute.
6. **PBT specifics.** Needs several trainings in parallel; check memory and the one-GPU rule before choosing it.
   Exploit copies a checkpoint, explore perturbs its hyperparameters, and the result is a schedule, not a constant.

## Running

- **Watch diversity**, not just the best score: genotype diversity or the spread of fitness in the population. A
  population that collapses in the first tenth of the run converged prematurely; raise mutation or population, or
  use niching.
- Keep a **hall of fame** (the top k distinct individuals by re-scored mean), deduplicated by genotype and, for GP, by
  simplified expression.
- Checkpoint the population every generation so a stopped run resumes.

## Judging

The hall of fame is selected over every evaluation the run made, which for these methods is the largest N of any
route. Re-score the hall of fame on fresh fold draws, take the top 3 by mean, simplify GP expressions and confirm the
simplified form scores the same, then take them to the gate (`search-router/promotion.md`).
