# Verification spectrum for agentic systems + open-source ontology landscape

*Research notes, December 2026. Sources are primary (project repos, arXiv,
engineering blogs), date-stamped where claims depend on recency. Complements
`industrial-ontology-agent-design.md` — that document covers what the ontology
is; this document covers how agent writes are verified, and the maturity of
the open-source implementations of the pattern.*

## 1. The verification spectrum — five rungs, strictly increasing strength

Every technique below answers the same question — *does this artifact satisfy
its specification?* — at a different cost and coverage level. The engineering
mistake is treating them as competitors; they are a ladder.

| Rung | Technique | What it actually checks | Cost | Failure mode it cannot catch |
|---|---|---|---|---|
| 1 | Static types (pyright strict, Pydantic boundaries) | Shape correctness at module boundaries | Near-zero, compile-time | Any behavioral invariant |
| 2 | Database constraints (FK, CHECK, EXCLUDE, optimistic version locks) | Invariants that hold across ALL writers, including ones bypassing the app | One-time schema cost | Anything spanning multiple tables in time (sequence bugs) |
| 3 | Property-based testing (Hypothesis `RuleBasedStateMachine`) | Invariants under random interaction sequences, with automatic minimal counterexample shrinking | Hours of CPU, one-time model investment | Needle-in-haystack configurations the random search never hits |
| 4 | SMT solving (Z3) | Universal correctness over bounded constraint spaces (scheduling, configuration validity, overlap/gap freedom) | Encoding effort; solver seconds | Unbounded recursive state transition logic |
| 5 | Proof assistants (Lean 4) | Machine-checked mathematical proof over ALL inputs, including infinite spaces | Weeks of specialist effort per core module (LLM-assisted: less, but not free) | Nothing within its model — but the model itself can be wrong, and the trusted base (spec + kernel) must be audited |

**Design decision**: LISA domain packs default to rungs 1–4. Rung 5 is a
research frontier for small stable cores only (see §4).

## 2. Hypothesis `RuleBasedStateMachine` — the workhorse

Stateful property-based testing: declare the operations of the system as
rules, declare invariants, and the engine generates thousands of random
operation sequences, then **shrinks** any failure to a minimal reproducing
sequence. Two properties make it the highest-ROI verification tool in the
Python ecosystem for stateful business logic:

1. **Sequence coverage** — humans write tests for sequences they can imagine;
   the interesting bugs (rollback-after-commit, cancel-twice, stale-draft
   resurrection) live in sequences nobody imagined.
2. **Shrinking** — a 200-step random failure is automatically reduced to a
   4-step reproducer. The oracle output is directly actionable.

### The shadow-model technique

The strongest pattern for verifying a complex real implementation (SQL
queries, caches, transaction logic): write a deliberately simple, obviously
correct in-memory reference model alongside it, drive both with the same
generated operation sequences, and assert state equivalence after every step.
Divergence localizes the bug to the real implementation. This is differential
testing with a generated oracle — the same architecture the formal-methods
community uses (Cedar, see §4), without the proof.

### Honest limits

- **Random search is not exhaustive search.** A constraint violation that
  occurs in exactly one point of a 2^30 configuration space will not be found
  by sampling. That is rung 4's job.
- **Single-threaded semantics.** `RuleBasedStateMachine` executes rules
  sequentially; interleaving race conditions (TOCTOU, double-spend under
  concurrency) are invisible. Concurrency defects need database-level
  serialization guarantees plus dedicated parallel stress tests.
- **Throughput.** Against a real Postgres backend, a few hundred steps/second
  versus tens of thousands in-memory. Mitigate with tmpfs Postgres and
  per-test savepoint rollback.

## 3. Z3 — exhaustive search over bounded configuration spaces

Where Hypothesis samples, Z3 *proves absence of counterexamples* within the
encoded space. The reusable pattern for any validity/overlap/allocation
problem:

1. Encode the entity's applicability conditions as boolean constraints over
   a bounded integer/finite-domain space (serial ranges, dates as epoch ints,
   option enums as bounded integers).
2. Assert the global validity constraints of the configuration space.
3. Ask the inverted question: *does there exist any valid configuration for
   which the invariant fails?* (e.g. zero applicable items where exactly one
   is required, or two where one is allowed).
4. `unsat` = mathematically exhaustive verification over the encoded space;
   `sat` = the solver returns the exact counterexample assignment, which is
   directly consumable by an agent as a repair hint.

Two implementation rules that generalize:

- **Store conditions as data, not code.** Applicability conditions belong in
  the database as a small JSON AST; a single recursive translator (~15 lines)
  compiles them to solver expressions. New rules then never touch solver code.
