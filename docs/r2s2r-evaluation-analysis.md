# InSpatio-R2S2R — reproduction evidence and transfer analysis

Status: analysis v1, 2026-12-25. Records what R2S2R verifiably is, what this program reproduced CPU-only on GCP the same day, what was not verified, and what transfers to equipment-AI evaluation. Primary sources and measured outputs only.

## 1. Verified facts

- **2026-12-14** — arXiv 2612.21930 published. InSpatio is an affiliation of Guofeng Zhang (INTACT author): same research lineage as the INTACT line of world-model policies. Codebase Apache-2.0, full evaluation harness public. 1,218 object packages under CC BY 4.0. Dataset format LeRobot v2.1.
- Real-robot results (paper Table 3, 88 trials): π0.5 — 92.0% ID / 88.6% environment-OOD / 80.0% object-OOD. INTACT — 80.7% / 43.2% / 50.0%. Code-as-Policy — 81.8% / 59.1% / 52.5%. The Code-as-Policy controller is training-free: written by a coding agent (Qwen4-Max) against the MuJoCo backend.
- The repository's own README records: **the original retail policy failed its acceptance gate** and was "eligible only for a supervised trial bundle after the required safety checks." The real-robot numbers are therefore supervised-trial results of a gate-failing policy — disclosed in the open, which is itself evidence of serious evaluation culture.
- Repo roadmap (verified 2026-12-25): INTACT integration/training code still TODO. The learned policy remains non-reproducible even inside its own ecosystem.

## 2. Reproduction evidence (2026-12-25)

CPU-only, no GPU: GCP 8-vCPU instance, Python 3.12, `MUJOCO_GL=osmesa`. Two public pipelines run end-to-end:

| pipeline | result | gate |
|---|---|---|
| Desktop quickstart — synthetic 6-joint arm, classical articulated policy | episodes 2/2, subgoals 4/4, safety 100% | PASSED, 5/5 acceptance checks |
| PiPER dual-arm workcell — `qwen_pickbin.py` reference policy, obj_000022/obj_000010, left/right lanes | episodes 4/4, subgoals 12/12, safety 100%, mean episode 3.37 s sim time | PASSED, 6/6 acceptance checks |

Machine-readable scorecards preserved locally: `~/dev/r2s2r-evidence/20261225T143411Z_dev_articulated_classical.json`, `20261225T144131Z_dev_qwen_pickbin.json`. Scorecards embed contract and backend SHA-256 hashes — replay does not require the network or original assets.

### Scope boundary — what this does not verify

- The public example is 2 objects × 4 episodes; the original experiment was 22 products × 220 development cases. The repo itself states the public example's scores "do not reproduce the report or qualify the controller for hardware."
- The original experiment's XML assets are private (installed "from a local copy in a separate checkout"). The 81.8% hardware figure is untested — no hardware here, and no access to their full harness configuration.
- The public example supplies no sealed split; the hidden-test discipline could not be exercised against the authors' own sealed cases.
- INTACT (the learned policy) was not run at all — integration code does not exist publicly.

## 3. Evaluation-architecture decomposition

The harness is, structurally, an applied instance of this program's verifier pattern:

1. **Task contract bound by hash.** `validate` binds `task_contract.yaml` to the backend by SHA-256 before any run — the evaluation cannot silently drift from its specification.
2. **Physics audit before policy evaluation.** `audit-assets` loads the MJCF and reports degrees of freedom, actuators, geoms, cameras (`nq=16, nv=16, nu=14, ngeom=100, ncam=3` for the PiPER workcell) — assets must be physically consistent before any episode counts.
3. **Dev/sealed split with hidden judge.** Development cases are visible; acceptance requires passing a sealed split the policy author cannot tune against.
4. **Acceptance gate with per-regime breakdown.** Pass rates are reported per regime (left/right lane), not only in aggregate — a policy cannot hide a weak regime inside a strong mean.
5. **Statistical honesty enforced by the tooling.** The validator warns that 2 seeds per regime forces a 2/2 requirement for a ≥90% claim and recommends ≥10 seeds in sealed regimes — small-sample inflation is a first-class error, not an afterthought.
6. **Freeze workflow.** Passing configurations are frozen with their hashes; the audit trail is machine-readable end-to-end.

