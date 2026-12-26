# Global and Chinese Semiconductor-Equipment AI Agent Ecosystem

**Date:** 2026-12-26
**Status:** Verified primary-source & license-audited ecosystem map (no unverified runtime claims)
**Related:** [docs/fab-buyer-shift-and-ecosystem-signals.md](fab-buyer-shift-and-ecosystem-signals.md), [docs/frontier-build-stack-and-trace-agent.md](frontier-build-stack-and-trace-agent.md), [docs/iiot-data-plane-and-faction-analysis.md](iiot-data-plane-and-faction-analysis.md), [docs/openhal-and-hardware-agent-ecosystem.md](openhal-and-hardware-agent-ecosystem.md), [docs/vertical-integration-and-edit-stack.md](vertical-integration-and-edit-stack.md)

---

## 1. Executive Summary

Scanning both global and Chinese open-source, commercial, and academic ecosystems as of December 2026 shows a sharp split across layers:

1. **Protocol-to-MCP connectivity is already open-sourced and rapidly commoditizing** — led surprisingly aggressively by Chinese and independent engineers wrapping `SECS/GEM`, `OPC UA`, `MTConnect`, `Sparkplug B`, and `PLC` drivers into MCP tool servers (`twin-data-collector`, `iaiops-fab`, `secs-gem-host`, `secsgem-mcp-server`).
2. **Independent verification and write-path safety remain the primary open gap.** Most open connectors either expose raw writes without an authorization/envelope kernel or stop at read-only telemetry browsing.
3. **The strongest external validation of LISA's Prover–Verifier separation arrived from Google + Micron (`arXiv:2612.19555`, 2026-12):** pairing an ADK-based Prover agent with an independent Verifier running deterministic statistical tests (ANOVA, control charts, correlation, chi-square) achieved 99.2% tool / 98.9% sensor RCA accuracy with **zero false alarms across 818 nominal lots** on a 1,000-lot synthetic benchmark.

---

## 2. License-Audited Open-Source Catalog (China & Global)

*License audit completed from primary GitHub / registry listings before any code reuse consideration.*

| Project | Origin / Maintainer | License | Scope & Architecture | Critical Gap / LISA Verdict |
|---|---|---|---|---|
| **`agentthink/twin-data-collector`** | China (open source) | **Apache-2.0** | 40 industrial protocol drivers (`SECS/GEM`, `MTConnect`, `Sparkplug B`, `OPC DA/UA`, Fanuc CNC, PLC) + 50 atomic MCP tools (`add_device`, variable CRUD, live query, start/stop). | **Reference only for protocol drivers.** Explicitly ships without auth/encryption/safety kernel; exposing live write/control tools directly to an LLM is unsafe. |
| **`industrial-aiops/iaiops-fab`** | China (MIT, Nov 2026) | **MIT** | Fab-specific MCP + Claude Skill (`pip install iaiops[fab]`). Explicitly separates MES-facing `SECS/GEM (HSMS)` from internal PLC control (`OPC UA / S7 / Modbus`). **Strictly read-only** with bounded sampling (`opcua_subscribe_sample`). | **Adopt architectural pattern.** Clean read-only split between MES-facing GEM and equipment-internal OPC UA/PLC prevents role confusion and subscription deadlocks. |
| **`jungyoseok/secs-gem-host`** | Independent (Sep 2026, Node ≥20) | **MIT** | Open-source SECS/GEM host conformance engine: 10-step SEMI E30 startup + 6 E30 state-rule checks (S1F1/S1F0, S2F41 HCACK 2 before S1F17), JSON scenarios, native MCP server. | **Strong candidate for test/conformance oracle.** Directly aligns with LISA's deterministic contract/conformance verification model. |
| **`seikaikyo/secsgem-mcp-server`** | Independent (Mar 2026, Python) | **MIT** | 10-tool MCP wrapper over `go-factory-io` REST API: SV/EC read & update, alarms, RCMD (`START/STOP/ABORT/PP-SELECT`), ProcessJob, FOUP carrier ops, SEMI E191 security status. | **Reference schema only.** Directly exposes `set_equipment_constant` and `execute_command` without an independent envelope/grant kernel. |
| **`Shivamckaushik/SemiFA`** (`arXiv:2604.13236`) | IIT Jodhpur (Apr 2026) | **MIT** | 4-agent LangGraph failure-analysis pipeline fusing DINOv2 + LLaVA-1.6 defect images with `SECS/GEM` telemetry + Qdrant retrieval (`SemiFA-930` dataset). Source-reported ablation: multi-modal fusion adds +0.86 (1–5 scale) over image-only, with **equipment telemetry as the more load-bearing modality**. | **Verify telemetry-fusion pattern.** Confirms equipment traces carry higher diagnostic signal than isolated images; GPT-4o-judge ablation is non-deterministic and needs deterministic oracle grounding. |
| **`aitomatic/semikong`** (`arXiv:2411.13802`) | AI Alliance / Aitomatic / Tokyo Electron | **MIT** | Semiconductor domain LLM (Llama 3.1 70B base) paired with an explicit `ontology/` knowledge-graph layer aimed at SEMI standards alignment. | **Reference for ontology taxonomy.** Model base (Llama 3.1 era) is dated relative to late-2026 open weights, but pairing domain ontology + model remains structurally sound. |