- **The counterexample is the product.** A bare pass/fail oracle wastes the
  solver; the counterexample assignment is what closes the agent
  self-correction loop.

## 4. Lean 4 — what it mathematically is, and the December 2026 landscape

### The mathematical core, in one paragraph for engineers

Lean 4 rests on the **Curry–Howard correspondence**: propositions are types,
proofs are programs, and proof-checking is type-checking. A statement like
"for all inputs x, invariant I holds" is written as a dependent function type
`∀ x : Input, Invariant x` — a type whose inhabitants are exactly the proofs.
The kernel (a few thousand lines, independently reimplemented as `nanoda`)
checks proof terms against a small trusted logic (calculus of inductive
constructions). Because checking is decidable and mechanical, **a proof that
compiles is correct regardless of who or what wrote it** — which is the exact
property that makes LLM-generated proofs trustworthy: the generator can be
unreliable because the checker cannot be fooled. `sorry` (proof holes) and
custom axioms are detectable and auditable (`#print axioms`).

The practical workflow inverts classical formal methods economics: the human
writes/reviews only the *statement* (3–5 lines, essentially a type signature),
the LLM produces the *proof* (potentially hundreds of lines, never read by
humans), and the kernel arbitrates. This is **statement–origin separation**:
spec authorship and proof authorship are physically distinct trust domains.

### Landscape audit (December 2026, from live sources)

| Project | What it does | Maturity verdict |
|---|---|---|
| `google/anneal` | Compiles Rust (via MIR) into Lean 4 and generates verification conditions; LLM fills proofs; `sorry`/axiom auditing; statement–origin separation enforced | Alpha. Database/network-free pure slices only. Demonstrates the trust architecture more than production readiness |
| `SeQLean` / `siddhartha-gadgil/LeanDatabase` (arXiv 2611.33181, Oct 2026) | NL2SQL verification by *proof challenge*: LLM writes the same query two ways, Lean proves/disproves equivalence over all databases; failures yield auto-generated counterexample databases | Research prototype. Set semantics only — no NULL three-valued logic, no bag semantics, no concurrency |
| `pb64-lean/lean-pgx` | PostgreSQL DDL → Lean 4 types + proof-producing validation code, generated by replaying migrations against a scratch instance | Pre-release; self-declared gaps in transactions/concurrency/full query semantics |
| `evelynmitchell/sql_equiv` | SQL parser + static core + query equivalence prover in Lean 4 (Spider benchmark parse coverage) | 0.0.1-alpha |
| Cedar precedent (AWS) | Only the ~200–400 line pure authorization core is formally verified; production Rust is validated against the model by **differential testing** — same inputs, both implementations, outputs must agree | The proven-in-production pattern: proof + differential testing of a small stable core, not whole-application verification |

### Design decision — where Lean fits in agentic industrial software

1. **Never rewrite to adopt.** If a Rust core is verified and consumed through
   PyO3 (the pydantic/polars pattern), the verification survives because the
   artifact is unchanged. Any manual port voids the proof.
2. **The unit of proof is the small pure core**: state machines, permission
   arithmetic, conservation calculations — the modules that are stable,
   dependency-free, and catastrophic when wrong. I/O, orchestration, and
   integration remain in the host language under rungs 1–4.
3. **SQL equivalence verification (SeQLean pattern) is the nearest-term
   practical use**: a sidecar oracle for agent-generated SQL — prove two
   formulations equivalent, or return a counterexample database. No golden
   answer required.
4. For everything else, **Hypothesis + Z3 is the correct substitute**, and the
   substitution is legitimate, not a compromise: see §5.

## 5. Hypothesis instead of Lean — when the substitution is sound

The honest comparison:

| | Hypothesis | Lean 4 |
|---|---|---|
| Guarantee | Statistical: no counterexample in N sampled sequences | Mathematical: no counterexample exists, ever |
| Where the guarantee lives | The test oracle + the sampling distribution | The spec statement + the kernel — both small and auditable |
| Cost to adopt | Days, in the host language, against the real implementation | Weeks+, requires a parallel formal model of the core |
| LLM-cheat resistance | Strong: random sequences cannot be hard-coded around | Absolute: kernel cannot be deceived |
| Failure output | Minimal reproducing execution (shrink) | Proof obligation that does not close |

The substitution is sound when the failure cost is *operational* (a bug is
expensive but fixable) and unsound when it is *catastrophic and silent*
(conservation of money, authorization logic). Practical rule: for modules in
the second category, the intermediate step before any Lean investment is the
**Cedar pattern without the proof** — a pure reference implementation plus
Hypothesis differential testing against production code. This delivers most
of the defect-catching power at a fraction of the cost, and the reference
implementation is exactly the artifact a future Lean effort would formalize.

