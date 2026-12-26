# Fab buyer shift, inner-loop consensus, OPC UA MCP boundary, and weight-space update

Status: analysis v1, 2026-12-25. Cross-verified 2026 ecosystem signals across four layers: fab buyers (Samsung, SK hynix), tier-1 semiconductor analytics suppliers (PDF Solutions), industrial standards bodies (OPC Foundation), and weight-space modeling (Theta, WeightBench). Every claim carries its dated primary source. Companion: [iiot-data-plane-and-faction-analysis.md](iiot-data-plane-and-faction-analysis.md), [weight-space-programming.md](weight-space-programming.md), [openhal-and-hardware-agent-ecosystem.md](openhal-and-hardware-agent-ecosystem.md).

## 1. The buyer-side shift — fabs are pulling AI agents through equipment vendors

Verified primary reporting (The Elec, 2026-08-13; TrendForce, 2026-08-13; Samsung GTC 2026 session S81834, 2026-03-17; SK hynix Newsroom, 2025-08-14; Seoul Economic Daily, 2026-03-18):

- **Samsung Electronics:** moving to require AI agents as a standard feature in newly ordered semiconductor manufacturing equipment. At NVIDIA GTC 2026 (2026-03-17), Samsung DS outlined agentic AI integrated above MES alongside an Omniverse fab digital twin — targeting equipment alarm handling/restart guidance, defect detection, and yield root-cause diagnosis.
- **SK hynix:** began a phased rollout of AI agents on back-end production lines in Cheongju (evaluation running through end of 2026), tied equipment-qualification engineers' **KPIs directly to AI software validation and deployment**, and reported deploying 250 AI servers (2,000 NVIDIA Blackwell GPUs) on-site at Cheongju for internal agents and digital twins. Stated target: **2030 autonomous fab** built on three pillars — Operational AI, Physical AI, and Digital Twin.
- **Where A2A actually sits (clarifying a common conflation):** SK hynix's GaiA platform roadmap (Newsroom, 2025-08-14) explicitly targets **A2A (Agent-to-Agent) orchestration** across specialized agents (equipment maintenance, process, planning, yield). Crucially, A2A operates at the **upper orchestration / MES-connected layer** — coordinating specialized fab agents — not as raw peer-to-peer chamber control inside millisecond equipment loops. What equipment vendors are pressured to ship is **agent-ready equipment software**: alarm triage, setup/configuration assistance, PdM/excursion diagnostics, and governed standard interfaces so the fab's upper orchestration layer can query and invoke the tool safely.

**Market implication:** the procurement channel is shifting toward fabs demanding agent capabilities *through* equipment vendors rather than buying standalone generic AI platforms — creating immediate engineering pressure on Korean and global equipment/parts suppliers in air-gapped on-premise fab environments.

## 2. Tier-1 supplier consensus — "Keep LLMs out of the inner loop"

Verified primary source: PDF Solutions practical guide on generative and agentic AI in semiconductor test (2026-12-07, `pdf.com/generative-and-agentic-ai-in-semiconductor-test/` & `pdf.com/solutions/use-cases/llm-semiconductor-analysis/`):

- **Inner vs. outer loop:** *"Keep LLMs out of the inner loop. In production test, rules and trained machine learning models running at or near the tester do the real-time work. These decisions need tight latency budgets, determinism, and auditability."*
- **Approved-analytics separation:** *"The model chooses what to examine next; approved analytics compute the result."* Every number is computed by deterministic/approved analytics software on the server and linked back to source data — never invented by the language model.
- **Where LLMs actually pay:** excursion triage (structured first look across wide parametric tables) and rule authoring/maintenance (translating natural-language excursion patterns into formal rules or proposing distribution-backed limit updates).
- **Non-AI prerequisites:** *"Two critical enablers are not AI at all. The first is distributed compute that can process wide data on the server. The second is connected semiconductor data with genealogy from lot to wafer to die to package. Without reliable data underneath, an agent is just a fluent guesser."*
- **Governed floor changes:** limits, holds, and flow changes go through the same approved operational workflow required for human changes; the agent proposes and prepares, never holds unrestricted control.