---

## 3. Chinese Commercial & Academic Industrial-Agent Landscape

### 3.1 Commercial Fab / Process-Industry Platforms (Vendor-Reported)

- **Getech (格创东智, TCL-affiliated semiconductor CIM vendor) — `CIM AI Foundation` (2025-09):**
  - Reframes traditional CIM (MES, EAP, MCS, YMS, APC, FDC) from "designed for human operators" to "role-based multi-agent middle platform" (coordinator × worker agents).
  - Ships `章鱼 (Octopus) Agentic AI 3.0` (orchestration + AgentOps lifecycle), `GT Insights` (semantic-model-grounded NL-to-SQL yield RCA), `AI FDC`, and `小鲁班 AI Agent` (dual vector + graph DB knowledge engine with AR-glasses maintenance guidance).
- **SUPCON (中控技术) + Huawei (华为) — `1+2+N` Industrial AI Architecture (HC 2025-10):**
  - Pairs SUPCON's **TPT (Time-series Pre-trained Transformer)** and **HGT (Hyper Graph Transformer)** + software-defined Universal Control System (**UCS**) on air-gapped **Huawei Ascend (昇腾) / Kunpeng / OceanStor** on-premise hardware across continuous process industries (petrochemical, steel, smelting).
  - *Scope note:* Savings claims (e.g., 50–80% software investment reduction, 1–3% yield/profit lift) are vendor-reported marketing figures, not independently audited benchmarks.
- **IDC China Industrial AI Outlook (2026-10):** Projects Chinese industrial AI spending reaching RMB 280B by 2030 (52% CAGR, 2025–2030), emphasizing platformization and air-gapped on-premise deployment.

### 3.2 Academic Research (China & Global, 2025–2026)