## 4. Analysis against this program's theses

### Validated

- **Agent-written deterministic control is a real competitive mode.** In the authors' own strongest evidence, a training-free controller written by a coding agent matched the learned 18M policy in-distribution (81.8% vs 80.7%) and beat it under environment shift (59.1% vs 43.2%). This is external, measured support for the control-hierarchy position: the default should be verifiable deterministic control, with learned components admitted only where they measurably win. Note the symmetry it also imposes: in narrow tasks the learned-policy advantage was thin — any future learned-control claim in this program must clear the same comparison against an agent-written baseline, or it is not evidence.
- **The verifier pattern is how serious teams actually ship.** Contract hashing, sealed splits, per-regime gates, frozen artifacts — independent convergence from a group whose incentives are publication-grade credibility. LISA's design is not idiosyncratic; it is the emerging standard shape of trustworthy evaluation.
- **Gate failure must be publishable.** They ran hardware with a gate-failing policy — but labeled it supervised, disclosed the failure, and bounded the claim. Honesty lived in measured claims, exactly the FieldCraft rule.

### Not validated / open

- The learned policy's promised advantage remains unproven in public: integration TODO, no training code, no reproducible path. The "world models replace scripting" direction is currently behind the "agents write the control" direction in verifiable evidence.

## 5. Transfer to semiconductor-equipment AI

The manipulation task itself does not transfer — equipment operations are not pick-and-place. (Wafer-handling robots exist inside tools, but their motion control is the equipment maker's firmware domain, not the operations-AI layer.) What transfers is structural:

1. **The evaluation harness pattern is domain-independent.** Frozen fixtures, sealed splits, per-regime gates, hash-bound contracts — equipment AI needs exactly this shape over multivariate equipment-trace fixtures (FDC/PdM/RUL evaluation) before any model output touches a production tool. The sealed-split discipline is the difference between evaluation and self-deception, in any domain.
2. **real2sim2real maps to replay/digital-twin evaluation.** A dark factory cannot trial-and-error on production equipment. R2S2R's answer — build a validated offline replica, gate everything there first — is the only safe deployment path, and it is the same path this program documented for solver-verified recipe/parameter adjustment: offline verification against operating envelopes before execution. For equipment, the "sim" is not rigid-body physics but reduced-order process models plus recorded-trace replay — a harder fidelity problem, and an open one.
3. **Physics-validated asset packs → validated trace corpora.** Their 1,218 audited object packages are the manipulation equivalent of what equipment AI needs in sensor traces: curated, license-clean, physically validated fixtures with hashes. Nobody has built that corpus for semiconductor equipment operations; it is an unowned leverage point.
4. **Agent-written control as baseline discipline.** Before any learned component ships in an equipment loop, the baseline to beat is an agent-written deterministic/solver-backed controller — because in the strongest public comparison available, that baseline is what won.

### Adopt / adapt / reject

- **Adopt** — the scorecard-and-gate architecture as reference evidence: LISA's contract/evidence format and R2S2R's run artifacts are the same species; cross-reading both validates the shared pattern.
- **Adapt** — real2sim2real staging into replay-verified offline evaluation for equipment agents (fits research-backlog directions on trace fixtures and solver-verified adjustment).
- **Reject** — citing manipulation benchmarks as evidence for equipment-domain claims; the transfer is architectural, not empirical.
- **Research-backlog candidate** — express an R2S2R-style evaluation inside LISA's contract format as a generality check: if the contract schema can encode a manipulation gate without modification, the format is domain-independent as designed.
