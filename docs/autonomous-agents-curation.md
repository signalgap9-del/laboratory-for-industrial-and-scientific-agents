# Autonomous agents — curation set and architecture notes

Curated primary sources for the autonomous/proactive-agent research area (R5).
Date-stamped December 2026. Every entry is load-bearing for a design decision in
LISA's research program — not a reading list dump.

## Reflexion lineage — self-correcting loops with memory

| Work | What it established | Use in LISA |
|---|---|---|
| Reflexion (Shinn et al., 2023) | Verbal reinforcement: agents write self-reflections into episodic memory after failure, improving next-attempt success without weight updates | The conceptual ancestor of evidence-driven repair: LISA's verifier diagnostics are the machine-checkable counterpart of Reflexion's scalar/environment feedback — structured failure data instead of prose |
| Self-Refine (Madaan et al., 2023) | Iterative self-feedback without external reward | Contrast case: self-graded feedback plateaus because the generator grades itself — the precise failure mode independent oracles exist to break |
| Voyager (Wang et al., 2023) | Lifelong skill library accumulation in an open-ended environment (Minecraft) | Skill-library growth needs verification of what enters the library — direct input to the skill-consistency research thread |
| Reflexion-lineage production descendants | Proactive personal agents (e.g. Instinct-class systems) running persistent VMs with memory and guardrail layers | Existence proof that reflexive memory + guardrails is the production architecture of record for always-on agents |

## Harness and runtime substrates — studied, not rebuilt

| System | What it is | Why it matters here |
|---|---|---|
| [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) (Prime Intellect) | Open agent harness aligned with the verifiers/prime-rl training stack — harness design co-evolved with post-training | Reference implementation for harnesses whose rollouts are training-ready traces; LISA composes rather than competes — evidence envelopes are the interop layer |
| deepagents (LangChain) | Runtime with planning, subagent spawning, filesystem-backed memory | Mountable as a solver runtime via the external-provider contract |
| Claude Code / Codex CLI | Production coding harnesses with compaction, permissions, MCP | Solver adapters ship today; LISA's MCP server exposes verification back into them — the loop closes in both directions |
| Temporal-class durable execution | Workflow durability for long-running loops | Candidate orchestration substrate for multi-hour training/eval loops — tracked, not yet integrated |

## Open research questions (R5 charter)

1. **Proactive autonomy under verification** — always-on agents act without a human
   turn. Which proactive action classes admit oracle verification before execution,
   and which require post-hoc evidence review? The boundary decides what autonomy
   is safe to train.
2. **Reflexive memory as training data** — episodic failure memories are exactly
   verifier-filtered negative examples. What is the lossless mapping from
   evidence-bundle diagnostics to reflexion-style memory entries, and does
   training on them beat prompting with them?
3. **Belief-state maintenance (join with R4)** — persistent agents under partial
   observability maintain belief states; oracle-verified corrections are the
   correction step of the POMDP loop made machine-checkable.
4. **Skill-library consistency at scale** — Voyager-style growth without
   contradiction checking produces skill surfaces that corrupt each other
   (the production failure mode in agentic PLM work). SHACL-shape validation of
   skill preconditions/effects is the candidate oracle.

**Authorization as autonomy research:** permission semantics, action gating, and skill-surface consistency are the verification surface for safe autonomy — see the authorization section of [industrial-ontology-agent-design.md](industrial-ontology-agent-design.md).
