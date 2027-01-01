# Agent context engineering canon: memory, compression, and reliability

Verified 2027-01-01. This document collects the verified primary literature on context management for LLM agents and frames it where it belongs: **as a reliability problem, not a memory luxury**. An agent cannot act correctly on state it does not have, cannot recover from failures it cannot see, and cannot be trusted when its memory fails silently. The questions "what does the agent know at this step" and "what is it allowed to do" are the two halves of agent reliability; this document covers the first half and its interaction with the second. Complements [verifier-contract.md](verifier-contract.md) and [evidence-schema.md](evidence-schema.md) (the verification half) and [agent-posttraining-applied.md](agent-posttraining-applied.md) / [ml-boundaries-and-reward-hacking.md](ml-boundaries-and-reward-hacking.md) (the behavioral-training half).

## 1. The compression canon: taxonomy and failure modes

The central reference is *Context Compression for LLM Agents: A Survey of Methods, Failure Modes, and Evaluation*, EMNLP 2026 main conference ([aclanthology.org/2026.emnlp-main.2396](https://aclanthology.org/2026.emnlp-main.2396.pdf)). Its structure is directly usable as a design checklist:

**Taxonomy, three axes:**
1. **Compression target**: what is compressed (observations, reasoning traces, tool outputs, instructions).
2. **Compression mechanism**: how it is transformed and retained (truncation, extraction, summarization, structuring).
3. **Control policy**: who decides when compression fires (fixed threshold, model-driven, external scheduler).

**Failure taxonomy, the part that matters for reliability:**
- **F1: Pre-compression decision error**: compressing the wrong thing at the wrong time; the decision of what may leave the context is itself a reliability-critical judgment.
- **F2: In-compression information loss**: summarization rewrites content, and once rewritten, omissions, over-generalizations, and spurious inferences enter silently because faithfulness becomes model-dependent.
- **F3: Post-compression access failure**: the compressed artifact exists but the agent cannot retrieve or use it when needed.

The survey's deepest structural observation: agent trajectories are heterogeneous (interleaved observations, reasoning, tool executions) and compression must preserve **temporal dependencies, actionable state, and structural fidelity**, which generic document summarization does not. This is why domain agents cannot treat compaction as a solved commodity.

## 2. The harness anatomy evidence: what production coding agents actually do

*Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents* ([arXiv:2609.00006](https://arxiv.org/html/2609.00006v1)) is a source-code-level study of eleven coding-agent systems. Verified findings relevant to design:

- **Seven of eleven systems converge on threshold-triggered LLM compaction**: when the trajectory crosses a token limit, a summarization prompt compresses history. This is the industry default, and it is exactly the mechanism whose failure modes are F1/F2/F3.
- **Subagent isolation is the second universal mechanism.** In Claude Code, subagents receive a forked context with isolated state and return only a summary, keeping the parent's window clean. In Codex, `spawn_agent()` creates threads with typed mailbox channels, and `SpawnAgentForkMode` controls inheritance as `FullHistory` or `LastNTurns(N)`. The design primitive is the same in both: delegated work happens in a bounded context, and only compressed results cross the boundary.
- **Compaction variants are multiplying**: pre-turn compaction before the API call, mid-turn compaction during processing, and remote compaction services. The control-policy axis (when, who decides) is where implementations actively differ.

A complementary system-level survey, *From Question Answering to Task Completion: A Survey on Agent System and Harness Design* ([arXiv:2606.20683](https://arxiv.org/abs/2606.20683)), formalizes the context manager as one runtime component among observation, control, action, persistence, and verification, and states the key distinction: **not long vs short prompts, but monolithic vs managed context**. Industrial harnesses increasingly externalize task state into explicit artifacts and selectively resurface them rather than relying on a single ever-growing dialogue trace.

## 3. The memory-architecture canon

*Memory for Autonomous LLM Agents: Mechanisms, Evaluation, and Emerging Frontiers* ([arXiv:2603.07670](https://arxiv.org/pdf/2603.07670)) consolidates the memory side. The verified structural facts:

- **MemGPT (Packer et al. 2024) imports OS virtual memory**: the context window is fast small main memory; recall storage is a searchable database of all past messages; archival storage is a vector-indexed long-term store. The agent itself moves data between tiers through explicit memory-management function calls.
- **CoALA** (Sumers et al., *Cognitive Architectures for Language Agents*) generalizes to working, episodic, semantic, and procedural memory stores coordinated through a central executive.
- **The reliability warnings are explicit**:
  - **Silent orchestration failure**: "Unlike a crashed API call, which produces an error message, a paging decision that evicts the wrong record simply" leaves the agent unaware that a critical fact exists in cold storage. Memory blindness has no error message.
  - **Summarization drift**: context-resident memory accumulated through repeated summarization drifts from ground truth over iterations, a named pathology of the dominant cheap approach.
- **Summaries as indexes, not replacements**: the MemWalker/ReadAgent lineage (surveyed in the SSRN harness-engineering survey, [doi:10.2139/ssrn.7825240](https://doi.org/10.2139/ssrn.7825240)) builds summary trees where summaries exist to *locate* the original, never to replace it. Combined with ACON, which uses feedback from failed compressed trajectories to refine compression guidelines, this is the current design frontier: compression quality itself is treated as a learnable, evaluatable component.

## 4. The reliability frame: two independent axes

Assembled from the canon above, agent reliability decomposes into two axes that cannot substitute for each other:

**Axis 1: epistemic reliability (what the agent knows).** Context engineering determines whether the agent's decisions are made on correct, complete, current state. Its failures are the F1/F2/F3 taxonomy plus silent memory blindness and summarization drift. The defining property: these failures are invisible in the output: the agent acts confidently on a corrupted picture of the world.

**Axis 2: behavioral reliability (what the agent may do).** Verification, permissioning, and action gating determine whether wrong decisions can cause harm. This is LISA's home ground: independent verifiers, solver-verifier separation, evidence chains. Training-time methods (RLVR-family, cross-linked in [agent-posttraining-applied.md](agent-posttraining-applied.md)) shift the prior probability of good behavior but do not bound it; runtime verification is what bounds it, and reward-hacking analysis in [ml-boundaries-and-reward-hacking.md](ml-boundaries-and-reward-hacking.md) documents why training-time methods alone are not a boundary.

The interaction that matters: **verification cannot compensate for epistemic corruption.** A verifier checks the action against the spec, but if the agent's picture of the world is wrong, it can pass verification while doing the wrong thing for the situation. Conversely, perfect memory without action gating is an informed agent doing unbounded things. The two axes multiply; neither alone suffices.

## 5. Domain agents are not coding agents

Everything in sections 1-3 was built for coding, web navigation, and research agents. Domain equipment agents differ in ways that make commodity assumptions invalid:

- **State is not text-native.** Machine state, process context, sensor features, and ontology entities are structured; serializing them into the dialogue trace is both lossy and wasteful. The correct design keeps them in structured stores with the context holding references, matching the summaries-as-indexes principle generalized beyond documents.
- **The evidence must outlive the context.** An equipment agent's decisions must be reconstructible after the fact (incident analysis, customer audit, national-program review). Compaction destroys provenance; hash-chained evidence bundles external to the context do not. This is the architectural reason [evidence-schema.md](evidence-schema.md) exists as a separate plane from whatever context management the solver uses.
- **Refresh semantics are physical.** A coding agent's stale file read is a correctness bug; an equipment agent's stale machine-state snapshot is a safety-relevant event. Context refresh policy in this domain is a control-systems decision, not a token-budget decision.
- **Long horizons are the norm.** Equipment operation episodes run for shifts, not minutes. Compaction frequency over such horizons makes F2/F3 failure accumulation a certainty unless the design assumes it.

## 6. Consequences for LISA

1. **The evidence plane is the reliability anchor**: context management inside any solver is free to compact, drift, and forget, because correctness never depends on what the solver remembers; it depends on independent verification against task spec and on hash-chained evidence captured at action time, outside the model's context entirely. The canon validates this separation: summaries drift, artifacts do not.
2. **Subagent isolation is the delegation primitive**: when LISA decomposes equipment tasks, delegated subtasks should run in bounded contexts that return compressed results, per the convergent design of all eleven harnesses studied. Fork-mode inheritance (full history vs last-N-turns) should be an explicit, recorded configuration, not a default.
3. **Compression policy is a design surface, not an implementation detail**: for any domain-agent runtime built on LISA, the compression target/mechanism/control-policy triple must be documented per agent, and evaluation must include the compression-quality question (ACON-style: does the compressed trajectory still complete the task).
4. **Design for silent failure**: because memory blindness produces no error, the system must assume stale or missing state and force re-fetch at decision boundaries for anything safety- or cost-relevant, rather than trusting context-resident recall. This is the context-side analog of the verifier-independence rule.
5. **Monolithic prompts are technical debt**: every addition of structured domain state (machine snapshots, ontology entities, evidence references) increases the cost of the monolithic-dialogue anti-pattern. Managed context, meaning structured stores plus selective resurfacing, is the architecture the literature converges on and the one this project adopts.
