# Evidence

The case behind each rule, keyed by the rule's id. Read when a rule's reason is in doubt, or before changing a rule.
Add a line under the id when a run teaches something; keep the rule itself general. Keep one or two strongest cases
per id; when a newer case says the same thing, replace the older one rather than adding.

The cases below come from Shinka runs on a few private projects: an agent graph of model nodes and hand-offs, a
second graph scored against a reference population, and a numeric statistic over streamed data. Names, paths and
project-specific numbers are left out; what remains is the failure and what it cost. Record your own cases the same
way: what happened, in which wave, and the number that showed it.

## setup.md

- `fit`: one wave made about 2,500 CLI calls per draw on 32 slots shared by 3 evaluations, so about 50 minutes per
  draw and 3 children an hour.
- `verdict-first`: a wave's rule named a production pin; raising a cap meant a new pin, so the wave started over with
  a new rule before its new generation 0. Another wave found evidence before generation 0 that invalidated its rule;
  it moved the old rule aside and logged a new one with the reason.
- `hide`: a proposer ran for several waves under a bare `Read` allow, which let it read any file on the machine,
  including files outside the task folder it was never meant to see.
- `margins`: one wave's seeds sat at 3,983 of 4,000 entry characters and 314 of 320 per hand-off line; its first
  children were refused at the caps, and none of its 18 children added a node.
- `precheck`: in one wave, 6 of the first 14 children were refused at load, and 4 of the 6 were catchable. The next
  wave's first re-proposals drew their structure kind again and lost it, and a parse refusal said only "does not
  parse"; one node went to 5 outcomes against a cap of 4 the task message stated in a dense line. A later child used a
  name it never defined; the precheck caught the NameError in the build but filed it as infrastructure, so the child
  was scored, at 0.
- `preflight`: a relaunch from a shell without the user-bus variables once scored 40 generations at -10.

## run.md

- `trace`: a structure kind was dropped on re-proposal and a child lost its island, both with green tests; each
  showed in the first live children's records.
- `two-draw`: near-best first draws fell on the second (45.07 to 44.70, 45.16 to 42.52). A one-set screen of 28.66
  was once quoted as a gain.
- `structure-watch`: one wave's 18 children added no node, 8 full rewrites included; its only structural move, twice,
  removed a fallback. The next wave's shortfall in structure changes was first called luck; the prompt log showed 5
  of 12 proposals drew a kind and 4 lost it on the way.
- `infra`: a usage limit voided 410 asks of one arm; it was scored again after. In another wave a child screened
  44.23, then 8 model calls failed; the check ran only after each set, so the draw ran 17 more minutes, and Shinka
  stored the raised evaluation as a child at 0. A sibling lost 458 calls the same way while two others scored
  cleanly; rescored alone it answered all 515 asks with no void. The cause was that evaluation's serve process.
- `reuse`: a wave reused the incumbent's generation 0 score from the previous wave (same file, scorer and pin).
- `drain`: a wave lost a child racing for its second draw at a restart; it ended without loss by draining (a `DRAIN`
  file the headless wrapper waited on).
- `next-wave`: a wave was copied from the last one; its tests and jail canary still named the old booth path, run
  folder, brief counts, library and a seed-mean constant, so the canary probed the old booth and failed like a
  breach. About an hour lost.
- `repin`: a new pin meant re-rendering the seeds, the tuning briefs and the task message and re-logging the rule; no
  rule said so, and it was found by searching for the old sha. Later a booth was repinned after generation 0 had
  scores; its rule was unchanged and named no pin, yet `repin.py check` demanded a relog that `rule_sha.py` correctly
  refuses once generation 0 is scored, so the check could never pass. It now passes such a rule (unchanged sha, no old
  pin in its text) and still fails a rule that changed or names the old pin.

## proposer.md

- `lean-context`: one proposer call read about 280k tokens.
- `msg-budget`: a hand-off cap counted the target's name, purpose and args together, which no child guessed.
- `show-margins`: one island's seed repeated 19,688 of its 39,106 instruction characters verbatim across nodes; a
  child found such waste only after a cap refusal forced it to look.