This independently confirms the architecture documented throughout LISA: model access is commoditized; differentiation sits in the semantic data substrate, approved deterministic computation, governed promotion workflows, and independent verification.

## 3. Standards-body boundary — OPC Foundation MCP (spec search vs. live runtime)

Verified primary sources: OPC Foundation announcement (2026-04-20), OPC Connect update (2026-06), `reference.opcfoundation.org/ai-help`, independent technical analysis (2026-09-19):

- The OPC Foundation exposed an official hosted MCP server at `https://reference.opcfoundation.org/mcp` covering its 430+ companion specifications, plus downloadable **Markdown** and **pre-chunked JSONL RAG** exports for air-gapped local LLMs.
- **Critical boundary often blurred in summaries:** `reference.opcfoundation.org/mcp` exposes **four read-only documentation search tools** (`search_text`, `search_nodes`, `search_cu`, `search_terms`). It has **no `Write`, no `Call`, and no connection to live plant OPC UA AddressSpaces**.
- **Architectural lesson:** spec-reference MCP (lookup of standard node definitions, units, conformance units — usable offline via JSONL in air-gapped fabs) and live equipment runtime bridges (`asyncua` + allowlist/envelope safety kernel) have completely different risk profiles and must remain separate components.

## 4. Weight-space update — Theta and WeightBench (2026-11/12)

Follow-up to [weight-space-programming.md](weight-space-programming.md) with two primary papers:

- **Theta (Weight Space Labs & Univ. of St. Gallen, SPRIND-funded; arXiv `2612.25075`):** transformer autoencoder family (200M, 1B, 3B) pretrained label-free on 170B weight tokens ($k=256$ weights/token, row-wise per neuron) curated from 50,000 open-weight Hugging Face models. Compresses arbitrary network weights 2x into a smooth, differentiable latent space supporting embedding, reconstruction/refinement, and latent optimization. This addresses the fundamental scaling wall of token-based LLM weight editing (where raw text serialization explodes context length on large models).
- **WeightBench (arXiv `2611.18553`, 2026-11-13):** 42 WSP tasks across five tracks (reading, fixing, writing, recognizing impossible edits, data-free compression) spanning 2K-parameter control policies to 7B LMs. Measured macro scores: Claude Opus 5.5 = `0.535`, GPT-6.1-sol = `0.568` (on 38 tasks vs Opus `0.546`). Frontier agents can already read small networks and write working small control policies without running them, but **cannot yet patch LMs, compress data-free, or distinguish impossible edits from hard ones**.
- **Evaluation-harness lesson from WeightBench:** naive harnesses allow agents to silently run gradient descent or unmetered forward passes to brute-force solutions — requiring OS-level sandboxing and strict forward-pass budget auditing. This reinforces LISA's anti-cheating verifier posture.

## 5. Program layer matrix (dated 2026-12-25)

| posture | items | rationale |
|---|---|---|
| **Adopt now** | OPC UA runtime bridge (`asyncua`) + offline OPC UA spec JSONL/MCP (kept strictly separate); deterministic approved-analytics checks; public equipment-trace benchmarks (e.g., PHM 2016 CMP) | Production-relevant, air-gap compatible, directly verifiable |
| **Verify / experiment** | Trace-analyst agent + zero-hallucination signal verifier; OpenHAL safety-kernel patterns (non-delegable approval, stale-input denial, single-use grants); Theta / budgeted WSP on small (2K-24K) FDC/control models | High learning leverage; must prove measurable gain under strict gates |
| **Watch** | Fab-level A2A orchestration standards (SK hynix GaiA / SEMI evolution); general VLA policies; latent weight-space editing for larger models | Early or lacking public reproducible artifacts |
| **Avoid** | Productizing token-based WSP; cloning OpenHAL's 36 sim-only drivers; deploying ungated LLM agents inside real-time equipment inner loops | Either scaling-broken, commoditizing, or structurally unsafe |