| Paper | Institutions & Date | Core Mechanism | Source-Reported Result & Scope Limit |
|---|---|---|---|
| **Prover–Verifier RCA** ([arXiv:2612.19555](https://arxiv.org/pdf/2612.19555)) | **Google + Micron Technology** (2026-12) | Built on **Google ADK**. Prover agent hypothesizes root cause + writes analysis code; **independent Verifier** re-tests hypotheses on raw telemetry using **deterministic statistics** (ANOVA, control charts, correlation, chi-square) and returns `Accept / Reject / Challenge`. | 1,000 synthetic lots (25,000 wafers, 7 steps, 55 sensors; 182 injected faults): **99.2% tool / 98.9% sensor accuracy, 0 false alarms on 818 nominal lots** (injected-fault sensor accuracy 94.0% vs 87.9% single-pass baseline). *Limit:* Synthetic dataset, not live fab telemetry. |
| **SHARP** ([arXiv:2612.26161](https://arxiv.org/abs/2612.26161)) | Academic (2026-12-16) | LLM agent harness integrating an **Expert Skills Library (ESL)** and **MCP** to drive programmable laboratory instruments (IV/CV measurement, defect distribution, PBTI degradation) and build SPICE compact models. | Demonstrates end-to-end MCP hardware instrumentation on oxide-semiconductor transistors; lab characterization scope, not HVM fab equipment. |
| **VPEvolve** ([arXiv:2609.32473](https://arxiv.org/abs/2609.32473)) | Academic (2026-09-26) | Virtual Process Engineer harness + **Skill Bank** of measured engineering experience for computational lithography (OPC), with **frozen model weights** and commercial-tool evaluation loop. | FreePDK45 benchmark: mean max EPE reduced 18.294 → 5.361 nm (Poly) and 22.052 → 15.692 nm (Metal1) within 10 commercial-tool evals/case. Confirms **external verified Skill Bank + deterministic tool oracle** outperforms raw weight updates for small-budget engineering optimization. |
| **AgenticTCAD** ([arXiv:2512.23742](https://arxiv.org/abs/2512.23742)) | Academic (2025-12 / v2 2026-01) | Domain-fine-tuned model + multi-agent framework for TCAD simulation code generation and 2 nm NS-FET device optimization. | Meets IRDS-2024 specs in 4.2 h vs 7.1 days human baseline (simulation-only DTCO scope). |
| **ModelGen** (ACM TODAES, `10.1145/3736165`) | Academic (2025-10) | MLLM + model-specific RAG + visual MLLM judge for BSIM / ASM-HEMT compact-model parameter extraction. | +26.8%–33.1% pass@1/3/5 over base LLM; up to 168× speedup vs manual extraction. |
| **ALPG Equipment Code Gen** ([arXiv:2509.13055](https://arxiv.org/abs/2509.13055)) | Academic (2025-09) | Progressive Knowledge Enhancement (PKE) multi-stage prompting for low-level semiconductor tester language (ALPG). | +11.1%–15.2% exact match over second-best prompting baseline on industrial ALPG dataset. |
| **ALD Reactor Discovery** ([arXiv:2509.26201](https://arxiv.org/html/2509.26201)) | Academic (2025-09) | LangGraph tool-calling agents probing a black-box Atomic Layer Processing reactor simulation (`awwerbro/ALDReactor`). | Demonstrates autonomous experimental probing and highlights path-dependence in discovery. |

---

## 4. Architectural Synthesis for LISA

### 4.1 Three Convergent Design Patterns

1. **Two-Interface Equipment Separation (`iaiops-fab`):**
   Every semiconductor tool exposes two distinct interfaces — host/MES-facing `SECS/GEM` (HSMS) and internal PLC/controller telemetry (`OPC UA / S7 / Modbus`). Mixing them inside one undifferentiated tool surface blurs authority boundaries.
2. **Prover–Verifier Separation (`Google + Micron 2612.19555`):**
   Single-pass LLM reasoning degrades on long equipment telemetry and cannot audit its own causal claims. Separating hypothesis generation (Prover) from deterministic statistical verification (Verifier running ANOVA, SPC control charts, correlation, chi-square against raw traces) is the exact mechanism that drove false alarms to **0 / 818** on nominal lots.
3. **Measured Skill Bank Without Weight Retraining (`VPEvolve 2609.32473` + `SHARP 2612.26161`):**
   In expensive physical/commercial-tool loops (10 evaluations per case), recording evidence-linked judgments in a curated Skill Bank / Expert Skills Library yields steep gains while keeping model weights frozen — complementing LISA's offline post-training loop rather than requiring online fine-tuning.

### 4.2 Adopt / Verify / Avoid Table

| Verdict | Target | Rationale |
|---|---|---|
| **Adopt** | Google + Micron Prover–Verifier RCA pattern (deterministic statistical verifier: ANOVA / SPC / correlation / chi-square returning `Accept / Reject / Challenge`) | Directly maps onto LISA's Trace-Agent Studio verifier layer; zero-false-alarm discipline on nominal lots. |
| **Adopt** | `iaiops-fab` read-only + GEM-vs-OPC-UA two-layer separation + bounded sampling | Clean security and reliability hygiene for fab MCP servers. |
| **Verify** | `jungyoseok/secs-gem-host` (MIT) E30 startup/state conformance engine | Lightweight deterministic conformance oracle for SECS/GEM equipment fixtures. |
| **Verify** | `VPEvolve`-style evidence-linked Skill Bank over verified traces | Low-cost adaptation complement before committing to SFT/DPO checkpoints. |
| **Reference only** | `twin-data-collector` (Apache-2.0), `secsgem-mcp-server` (MIT), `SemiKong` `ontology/` (MIT) | Useful protocol/driver and taxonomy references, but must never be deployed with raw write tools exposed outside a fail-closed safety kernel. |
| **Avoid** | Direct unguarded LLM write access to `set_equipment_constant` / `execute_command` / PLC coils; trusting vendor marketing ROI figures without held-out evaluation | Violates LISA's control-hierarchy and independent-verification invariants. |

---

## 5. Primary Sources

- **Google + Micron Prover–Verifier RCA:** Ghosh, K., Arora, A., Velez, C., Reddy, N., Juraimi, H. A. B., & Ding, J. (2026-12). *A Multi-Agent Prover–Verifier Framework for Root Cause Analysis in Semiconductor Manufacturing.* [arXiv:2612.19555](https://arxiv.org/pdf/2612.19555).
- **SHARP:** *Toward Autonomous Semiconductor Device Research: AI-Driven Measurement, Modeling, and Analysis.* (2026-12-16). [arXiv:2612.26161](https://arxiv.org/abs/2612.26161).
- **VPEvolve:** *VPEvolve: A Self-Evolving Virtual Process Engineer for Computational Lithography.* (2026-09-26). [arXiv:2609.32473](https://arxiv.org/abs/2609.32473).
- **SemiFA:** Kaushik, S. C. (2026-04). *SemiFA: An Agentic Multi-Modal Framework for Autonomous Semiconductor Failure Analysis Report Generation.* [arXiv:2604.13236](https://arxiv.org/abs/2604.13236) · <https://github.com/Shivamckaushik/SemiFA> (MIT).
- **AgenticTCAD:** (2025-12 / v2 2026-01). [arXiv:2512.23742](https://arxiv.org/abs/2512.23742).
- **ModelGen:** Wei, Y., et al. (2025-10). *ACM TODAES*, DOI `10.1145/3736165`.
- **Open-source connectors:** `agentthink/twin-data-collector` (Apache-2.0), `industrial-aiops/iaiops-fab` (MIT), `jungyoseok/secs-gem-host` (MIT), `seikaikyo/secsgem-mcp-server` (MIT), `aitomatic/semikong` (MIT, `arXiv:2411.13802`).
- **Chinese commercial announcements:** Getech `CIM AI Foundation` (2025-09-19, `gtrontec.com`); SUPCON × Huawei TPT/HGT/UCS (2025-10-13, `supcon.com`); IDC China Industrial AI MarketScape coverage (2026-10-12, `eepw.com.cn`).
