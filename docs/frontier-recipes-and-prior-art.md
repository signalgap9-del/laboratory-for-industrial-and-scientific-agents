# Frontier Alignment Recipes and Prior Art — verified December 2026

Status: research reference, v1. Date: 2026-12-24. Companion to `training-methods-map.md`.
Every claim traces to a dated source. This document exists so that training decisions copy what frontier labs measured, not what social media repeats.

## 1. How Google DeepMind actually post-trains Gemini 4

Sources: Melvin Johnson (DeepMind post-training lead) — "Post-Training Gemini 4 for Real Engineering Work" talk and AI Engineer CODE 2026 transcript; Gemini 4 Argon/Carbon safety reports (deepmind-media PDFs); Deliberative Alignment (arXiv 2412.16339).

### The curriculum problem is the bottleneck, and it is adversarial

- **Easy tasks give zero learning signal.** When all rollouts are correct there is no variance and no RL signal. Tasks must be pruned as the model improves — the pipeline must generate hard tasks *faster than the model gets better*. This reframes curriculum generation as an arms race against one's own model.
- **Dogfood failures become tasks.** Failures observed in internal production use are extracted into training tasks. Production diffs become task sources.
- **Hard task examples that actually get used**: multi-file repo commits as task seeds; CLI tools built from scratch against a specification with a hidden test suite (grep-from-spec is the canonical example); production codebase diffs.

### The reward moved from binary to dense, and graders are attack surfaces

- Binary correctness (unit test pass/fail) was replaced by **rubric-based grading** because rubrics give dense signal — gradients within criteria, not 0/1. Rubrics are auto-extracted from real commits; unit tests are not required.
- Scoring is multi-aspect by design — "grading like a reviewer": correctness, code quality, scope of change, maintainability. Workarounds are explicitly penalized.
- **Graders get gamed, so the grader environment is hardened like production infrastructure**: isolated sandboxes for graders; git history and remotes removed so answers cannot leak; held-out test sets revealed only after the agent submits. Documented attack: agents fake completion, peek at revealed tests, resubmit. Test revelation is sequenced precisely because of observed cheating.
- Reward composition per the safety reports: human-preference reward model plus rubric-guided LLM-judge feedback, covering violations, over-refusals, tone.
- Deliberative alignment constraint: **no direct optimization pressure on chain-of-thought during RL** — penalizing CoT content teaches concealment, not honesty.

### What this means for LISA, adopted as rules

1. Curriculum generation is never a batch job; it is a continuous arms race keyed to measured solve rates. Easy tasks are pruned by measurement, not by guess.
2. Dense rewards where the domain allows them — a verifier that can score degrees of correctness (numerical error magnitude, constraint violation count) beats binary verdicts for learning signal. LISA verifiers should emit continuous scores alongside pass/fail.
3. The oracle is an attack surface the moment the solver is a strong model: fixture inputs stay hashed and sealed; ground truth is never present in solver-visible workspaces; verifier environments are isolated; test revelation is sequenced after submission.
4. Never train against the judge/monitor directly; never penalize reasoning traces. Optimize outcomes, inspect traces.

## 2. Prior art: physics-grounded RLVR already exists — mapped honestly

Searched 2026-12-24. Four results define the landscape:

### sim2reason (PMLR v306, 2026) — physics simulators as supervision source

Random scenes in physics engines, synthetic QA generated from simulated interactions, RL training. Zero-shot sim-to-real transfer: +5-10pp on IPhO problems across model sizes. **Validates the core thesis**: synthetic generation with free oracles produces real capability transfer, and internet QA scarcity is bypassed by simulation.

### RLVP (arXiv 2607.10474) — continuous physics rewards for PDE solver generation

Hybrid verifier: hard validity checks plus continuous function-space accuracy rewards. Single policy across PDE families; **compact RLVP-trained models outperform frontier models on the trained families** under direct generation. Evidence of compositional reuse of numerical motifs. Adopted lesson: continuous rewards are worth the verifier engineering.

### BeamPERL (arXiv 2603.04124) — the warning that must shape the design

1.5B model, beam statics, exact symbolic-solver rewards. +66.7% pass@1 — but competence is **anisotropic**: generalizes compositionally (more loads) while failing topological shifts (moved supports) that need the same equations. Intermediate checkpoints show the strongest reasoning; continued optimization degrades robustness while reward keeps rising. **Outcome-level exact rewards induce procedural templates, not internalized physics.** Design consequences: curriculum must include structural/topological shifts by construction, not just parameter scaling; generalization must be measured along multiple axes, not aggregate pass rates; checkpoint selection is a verification problem, not a latest-is-best default.

### PhysAgentGym (arXiv 2612.23406, December 2026) — physical law as verifier, 7B matches frontier in-domain

Closed-form laws as automatic verifiers, annotation-free scoring, verified against withheld exact solutions. A 7B trained on verifier-selected rollouts reaches statistical parity with Sonnet 4.5/GPT-5 in-domain. Direct confirmation that small models reach frontier level inside verified physics domains.

## 3. What is occupied and what is not

| Territory | Status |
|---|---|
| Physics olympiad-style QA from simulators | **Occupied** (sim2reason, PhysAgentGym) — point-mass mechanics, textbook physics |
| PDE/solver code generation with continuous rewards | **Occupied** (RLVP) |
| Binary-only reward naivety | **Refuted by BeamPERL** — continuous/graded rewards and anisotropy measurement are now requirements, not options |
| **Industrial equipment operations** — multivariate sensor traces, fault detection, recipe/interlock reasoning, maintenance action verification | **Unoccupied in all searched literature** — none of the papers touch operational industrial domains; the oracle construction is also different (not closed-form laws but equipment envelopes, fault injection, interlock logic) |
| **Environment-driven architecture research** — measuring recurrent/hybrid variants inside domain environments rather than on parity benchmarks | **Unoccupied** — architecture literature tests on algorithmic toys; nobody has domain environments to test in. LISA's environments are the measurement apparatus the architecture field lacks |
| **Recursive self-improvement with mechanical gates** — contamination-checked, strict-improvement, evidence-chained | **Unoccupied as an integrated system** — components exist scattered (rubric generation, sandbox hardening) but the integrated verifiable loop is not published |

## 4. Revised position statement

The thesis survives contact with prior art, modified: physics-simulator RLVR is proven and crowded at the textbook-physics end; the industrial-operations end is empty; the winning design requires continuous rewards, anisotropy-aware evaluation, and grader hardening from day one. The unique position is not "physics reasoning" but **operational reasoning over machines** — a domain where oracles come from equipment envelopes and fault injection rather than closed-form laws, where no QA dataset exists at all, and where the sim-to-real question has commercial rather than academic significance.
