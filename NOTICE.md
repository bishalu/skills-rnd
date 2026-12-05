# Notices and credits

This repository is MIT-licensed (see [LICENSE](LICENSE)). It contains no third-party code. The sources below are
credited for ideas the skills build on.

| Skill or file | Source | License | Relationship |
|---|---|---|---|
| `skills/shinka` | [ShinkaEvolve](https://github.com/SakanaAI/ShinkaEvolve) | Apache-2.0 | Rules and tools for using ShinkaEvolve; it is not bundled. Default values cited from its `shinka/core/config.py`. |

Tools and libraries named in the skills (Optuna, DEAP, pymoo, pycma, evosax, pyribs, PySR, Ray Tune) are referenced,
not bundled.

## Ideas behind `dispatch-sandbox-agents`

No code, and no licence attaches. These published practices, and short quoted phrases from them, shaped the skill
(moved here from agent-skill-stack's CREDITS.md):

- [Anthropic, "How we built our multi-agent research system"](https://www.anthropic.com/engineering/multi-agent-research-system).
  The orchestrator-worker split, and the four things a delegated task must carry: "an objective, an output format,
  guidance on the tools and sources to use, and clear task boundaries". Scaling effort to the task rather than
  spending the same on every one is the premise of the sizing table. Resuming "from where the agent was when the
  errors occurred" is the quota rule and the recovery step.
- [Anthropic, Claude Code best practices](https://code.claude.com/docs/en/best-practices). Give the agent a check it
  can run, and have it show evidence rather than assert success. Non-interactive `claude -p` fan-out with
  pre-approved tools. The adversarial review step a fresh context performs better than the author.
- [Anthropic, Agent Skills](https://code.claude.com/docs/en/skills) and
  [anthropics/skills](https://github.com/anthropics/skills). Progressive disclosure into reference files, scripts
  executed rather than read, and the description as the trigger.
- [GitHub, best practices for Copilot coding agent](https://docs.github.com/copilot/how-tos/agents/copilot-coding-agent/best-practices-for-using-copilot-to-work-on-tasks).
  Treat the issue as the prompt, and give it "complete acceptance criteria on what a good solution looks like". Its
  list of work not to delegate (ambiguous, production-critical, needing cross-repository knowledge) is what the
  skill keeps for the keyboard.
- [Cognition, instructing Devin effectively](https://docs.devin.ai/essential-guidelines/instructing-devin-effectively).
  Brief it as specifically as you would brief a colleague, name the validation steps, and do not hand over work
  that needs design decisions made without guidance.
- [OpenAI, `AGENTS.md`](https://agents.md). A README for agents: durable repository guidance belongs in the
  repository, which is why the ticket prompt points at the repo's own lifecycle owner instead of inlining one.
- [mattpocock/skills](https://github.com/mattpocock/skills), `implement-spec`. MIT. The frontier and the merger:
  implementers run concurrently in their own worktrees, a merger lands each branch, and finishing a ticket re-opens
  the frontier.
- The owner's own ticket prompt from an earlier project. The shape of a working ticket prompt: read-first pointers,
  environment facts, ticket bookkeeping, one completion signal and one way out.
