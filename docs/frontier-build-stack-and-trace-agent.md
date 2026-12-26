# Frontier build stack and Trace-Agent Studio blueprint

Status: architecture & verified-stack v1, 2026-12-25. Maps what frontier labs and open-source ecosystems ship as horizontal layers, separates hype from buildable foundations in world models (LeJEPA/LeWM vs. non-reproducible demos), and defines the concrete software stack ("Trace-Agent Studio") for an equipment-trace verification and governed-execution system. Every external claim is verified against dated primary sources. Companion: [fab-buyer-shift-and-ecosystem-signals.md](fab-buyer-shift-and-ecosystem-signals.md), [jepa-and-latent-architectures.md](jepa-and-latent-architectures.md), [equipment-ai-system-architecture.md](equipment-ai-system-architecture.md).

## 1. Frontier labs build the horizontal layer — the vertical equipment layer is open

Verified 2025-2026 releases confirm that frontier AI companies compete on horizontal execution and governance primitives, not on vertical fab/equipment workflows:

- **OpenAI — Agents SDK (MIT) + OpenAI Frontier (launched 2026-02-04):** Frontier packages enterprise agent operation as four pillars — shared business context (semantic layer), execution, built-in evaluation/optimization loops, and explicit permissions/auditing — sold via enterprise contracts paired with forward-deployed engineers (note: AgentKit Builder/Evals wound down 2026-11-30; Agents SDK remains the code-first primitive). Key architectural signal: **governance, context, and evaluation — not raw model weights — are the product.**
- **Anthropic — MCP + "Code execution with MCP" (2025-11-04):** MCP is the open tool-connectivity standard. Anthropic's "Code execution with MCP" engineering pattern replaces upfront loading of hundreds of JSON tool schemas with code-API discovery and in-sandbox data filtering — reporting a reduction from 150,000 to 2,000 tokens (**98.7% saving**) in its illustrative Google Drive-to-Salesforce scenario. *Scope caveat:* that figure is a single multi-server example (not a universal benchmark average); gains scale with tool-catalog size and intermediate table filtering (e.g., filtering a 10,000-row trace summary in code down to 5 excursion windows before passing to the model context — directly relevant to wide parametric equipment data).
- **Google — ADK 2.0 (GA 2026-05-19, Apache-2.0):** transitions from hierarchical executors to a compiled **graph-based Workflow Runtime** validated against ten structural rules before a single node runs. Combines deterministic workflow nodes, LLM agent nodes, explicit human-in-the-loop **Tool Confirmation**, automatic retries, and built-in step-by-step trajectory evaluation (`adk eval`). Well suited for expressing deterministic outer-loop workflows around bounded agent diagnosis nodes.
- **Meta FAIR — V-JEPA 2 (`arXiv:2506.09985`), LeJEPA (`arXiv:2511.08544`), LeWorldModel / LeWM (`arXiv:2603.19312`):**
  - **LeJEPA** (Balestriero & LeCun, 2025-11): theoretically grounded, heuristics-free JEPA objective using **SIGReg** (Sketched Isotropic Gaussian Regularization) — single trade-off hyperparameter, ~50 lines of code, no EMA/stop-gradient/teacher-student, and demonstrated in-domain SSL beating generic frontier transfer learning (DINOv2/v3).
  - **LeWM** (Maes et al., v3 2026-06-03): ~15M parameters, trainable end-to-end on a single GPU in a few hours using only two loss terms (next-embedding prediction + SIGReg), planning up to 48x faster than foundation-model world models. Critically for this program: **surprise evaluation confirms LeWM reliably detects physically implausible events.**
- **Open governance, durability, and eval primitives:** Open Policy Agent / **OPA** (Apache-2.0) for declarative policy enforcement; **Temporal** (MIT) for durable long-running workflows; **UK AISI Inspect AI** (MIT) for structured agent evaluation and red-teaming; **OpenTelemetry (OTel)** for trace observability; open-weight on-prem LLMs for air-gapped fabs.

**Where the gap sits:** frontier labs do not ship fab/equipment-specific verticals because they lack equipment-native schemas, lot/wafer/cycle genealogy, and physical verification criteria. The unoccupied moat is **a vendor-neutral, verified execution layer for concrete equipment classes**.

## 2. World models as a verifier channel — not an agent brain

