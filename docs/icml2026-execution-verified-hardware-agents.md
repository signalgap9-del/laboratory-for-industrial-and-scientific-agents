# ICML 2026 Execution-Verified Hardware Agents: Direct Architectural Parallels to LISA

Status: verified literature synthesis v1, 2026-12-31. Primary sources: ICML 2026 (PMLR Vol. 306) hardware-verification agent papers `Rule2DRC` and `LLM4Cov`, plus `Agentic-IC3` (`arXiv:2609.27162`). Focus: why deterministic evaluators, offline execution-validated data curation, and solver-checked proof states are converging as the dominant paradigm for engineering-domain agents. Companion: [agent-posttraining-applied.md](agent-posttraining-applied.md), [training-loop-architecture.md](training-loop-architecture.md), [verifier-contract.md](verifier-contract.md).

## 1. Verified primary sources

### A. `LLM4Cov`: Execution-Aware Agentic Learning for High-Coverage Testbench Generation
- **Citation:** Hejia Zhang, Zhongming Yu, Chia-Tung Ho, Haoxing Ren, Brucek Khailany, Jishen Zhao (UC San Diego & NVIDIA). *ICML 2026* (PMLR 306, `zhang26hz`), [arXiv:2602.16953](https://arxiv.org/abs/2602.16953) ([doi:10.48550/arxiv.2602.16953](https://doi.org/10.48550/arxiv.2602.16953)).
- **Core problem:** Online RL over industrial hardware simulators is slow and expensive, and execution signals are non-differentiable.
- **Method:** Formulates verification as single-step state transitions guided by **deterministic evaluators**, combining:
  1. **Execution-validated data curation** (keeping only trajectories verified by the actual deterministic simulator/evaluator)
  2. **Policy-aware agentic data synthesis**
  3. **Worst-state-prioritized sampling** (focusing training compute on hard uncovered states)
- **Measured result:** On the reality-aligned `CVDP-ECov` benchmark under agentic evaluation, a compact **4B-parameter model** reaches **69.2% pass rate** and **90.4% average coverage**, outperforming its larger teacher model by **+5.3% pass rate** and **+10.5% coverage**, and matching models an order of magnitude larger.

### B. `Rule2DRC`: Benchmarking LLM Agents for DRC Script Synthesis with Execution-Guided Test Generation
- **Citation:** Jinuk Kim, Junsoo Byun, Donghwi Hwang, Seong-Jin Park, Hyun Oh Song (Seoul National University & Samsung Electronics). *ICML 2026* (PMLR 306, `kim26d`), [arXiv:2605.15669](https://arxiv.org/abs/2605.15669) ([doi:10.48550/arxiv.2605.15669](https://doi.org/10.48550/arxiv.2605.15669)).
- **Core problem:** Translating natural-language semiconductor design rules into executable Design Rule Checking (DRC) scripts fails when evaluated by text/code similarity instead of actual execution outcomes, yet production layouts cannot always be handed to the agent as input.
- **Method:**
  1. Large-scale execution-scored benchmark: **1,000 rule-to-script tasks** graded against **13,921 held-out evaluation chip layouts** via real DRC execution outcomes (without exposing evaluation layouts to the solver).
  2. **`SplitTester`**: a dedicated tester agent that uses execution feedback to synthesize discriminative test cases separating candidate scripts that otherwise look identical, improving Best-of-N program selection.

### C. `Agentic-IC3`: Enabling Semantic Proof Search in IC3 Model Checking
- **Citation:** [arXiv:2609.27162](https://arxiv.org/abs/2609.27162) (Sep 2026).
- **Core mechanism:** Integrates an LLM agent into Pono's word-level IC3 formal model checker. The agent inspects explicit proof states and solver feedback against RTL design semantics to propose high-level lemmas (SAT/UNSAT generalization) and derived observation signals. **Crucial soundness invariant:** the formal backend independently verifies every agent-proposed lemma before updating the proof state, preserving mathematical soundness while using the LLM for heuristic search.

## 2. Direct architectural mapping to LISA

All three papers independently converge on invariants LISA already enforces and expose concrete next-step upgrades:

| Verified ICML/2026 pattern | Current LISA counterpart | Actionable upgrade for LISA |
|---|---|---|
| **Solver cannot see held-out evaluation fixtures** (`Rule2DRC`: 13,921 hidden layouts) | `SolverTask` excludes verifier expectations; strict train/eval contamination hard-error | Maintain strict isolation across future equipment-ops golden scenario suites (#95). |
| **Offline execution-validated data curation beats naive scaling** (`LLM4Cov`: 4B model beats teacher via deterministic evaluator filtering) | Verifier-filtered SFT/QLoRA/DPO post-training pipeline (`src/lisa/`) | Add **worst-state-prioritized sampling**: overweight hard near-boundary / unsat-core failure scenarios in training-data selection rather than uniform replay. |
| **Discriminative test-case synthesis** (`Rule2DRC` `SplitTester`) | Deterministic fixture suites + Hypothesis property checks | Use Z3 counterexamples / unsat-cores to generate minimal discriminative scenarios separating candidate agent policies or parameter-proposal templates. |
| **Sound backend gates every LLM proposal** (`Agentic-IC3`: solver checks every lemma before proof-state update) | Z3 SMT coupled-envelope gate (`lisa.equipment`) + OpenCASCADE geometric oracle (`lisa.cad`) | Keep the LLM strictly in the heuristic-proposal role; never grant direct state mutation without solver/verifier acceptance. |
