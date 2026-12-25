# Chinese dark factories — verified operations reality and implications

Status: analysis v1, 2026-12-25. What Chinese lights-out factories verifiably are, how they actually run, what is marketing inflation, and what the reality implies for equipment-AI architecture. Dated sources throughout; company self-reported figures are labeled as such.

## 1. Verified facts

### Xiaomi Changping smartphone plant (the most-filmed "dark factory")

- 81,000 m², ~¥2.4B (~$330M), 11 phone lines plus automotive-electronics lines, 10M flagship phones/year nameplate capacity. Production start 2024-02-18; mass production announced 2024-07-08. Named a national-level smart-manufacturing benchmark enterprise. (Beijing Daily 2024-02; Yicai 2024-07)
- Xiaomi self-developed 96.8% of inspection/assembly/packaging equipment and **100% of the factory software**; 500+ patents filed. The plant brain is the Hyper Intelligent Manufacturing Platform (Hyper IMP): tens of thousands of sensors read equipment and product state in real time; the platform adjusts process parameters on detected anomalies. One aging-test room tests 2,400+ phones simultaneously. (Xiaomi statements, self-reported)
- **Automation rate is 81%, not 100%** — Xiaomi's own figure to visiting journalists (Bernama factory tour, 2025-12; Euronews visit, 2026-04). A 310 m line carries roughly **220 people** for inspection, exception handling, and quality management; some material loading and transfer remains manual. Most automation figures are self-reported, not independently verified.
- Claimed yield 99% vs a 98% industry standard (self-reported). Speed claims are inconsistent across sources: "one phone per second" (Lei Jun, 2024-07), ~3.15 s arithmetic from annual capacity, ~6 s per phone in 2025-12 reporting. Independent analysis (DarkFab, 2026-10) shows no single defined takt time reconciles all three — a slogan, not a measurement.
- Replication pattern: Yizhuang pilot plant (2019, 1M units/yr) was used to prove processes and equipment — dark floors monitored by 200+ HD cameras and 8,000+ sensors with a digital twin — then the validated pattern was scaled 10× into Changping. Xiaomi's own framing: companies that buy equipment can build factories; companies that own the factory software can replicate factories.
- EV plant (Yizhuang, production from 2024): one car every 76 s. Wuhan appliance plant (2025-12-11): one air conditioner every 6.5 s, "100% AI quality inspection" (company claims).

### Midea washing-machine injection-molding dark workshop (Jingzhou platform documentation)

- Parameter auto-optimization: 122 key process parameters stream to a cloud industrial brain; **random forest + LSTM** models plus numerical simulation search the takt-time/yield optimum; MES writes the chosen parameter set to machines in one action when a work order starts. Startup tuning dropped from 20+ minutes to 2 minutes; yield to 99.5% (vendor-reported). Notably: classical ML, not LLM agents — and the actuation path is deterministic (MES write), with the model in an advisory/optimization role.
- Rapid mold change 2 h → 15–20 min; robot deburring required four hardware tool generations to reach zero manual rework; packing crew 28 → 0; material-loading labor −75%; 5 AGVs serve 14 injection machines, inventory days −55% to 0.5.

### Valeo Shenzhen front-camera plant (WEF Global Lighthouse Network case)

- 42 fourth-industrial-revolution use cases including 14 advanced algorithms and fully automated lights-off workshops: AI-assisted troubleshooting, closed-loop optical and X-ray inspection, changeover optimization, cooling control. Reported outcomes: finished-goods defects −45.9%, lead time −34.5%, productivity +60.2%, unit energy −27.1% (Lighthouse program reporting). The stated leverage is orchestration: inspection data corrects the process before thousands of defective units are produced.

### Consinee cashmere plant (Stanford Political Review site visit, 2026-05)

- Six floors, 5,000+ tons of yarn/day, three employees visible — none on the floor. They sit in a monitoring room with 30 live feeds; when a line stops they reroute production to another line and call a mechanic. The human role is exception escalation, not operation.

