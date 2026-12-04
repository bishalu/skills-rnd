# Proposer and search shape

Read when writing a Shinka task's proposer message, seeds, patch types, structure operators, parent selection or
proposer settings. The steps in [setup.md](setup.md) (`task-msg`, `settings`) say when each applies.

## Proposer context: lean `lean-context`

Mutation quality drops as the prompt grows (AlphaEvolve's guide puts the ceiling near 200k tokens). Keep each call
lean.

- **The EVOLVE region and nothing more** `evolve-only`. Move code no child edits into a frozen module the program
  imports. List that module in the message by name, signature and one line each. Frozen code stays callable and
  replaceable.
- **One inspiration** `one-inspiration`, shown as hunks against the parent.
- **Feedback of 2 KB or less** `feedback`, for the parent only, as the top failure buckets with counts and example
  ids. Raw data, labels, and texts the held-out set shares stay out.
- **A task message of 8 KB or less** `msg-budget`. Put the costliest rules first and the output format last. A rule
  the checker enforces gets one line plus its refusal text, and says exactly what the checker counts.
- **Show the parent's margins** `show-margins`. Every cap the parent is within 10% of, as used/cap, measured by the
  loader's own renderer, the same measurement as setup's `margins`: text lengths, and counts (outcomes, tools,
  connections) too. The goal is a child that passes on its first attempt; the checks stay as strict, and the proposer
  sees what they count. A proposer that cannot run code cannot measure them. Report waste the same way: text the
  program repeats verbatim across components, in characters, with the top components. State both as facts; the refusal
  is the only rule.
- **Log tokens per prompt part on every call** `token-log`, and refuse a launch that is over budget.
- **Cap everything a program contributes to the prompt** `prompt-caps`. The search fills any cap it is given.

## Search shape: structural change, pushed in code

Shinka's children stay close to their seed (its ALE-Bench result), and a prompt invitation alone does not move
structure. The mechanisms below act in code on what is proposed, what is scored in full, and which parents are
bred. None of them changes a score.

- **Seed islands** `islands`. Use two structurally different seeds, one per island, and keep the islands apart. A second
  island's seed goes in as a raw program row, so Shinka's copy-to-every-island setup does not mix the shapes.
- **Keep programs small enough to rewrite whole** `patch-mix`. Patch weights of diff 0.35-0.5, full 0.35-0.5,
  crossover 0.15. A parent over the size budget gets diff only, and a search that goes diff-only keeps its seed's
  structure.
- **Structure kinds, checked in code** `kinds`. A fixed share of proposals (a third is a good start) draws one kind of
  structural move and gets one neutral line for it:
  - *add* a component the program lacks;
  - *remove* one whose work another does, or that adds little;
  - *replace* one with a different design under a new name, or split or merge components;
  - *rewire* the connections;
  - *rethink* the decomposition from the top down, sent as a full rewrite.

  Weight toward the kinds that challenge the seed (rethink and replace first). Plan the kind from the generation
  number, spaced evenly and weighted by round-robin, so every resample, retry and re-proposal after a restart carries
  the same one; a coin per call loses kinds and leaves runs without any. Check each child's structure record
  against its kind: a rethink must change a quarter or more of the parent's components. Propose a miss again with
  what was asked and what it did, as the precheck does. Leave the other proposals unchanged, so the operator's effect
  is measured against them.
- Structural children are scored in full, never screened: see [fitness.md](fitness.md), `race`.
- **A parent per topology cell** `topology`. Record each program's shape (component and connection counts) when it is
  first prechecked, as a child or as a parent, so seeds have one too. Bin shapes into coarse cells: an exact
  connection set makes every structural child its own cell. Draw a share of parents (about 30%) from the best of a
  cell other than the island leader's, cells drawn evenly among those whose best reaches a bar (0.8 of the leader's
  score), so a new shape is bred while it trails the tuned incumbent and a broken one is not (MAP-Elites keeps one
  elite per cell). A program of unknown shape takes no part. The rest use power-law selection with
  `exploitation_alpha` and `exploitation_ratio` from the environment.
- **Novelty check before scoring** `novelty`. Refuse a child whose new top-level names all already exist in one stored
  program. Crossover children are exempt when their new names come from their own inspirations.
- **Footer** `footer`. Replace Shinka's "do not rewrite the entire program" with a one-coherent-change line that
  allows a whole-component replacement or a redesign.
- **Proposer settings** `proposer-settings`. Opus at most, through the headless wrapper. Use a fixed even mix of
  `high` and `xhigh` effort with no cost bandit. Temperature 0: headless ignores it, and effort is the real knob.
  Check that the wrapper forwards Shinka's `--reasoning-effort` as the CLI's `--effort`.
- **`max_tokens` from a measurement** `max-tokens`. One reply must hold the whole EVOLVE block at the measured bytes
  per token, with room for hidden reasoning. A headless provider drops `max_tokens` (Shinka's `llm/kwargs.py` passes
  only the model name), so carry it to the CLI as `CLAUDE_CODE_MAX_OUTPUT_TOKENS` in the subprocess environment, and
  confirm one reply's limit before launch.
- **Shinka defaults to override** `shinka-defaults`. Shinka 0.0.7's `EvolutionConfig` defaults are wrong for a headless
  Claude proposer: set `embedding_model=None` (default `text-embedding-3-small`, an API call), `use_text_feedback=True`
  (default off), `meta_rec_interval=None` (default 10) and `llm_dynamic_selection=None` (default `"ucb"`, the cost
  bandit). Check `shinka/core/config.py` again after any Shinka upgrade.