- **Do not build on unverified demos:** INTACT-Zero (`Roboparty/INTACT-Zero`) remains a static demo/video site without training code, weights, evaluation protocol, or third-party reproduction ("one-shot" refers to uncut video recording, not one-shot learning).
- **Use LeJEPA / LeWM as a testable surprise-score channel:** in equipment trace analysis, LeWM's 15M single-GPU footprint and SIGReg stability make it practical to train on domain-specific multivariate sensor traces (e.g., PHM 2016 CMP traces or synthetic `tracegen` fixtures).
- **Strict keep/drop gate:** JEPA enters the verifier stack *only* as an auxiliary surprise-score channel alongside deterministic SPC and golden-cycle comparison. **Keep condition:** measured excursion-detection AUROC must beat the deterministic SPC/golden-trace baseline on held-out sealed lots. If it does not clear that bar, drop it — no architectural ideology.

## 3. Reference software blueprint — Trace-Agent Studio

Enforces the invariant **"agent proposes, kernel disposes"**:

```text
UI (trace explorer + human approval console)
  -> API
  -> Agent Runtime (Google ADK 2.0 workflow graph / OpenAI Agents SDK)
  -> MCP Tools (read-only fab-data server, code-filtered analytics, proposal builder)
       [strictly separated from OPC UA spec-lookup MCP / offline JSONL]
  -> Verifier (deterministic SPC + golden-cycle envelope + optional LeWM surprise channel)
  -> Safety Kernel (OPA policy + contract hash + non-delegable human approval + single-use grant + stale-input denial + hash-chained audit log)
  -> Executor (dry-run / shadow mode first -> governed EAP / PLC write path)
  -> Eval & Observability (Inspect AI eval suite + red-team suite + OpenTelemetry)
```

### Component stack (all permissive open licenses)

| layer | primary choice | license | role |
|---|---|---|---|
| Agent orchestration | Google ADK 2.0 or OpenAI Agents SDK | Apache-2.0 / MIT | Deterministic workflow graph + bounded diagnostic agent nodes |
| Tool interface | MCP Python SDK (+ code-execution filtering for wide traces) | MIT | Uniform read/proposal surface without context blow-up |
| Policy / safety kernel | OPA + hash-chained audit log | Apache-2.0 | Envelope enforcement, shadow-write blocking, single-use grants |
| Durable execution | Temporal | MIT | Long-running approval waits, retries, equipment job leases |
| Evaluation | UK AISI Inspect AI | MIT | Held-out eval cases, hallucinated-signal checks, red-teaming |
| World-model channel (optional) | LeWM / LeJEPA | MIT | Latent surprise-score excursion detector (gated against SPC baseline) |

## 4. Concrete two-week build slice (measurable milestones)

1. **Days 1-2 — Data & read-only MCP:** ingest PHM 2016 (CMP) public trace dataset; expose read-only `list_lots`, `get_trace`, `get_spc`, `search_similar` over MCP with deterministic server-side statistics (no LLM-invented numbers).
2. **Days 3-4 — Trace Analyst agent:** replace mock proposals with an LLM Trace Analyst required to emit grounded signal citations and explicit refusal when data is missing or stale.
3. **Days 5-6 — Kernel + OPA + audit:** enforce shadow-mode write blocking, out-of-range write denial, single-use approval grants, and hash-chained tamper-evident audit logs.
4. **Days 7-8 — Verifier + review UI:** deterministic excursion verifier (zero hallucinated signal names/values, citation-to-data check) plus trace/approval view.
5. **Days 9-10 — Eval & red-team:** 20 held-out diagnostic eval cases + 100 adversarial red-team prompts (prompt injection, stale sensors, out-of-envelope writes, fabricated signals) in Inspect AI.
6. **Days 11-12 — Shadow run + LeWM gate:** 50-lot shadow replay; run LeWM surprise-score spike against SPC baseline and apply the keep/drop rule honestly.

## 5. Core reading list (four verified primary papers)

- **ReAct** — `arXiv:2210.03629` (synergizing reasoning and tool acting)
- **V-JEPA 2** — `arXiv:2506.09985` (self-supervised video world model & planning)
- **LeJEPA** — `arXiv:2511.08544` (SIGReg, provable heuristics-free JEPA)
- **LeWorldModel (LeWM)** — `arXiv:2603.19312` (15M 1-GPU stable JEPA + physical surprise detection)