- `patch-mix`: a run that went diff-only kept the same topology for 26 programs, and correctness stayed flat.
- `kinds`: a wave ran 35% of proposals through the operator, weighted rethink 0.3, replace 0.25, remove 0.2, add
  0.15, rewire 0.1. Its coin per call drew a kind for 5 of its first 12 proposals and 1 reached its check: a retry
  redrew one, a build crash scored one unchecked, and a restart's re-proposals redrew two.
- `topology`: one wave ran `exploitation_alpha` 0.7 and `exploitation_ratio` 0.25; the next drew 30% of parents from
  topology niches.
- `proposer-settings`: a headless wrapper silently dropped `--reasoning-effort` for several waves.
- `max-tokens`: one task's code measured 2.42 bytes per token, so 32,768 holds only about 79 KB; it used 64,000 for
  full and crossover patches and 32,768 for diffs. An earlier wave's 32,768 never reached the CLI.
- `shinka-defaults`: read from ShinkaEvolve 0.0.7 `shinka/core/config.py`.

## fitness.md

- `race`: a child's copy of its parent lacked one final newline, so no parent matched; it raced on the whole database
  and was screened against the other island's 48.59 with a set-0 score (28.66) above its own island's bar (25.57).
- `route-cost`: a scorer charged no call on one route and weighted all call cost at 0.1 (at most 1.8 points, against
  100 per unit of wrong outcomes). A child sent 28% of its asks there, and 180 of those 427 did the expensive thing the
  route existed to avoid.
- `noise-first`: a wave assumed 0.4 of spread and measured 1.59. In another project a +0.007 held-out gain sat inside
  ±0.005 of measured noise.
- `refuse-gaming`: searches found code writing what a model node should, phrase drift toward the scorer, and a
  helper slicing instructions to fit a cap. One silent slice spread to 21 of 23 children.
- `baseline-exempt`: a cut check refused the incumbent's own router and stopped generation 0.
- `cliff`: a zero-tolerance fitness zeroed 10 of 26 candidates in one wave.
- `gates`: a pass/fail gate the seeds already failed would have scored generation 0 at zero. A gate anchored on
  today's system would have pulled the search back to the behaviour the new score was built to leave; a per-set gate
  failed 42% of the reference population's own sets, so it was pooled and anchored on the reference population, with
  `(limit/rate)^2` as the search penalty.
- `score-pair`: candidates scored before a label correction were compared with ones scored after it.

## verdict.md

- `runner-verdict`: one verdict sat 20 hours waiting for a manual start.
- `fresh-heldout`: one wave ended without a verdict, and the next used its held-out set. A later wave reused its
  predecessor's set, read once as averages only, by owner decision recorded in its plan.
- `incumbent-first`: a shipped statistic showed zero failing folds in 200 tuning CVs and still produced false
  positives on fresh held-out data. In another wave the incumbent out-scored every finalist on held-out correctness
  (41.7 against 35.2 at best), which generation 0 had already shown on the fitness sets (0.573 against 0.566).
- `identical-finalists`: every finalist reported the incumbent's exact held-out numbers; each had fallen back to the
  incumbent's logic.
- `invariance`: a cutter that assigned lines by start turned 0 false rows into 72 and judged a whole wave.
- `rule-parity`: a verdict once carried the previous wave's thresholds.
- `live-parity`: a promoted program's replay numbers did not reproduce on the serving path.
- `selection`: no Shinka case yet; the rule is `search-router/promotion.md`'s.

## sandbox.md

- `reached`: a containment test checked that one named door was refused while another stayed open.
- `jail-limits`: a jail capped file size at 64 MB, and the data copied into its tmpfs was 545 MB; setup failed with
  "File too large" and the child was parked as infrastructure.

## SKILL.md gotchas

- `list-trace`: a fitness trim filtered the scorer's lists, but the evaluator read its asks from a different file;
  generation 0's first set file still held 219 dropped ids. Found 35 minutes in; restart.
- `env-allowlist`: a runner's held-out step kept only allow-listed environment keys; the new wave's switch was in
  neither list, so the verdict would have scored 181 asks against a 141-ask count. Found 3 minutes into generation 0;
  restart.
- `fixed-code`: moving 51 never-edited names out of the EVOLVE block dropped two decorators; a graph comparison
  (function reprs without addresses) caught it before seeding.

## Project lessons kept here until a second project confirms them

- `infra`: a log shared by every serve process carried candidate replies after `detail=`: cut each line there before
  reading it.
