# Verification Architecture: Type-Level Enforcement, Boundary Parsing, and CI Selection Algorithms

*Research notes consolidating the 2026-12 working-session findings. Companion to `industrial-ontology-agent-design.md` (what the ontology is) — this doc covers how its invariants are enforced and how the CI system verifies without wasting compute.*

## 1. The three-layer enforcement boundary — what goes where

Not all invariants are equal. The correct architecture assigns each invariant class to the cheapest layer that can actually enforce it:

| Layer | Invariant class | Equipment examples | Enforcement cost |
| --- | --- | --- | --- |
| **Compile time (types)** | structural/mathematical — true regardless of runtime data | units (mTorr vs Pa vs Torr), probability ranges [0,1], lot state machine (Waiting-Running-OnHold-Done), approval sealing, non-empty collections, marking lattice consistency | zero runtime cost; violations cannot exist in the codebase |
| **Runtime solver gate (SMT)** | data-dependent cross-object facts — knowable only at action time | *this* lot's recipe.tool_type matches *this* target tool; chamber capacity at this moment; process-order constraints across current WIP state | Z3 check per action proposal; milliseconds |
| **Physical/external** | real-world state | actual interlock circuits, hardware safety chain | outside software entirely — never trust software for life/equipment safety |

The design error to avoid: pushing class-1 invariants into class-2 runtime checks. Every `if p < 0 or p > 1: raise` inside the ontology is an admission that the type system was not used — and each such check can be forgotten at a new call site. Compile-time enforcement deletes the entire bug class, including at call sites nobody has written yet.

## 2. Type-level enforcement patterns (Rust-achievable today)

These patterns deliver 70-80% of refinement-type value without dependent-type languages:

**Refined values via newtype + private constructor.** `Prob` wraps f64, constructor validates once at the boundary, no public field access. After construction the value *carries its proof* — downstream guards need no re-checks.

**Typestate for object lifecycle.** `Lot<Waiting>` / `Lot<Running>` / `Lot<OnHold>` as distinct types; `reroute_lot(lot: Lot<Waiting>, ...)` accepts nothing else. Palantir Action validation moved from runtime functions into the type system. Invalid transition code cannot be committed — it does not compile.

**Units as phantom types.** `Pressure<mTorr>` cannot add to `Pressure<Pa>`; conversion is explicit `.to::<mTorr>()`. The Mars Climate Orbiter failure mode (lbf-s vs N-s — both floats, interface boundary, no error anywhere) is exactly the FDC pipeline failure mode: logs in mTorr, MES in Torr, vendor PLC in Pa, ML pipeline mixing scaled and raw. Rust: `uom`. Python: `pint` at minimum on ingestion.

**Capability sealing for the approval flow.** `Approved<A>` has a private constructor callable only from the human-approval module; `apply_action` requires `Approved<A>`, agents can only produce `Pending<A>`. Even a fully prompt-injected or buggy agent cannot forge approval — there is no code path that constructs it. This is the type-level version of the AIP demo propose/approve/apply structure, and the audit trail falls out free because approval has exactly one construction site.

**Marking as type-level clearance.** `Object<M>` viewable only through `Session<C>` where `C: Covers<M>`. Authorization cannot be forgotten in new features — reading the object without the session type does not compile.

## 3. Parse, do not validate — where integration effort actually goes

Type enforcement does not eliminate validation work; it concentrates it at exactly N boundary parsers (PLC ingest, MES API, agent JSON output, file import). Comparison:

- scattered validation: verification points = (data kinds x call sites) — combinatorial, in practice skipped everywhere
- boundary parsing: verification points = N input formats — linear, testable, fails loudly at the contamination source instead of days later downstream

Agent outputs are untrusted input by construction. Deserializing agent JSON into typed actions means hallucinated or injection-crafted parameters fail at the parser — the first line of defense before any solver gate.

Honest costs: typestate ergonomics (generics proliferation, error messages), schema-evolution weight (adding a state recompiles dependents), hiring pool. The 80/20: seal write paths, units, probability values, approval flow. Do not type every read-only display field. Solver gates remain forever necessary for data-dependent invariants — types do not replace Z3; they shrink what Z3 must check.

## 4. CI verification algorithms — anatomy of tangency-labs/solidcraft

SolidCraft (22.8k-star Rust CAD, MCP-driven) is the reference implementation of cost-optimal verification. Extracted from its ci.yml design comments:

**Cost-ordered gating.** Select checks (2 vCPU) then format/repo checks (4) then Clippy (8) then test shards (32). Heavy jobs wait for the cheap gate and are skipped when it fails. Verification spend is ordered by failure-probability-per-dollar.

**Affected selection (regression test selection).** `scripts/ci/affected.py` maps changed files to owning packages to reverse transitive closure over the dependency graph. Docs/packaging changes select nothing; lockfile/toolchain changes select the whole workspace. PRs test only what the diff can reach.

**Review-gated heavy CI.** Unlabeled PRs run only fast checks; approved-for-ci (post-review) unlocks the heavy suite. Capital control against spam/attack PRs. Pushes that only merge main into an already-passed change carry the previous result (`main_merge.py`) — no redundant reruns.

**Merge queue as the only complete verification point.** PR lanes are deliberately incomplete for speed; the merge queue runs the full suite on the exact commit combination that will land. `batch/**` branches implement manual batching: main plus one merge per PR, tested as a merge-group run.

**Warm cache inheritance.** Only main writes caches (sccache on sticky disks); every run starts from main's latest build and recompiles only crates differing from it plus dependents (`warm_target.py`).

**Oracle/reference separation.** Geometry kernels verified against analytic values and FreeCAD as an external oracle implementation. Oracle regeneration is manual (`freecad-oracle.yml`): regenerate, human reviews diff, commit. The oracle is never self-updating — exactly the frozen-regression-fixture rule in this repo.

**Test-integrity meta-rules.** A kernel change that edits existing test/golden lines requires a Test-change justification line in the PR. Performance regressions need a maintainer slowdown-accepted label, auto-removed when fixed. Weakening verification requires documented human sign-off.

**Fresh-merge testing.** Every PR job merges the PR onto today's main at checkout time, not GitHub's potentially hours-old `refs/pull/N/merge`.

### The batching mathematics

Merge-queue batch size n is a queueing optimization: expected cost `C(n) = T_ci * (1 + q(1-(1-p)^n)) / (n*(1-p)^n)` where p = per-change failure probability, q = re-run/bisection cost factor. Larger batches amortize CI but multiply blame ambiguity and re-run cost. Uber merge-queue analysis is the public reference. Below dozens of merges per day, GitHub merge queue or GitLab merge train suffices — Scion-class infrastructure is justified only at orders of magnitude more.

## 5. What LISA adopts

1. Fixture/oracle discipline already present — extend with the test-integrity meta-rule: any PR touching existing golden/reference values must carry a justification note; CI fails otherwise.
2. `scripts/affected`-style selection when the module count justifies it; until then the full suite is cheap enough — do not build selection machinery prematurely.
3. Type-level enforcement applies directly to the verifier-contract surface: verifier inputs/outputs typed with units and ranges; Approved sealing for any action that mutates environment state; boundary parsing for all agent-produced artifacts.
4. Merge queue on the GitHub repo once external contributors appear; before that, cost-ordered local gates encode the same ordering.

## 6. Open questions

- Whether Rattle-class dependently-typed compilation is real enough for production ontologies — unverified; the Rust patterns above capture most of the value today.
- Property-based testing (hypothesis-style) of action guards against random valid object graphs — promising for cross-object invariants without full SMT.