## 2. Reality vs marketing — the decomposition

Independent practitioners and analysts converge on the same correction (datadeep.tech 2026; robofutur.com 2026; Chinese manufacturing-software CEO quoted by Singularity Dynamics: a fully dark plant "is just a superficial description"):

1. **Three different things share the label.** Continuous full lights-out operation (rare); limited unattended windows — overnight/weekend unmanned runs, staffed resets by day (the common real form); high automation with a small resident crew (not lights-out at all). Viral videos conflate all three.
2. **The binding constraint is integration reliability under unattended conditions**, not any individual technology. Robots, vision, AGVs exist everywhere; making them survive a night shift without a human is the hard part.
3. **Humans do not leave — they change layer.** Monitoring, exception handling, quality judgment, model training, maintenance, process improvement. Xiaomi's 81% with 220 people per line is the honest number; the hidden human layer grows more skilled as the floor gets darker.
4. **The moat is software ownership and replication capability**, not robot count. Equipment can be bought; the operating platform cannot.

## 3. What actually runs these factories — the stack as built

Observed consistently across cases, bottom to top:

1. **Sensor/data plane first.** Thousands to tens of thousands of sensors, laser-coded part identity for full traceability, digital-twin monitoring. The data plane precedes any intelligence layer.
2. **Deterministic execution.** Robots, conveyors, AGVs, MES-controlled parameter writes. No evidence anywhere of agents inside real-time control.
3. **Classical ML in advisory roles.** Vision inspection (the clearest AI win), parameter optimization with random forest/LSTM, predictive maintenance alerts, scheduling optimization. Models propose; deterministic systems dispose.
4. **Humans on exceptions.** Escalation hierarchy is explicit: line stop → monitor reroutes → mechanic called. Judgment-intensive work (failure investigation, process change decisions) remains human.
5. **Pilot-then-replicate scaling.** Validate at small scale with heavy instrumentation, then copy the validated whole — the same gate logic as R2S2R's dev→sealed→freeze.

## 4. Implications for equipment AI (this program)

### Validated

- **The control-hierarchy thesis is not a proposal — it is how the most automated factories on earth already run.** Models advise and optimize; deterministic systems execute; humans take exceptions. The dark-factory evidence base contains zero counterexamples.
- **The data plane is the leverage point.** Every documented success starts from dense sensing, part-level identity, and traceability — the same premise as this program's standards-first position (SECS/GEM/EDA). China's advantage is not AI exoticism; it is disciplined execution of exactly this substrate.
- **Verified-claim discipline is the differentiator in this discourse.** The takt-time incoherence and the 81%-vs-"no workers" gap show how unverified figures inflate. Measured claims with defined numerators — the FieldCraft rule — are what separate engineering from marketing.

### What the evidence does not support

- No evidence that LLM agents operate any dark-factory function today. The documented AI is classical ML in bounded advisory roles. The agent layer is, at present, unproven in production manufacturing — which is precisely why gated, verifiable evaluation (R2S2R pattern, LISA pattern) is the entry ticket rather than an optional extra.
- No evidence that full lights-out is the economic optimum even for leaders — the actual target state is high automation plus skilled exception-handling humans. "Dark" is a marketing compression of a hybrid reality.

### Positions adopted

- **The equipment-AI opportunity in dark factories is the advisory-to-verified-execution pipeline**: parameter optimization, predictive maintenance, quality correlation — exactly the FDC/PdM/recipe-verification shape — deployed through gates, not through agentic autonomy claims.
- **Human-role design is part of the architecture, not an admission of failure.** Exception escalation paths (reroute-and-call-mechanic) should be designed as first-class interfaces, because that is the proven terminal state even at 99%-yield automation.
- **Replication economics favor software ownership**: for equipment makers, the durable asset is the verified operational software layer on their machines — the thing that lets a validated line be copied — which is the layer this program's verification infrastructure serves.