## 6. Agent write-safety: the propose–verify–approve–commit pattern

Independent of verification rung, write-capable agents converge on the same
transactional skeleton (this is the operational core of the Foundry Action
Type, and of every serious open-source clone below):

1. `propose()`: input validation (schema) → precondition checks (state machine,
   permissions) → deterministic verifiers (constraint solvers, domain checks) →
   compute the diff → persist as a **draft**, never touching source tables.
2. Human or policy approval operates on the diff, not the intent.
3. `commit()`: re-verify preconditions (the draft may be stale — state moved
   while approval was pending) → apply in a single transaction with optimistic
   version guards → audit log + event outbox in the same transaction.

Non-negotiables: the framework core is frozen to agent authors; agents are
exposed only `propose()`; `commit()` is reachable solely through the approval
path; every mutation carries a state-and-version guard at the database level
as defense in depth. An action implementation is incomplete without tests for
the four rejection paths: immutable-state input, verifier failure, stale
draft, and permission denial.

## 7. Open-source ontology platform landscape (December 2026)

A 2026 wave of projects now implements the Foundry Ontology pattern
(objects + links + actions + generated SDK + MCP exposure). Verified by live
search, December 2026:

| Project | License / stack | What it implements | Assessment |
|---|---|---|---|
| `ebragas/ontos` | Apache-2.0 / PostgreSQL 17 + Node | Object/link types, rule- and function-backed actions, submission criteria, optimistic concurrency, append-only edit history, MCP endpoint, compatibility with Palantir's Apache-2.0 OSDK client packages | Closest fit to a Postgres-centric stack; the OSDK-compatibility decision is architecturally notable |
| `syzygyhack/open-foundry` | Apache-2.0 / GraphQL + YAML + CEL | Schema declares object/link/action types; compiles into API surface, preconditions/effects, authorization, transactional pipeline, audit | Most rigorous compilation architecture; explicitly pre-1.0, unaudited |
| `shinydrift/loom-ontology` | YAML → Apache Iceberg | One YAML spec compiles to DDL, query resolver, action runtime, and auto-registered MCP tools | The "declare once, generate four surfaces" pattern in its purest form |
| `HelixDB/helix-foundry` | Apache-2.0 / HelixDB graph | Agent-drafted ontology over connected data sources, RBAC, provenance-scoped visibility, MCP | Read/exploration-centric; writes not the focus |
| `pkupt/Ontic` | FastAPI + DuckDB | Broad minimal replication incl. object-set SQL pushdown, OSDK generation, simple app builder | Demonstrates the pushdown principle — never pull tables into memory, compile object queries to parameterized SQL |
| `gura105/operational-ontology` | MIT / TypeScript | Minimal readable reference: two legacy systems integrated, actions refuse invalid writes, write-back to system of record, ontology-owned state survives re-indexing (the edit-overlay property) | A learning resource, deliberately not a framework — the fastest way to internalize the pattern |
| NVIDIA `auto-ontology` | Apache-2.0 | Automatic ontology construction over existing schemas; **read-only MCP tools** | The read-only boundary is a design statement: free-form analysis yes, writes no |

### Maturity verdict

All of the above are 2026-era, small-team or single-author, pre-1.0 projects.
None carries Palantir's operational hardening (multi-tenant scale, security
accreditation, decades of edge cases). The correct consumption mode:

1. **Adopt patterns, not platforms.** The durable ideas — declare-once schema
   compilation, submission criteria, edit overlay (never mutate source
   tables; layer ontology-owned state on top), SQL pushdown, counterexample-
   returning verifiers, propose/commit split — are each implementable in a few
   hundred lines on a Postgres + Python base.
2. **The read/write boundary is the trust boundary.** Read paths may be
   auto-generated and agent-flexible; write paths must be pre-declared,
   verifier-gated, and approval-gated. Every mature-looking project in the
   landscape independently converges on this line.
3. **Edit overlay is the most underrated mechanism.** Keeping operational
   writes as an overlay over batch-refreshed source data solves
   re-indexing survival, clean rollback, and audit in one move — and costs
   little more than disciplined table separation.

## 8. Where this lands for LISA

- LISA's verifier contract already treats correctness as
  implementation-independent evidence; the rungs of §1 are a menu of oracle
  strengths a domain pack can cite per invariant.
- The counterexample-as-product principle (§3) and the shrink-to-minimal
  reproducer (§2) are the same idea in two rungs: **an oracle that cannot
  explain its failure location is half an oracle**.
- The ontology landscape validates the control-plane wedge: nobody in the
  open-source wave ships verified evaluation of agent write behavior; they
  ship the substrate. Evaluation of what agents *do* on that substrate
  remains open — that is the laboratory's position.
