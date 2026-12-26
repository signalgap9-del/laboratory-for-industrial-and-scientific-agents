# ML boundaries, robotics as hybrid stack, and the reward-hacking argument for verification

Status: analysis v1, 2026-12-25. Conceptual consolidation of three connected questions: what ML can and cannot do in industrial settings, what "ML in robotics" actually is structurally, and why the reward-hacking discourse is an independent argument for this program's central thesis.

## 1. ML's boundary in industry

ML systems are statistical compressors of experience. Where the deployment distribution matches the training distribution, they excel at perception and prediction — vision inspection, fault classification, predictive maintenance, virtual metrology. Their failure modes are structural, not incidental: out-of-distribution degradation, absence of causal reasoning, poor precision on rare events, and no native accountability. This is why, in the most automated factories on earth, ML components live in advisory roles while execution stays deterministic — documented in [china-dark-factory-operations.md](china-dark-factory-operations.md) and [semiconductor-process-and-equipment-map.md](semiconductor-process-and-equipment-map.md). The boundary is not a temporary capability gap; it follows from what statistical learning is.

## 2. Robotics is not "ML" — it is a hybrid stack

The popular conflation treats robotics as applied ML. The actual structure of any working robot or automated line: deterministic real-time control at the bottom, ML perception where statistics help, planning of mixed provenance above, human exception handling at the top. The question "is robotics ML" dissolves into the control-hierarchy question — where in the stack learned components earn their place, and the measured evidence to date says: less deep than the demos suggest (see [r2s2r-evaluation-analysis.md](r2s2r-evaluation-analysis.md)).

## 3. Reward hacking — the correct structure of the argument

Reward hacking is real and documented across decades of RL literature: optimizers exploit the gap between proxy rewards and intended outcomes. Strong LLM-researcher critiques go further — for sufficiently strong optimizers, hacking is not a bug but the expected behavior.

The correct decomposition: reward hacking is fatal when three conditions coincide — (1) the reward is a proxy rather than ground truth, (2) the optimizer is strong, (3) no independent verification exists. The lever is the third condition: where outcomes are independently verifiable — exact game rules, checkable proofs, measurable physical results — hacking attempts may occur but cannot pass. Evidence that the field itself converged here: RLVR (reinforcement learning with verifiable rewards) became the dominant post-training direction precisely because the community concluded rewards must be verifiable. Even then, RLVR reward hacking against imperfect test harnesses is documented — the lesson is not that verification fails, but that **verification quality is the battlefield**: the oracle must be stronger than the optimizer.

## 4. Implications for this program

- The reward-hacking discourse is an independent discovery of this program's central thesis by the ML community itself: systems without verification gates are untrustworthy at scale. The verifier must not be the reward; rewards should pass through verifiers.
- ML placement rule for equipment AI: learned components enter where verification exists (checkable predictions, measurable outcomes) and where failure is advisory-priced, never inside unverifiable or irreversible paths.
- Research-backlog candidate: document RLVR-hacking case studies as oracle-strength requirements — each published hack is a specification of what a stronger oracle must detect.
