# Equipment time-series ML: how models are actually trained and used

Verified 2026-01-01. This document answers the concrete engineering question behind the equipment-operations direction: **how are fault detection (FDC), anomaly detection, tool wear, and remaining-useful-life (RUL) models over high-rate machine telemetry actually trained and deployed**, per the published canon. Every claim traces to a resolved primary source. Complements [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md) (fab-side production evidence), [cnc-equipment-agent-control-and-ontologies.md](cnc-equipment-agent-control-and-ontologies.md) (control boundaries), and [precision-machining-and-process-lines.md](precision-machining-and-process-lines.md) (the machining domain itself).

## 1. Where this literature actually lives

Equipment ML does not publish in ML venues (ICML/NeurIPS/ICLR), because its contribution is validated-on-equipment methodology rather than new learning algorithms. The canonical venues, each the top of its own field:

- **CIRP Annals: Manufacturing Technology**: the apex journal of manufacturing science. The 35-year tool condition monitoring canon lives here: Tönshoff et al. 1988 ([doi:10.1016/s0007-8506(07)60758-6](https://doi.org/10.1016/s0007-8506(07)60758-6)), Dornfeld & DeVries 1990 neural-network sensor fusion ([doi:10.1016/s0007-8506(07)61012-9](https://doi.org/10.1016/s0007-8506(07)61012-9)), Teti, Jemielniak, O'Donnell, Dornfeld 2010 ([doi:10.1016/j.cirp.2010.05.010](https://doi.org/10.1016/j.cirp.2010.05.010)).
- **Mechanical Systems and Signal Processing (MSSP)**: the apex journal of machinery diagnostics and prognostics. Field impact factor around 8, roughly double that of generalist megajournals such as Scientific Reports. Reputation hierarchies circulating in adjacent communities (materials, devices) that rank megajournals above MSSP reflect those communities' reading habits, not diagnostics-field authority.
- **IEEE Transactions on Semiconductor Manufacturing**: the home of fab-side FDC, virtual metrology, and run-to-run control, with mandatory industrial relevance.
- **IEEE Transactions on Automation Science and Engineering, IEEE Transactions on Industrial Informatics/Electronics, Reliability Engineering & System Safety, IJMTM**: the adjacent top tier for deployment-oriented work.

Venue is a weak quality proxy compared to validation evidence. The useful filter is: does the paper validate on real equipment data, across multiple conditions, with honestly reported failure modes. Glamour-tier venues carry their own replication pathologies; specialist journals review with practicing experimentalists. The canon below was selected on validation quality first and venue second.

## 2. The canonical pipeline

The reference structure for the entire field is Lei, Li, Guo, Li, Yan, Lin, *Machinery health prognostics: A systematic review from data acquisition to RUL prediction*, MSSP 2018 ([doi:10.1016/j.ymssp.2017.11.016](https://doi.org/10.1016/j.ymssp.2017.11.016), 2,700+ citations), from the Xi'an Jiaotong group that anchors machinery prognostics. The pipeline:

1. **Data acquisition**: sensor selection and placement, sampling-rate design, synchronization with process context (which cut, which recipe, which tool).
2. **Signal processing and feature extraction**: time-domain statistics, frequency-domain spectra, time-frequency representations.
3. **Health indicator (HI) construction**: fusing features into a monotone, trendable degradation signal. The review is explicit that HI quality, not model sophistication, dominates downstream accuracy.
4. **Diagnostics**: fault detection, classification, root-cause isolation.
5. **Prognostics**: degradation-stage division and RUL prediction with uncertainty.

The complementary statistical review is Si, Wang, Hu, Zhou, *Remaining useful life estimation: A review on the statistical data driven approaches*, European Journal of Operational Research 2011 ([doi:10.1016/j.ejor.2010.11.018](https://doi.org/10.1016/j.ejor.2010.11.018), 2,200+ citations), which organizes RUL models by whether degradation state is directly observable. A current field-level outlook with named open problems is Gebraeel, Lei, Li, Si, Zio, *Prognostics and Remaining Useful Life Prediction of Machinery: Advances, Opportunities, and Challenges*, Journal of Dynamics, Monitoring and Diagnostics 2023 (Gebraeel is Georgia Tech ISyE; Zio is Politecnico di Milano/MINES Paris).

## 3. The signal and feature layer

The sensor canon for machining, per Teti et al. 2010 (CIRP Annals): cutting force/dynamometer, vibration (accelerometer), acoustic emission (AE), spindle/feed motor current and power, plus vision for direct wear measurement. Indirect monitoring dominates because direct measurement interrupts production: flank wear is measured offline by microscope and serves as the label source, while the model reads indirect signals.

Feature-layer facts that hold across the canon:

- AE is the most sensitive channel for incipient tool wear and brittle-material fracture events, but it is the most position-sensitive: the Korean Society for Precision Engineering study of SiC ultrasonic machining ([doi:10.7736/jkspe.025.017](https://doi.org/10.7736/jkspe.025.017), 2025) showed AE-based machining-state classification accuracy varying materially with sensor placement, with gradient-boosted trees reaching 98.35% at the best position. Sensor placement is a modeling decision, not an installation detail.
- Spindle current/power is the cheapest channel and often already available in the CNC controller at low rate; vibration and AE require dedicated high-rate acquisition.
- Feature design precedes model choice in the fab canon too: the IEEE TSM 2020 sensor-screening study ([doi:10.1109/tsm.2020.3037085](https://doi.org/10.1109/tsm.2020.3037085)) shows that selecting which sensor channels and time windows to use is the dominant preprocessing step, done today largely by human experts.

## 4. Sampling architecture: two planes, not one

A structural deployment fact hidden in the standards: OPC UA for Machine Tools (OPC 40501-1, [reference.opcfoundation.org](https://reference.opcfoundation.org/specs/OPC-40501-1/full)) states that a maximum sampling rate of **1 Hz** is sufficient for its monitoring and job-management use cases. Diagnostics-grade vibration and AE are acquired at tens to hundreds of kHz (e.g., 100 kHz accelerometer acquisition in the face-milling wear study [doi:10.5545/sv-jme.2019.6285](https://doi.org/10.5545/sv-jme.2019.6285)). Consequence: the data plane splits in two.

- **Low-rate plane**: machine state, program, execution status, process parameters, alarms. Standardized semantics: MTConnect (XML/SHDR information model for machine tools), the OPC UA for MTConnect companion specification ([OPC Foundation 2019](https://opcfoundation.org/news/press-releases/opc-foundation-and-mtconnect-institute-announce-release-of-the-opc-ua-companion-specification-for-mtconnect/)), and OPC UA for Machine Tools (OPC 40501-1) with the umati community reference bridges maintained by VDW and Leibniz University Hannover ([github.com/umati/connect](https://github.com/umati/connect)).
- **High-rate plane**: raw vibration/AE/force waveforms, acquired by dedicated DAQ hardware, processed locally into features or health indicators, and only then joined to the low-rate plane.

Models consume the joined view: high-rate features keyed to the low-rate process context (which tool, which recipe, which material). This join is where most real systems succeed or fail, and it is invisible in most papers because benchmark datasets ship pre-joined.

## 5. FDC: the multivariate SPC canon and its empirical evidence

The theoretical canon is Joe Qin's *Survey on data-driven industrial process monitoring and diagnosis*, Annual Reviews in Control 2012 ([doi:10.1016/j.arcontrol.2012.09.004](https://doi.org/10.1016/j.arcontrol.2012.09.004), 1,700+ citations): PCA/PLS-based multivariate statistical process monitoring, Hotelling T² as the within-model statistic, SPE/Q as the residual statistic, contribution analysis for diagnosis. The production deployment evidence that this structure actually runs is documented in [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md) (Intel MVFD implanter deployment, Applied Materials patents).

What the empirical literature adds:

- **Algorithm comparison is a solved question at benchmark level**: IEEE TSM 2014 ([doi:10.1109/tsm.2014.2378796](https://doi.org/10.1109/tsm.2014.2378796)) statistically compared 117 feature-extraction/selection/classifier combinations across six simulated etch-data scenarios. The usable lesson is methodological: model selection in FDC is a three-step pipeline problem, and naive single-algorithm comparisons are meaningless.
- **Deep learning earns its place when interpretability is preserved**: FDC-CNN, IEEE TSM 2017 ([doi:10.1109/tsm.2017.2676245](https://doi.org/10.1109/tsm.2017.2676245), 500+ citations) designs the receptive field so that first-layer activations map back to variable-and-time locations of the fault, because fab engineers reject black boxes they cannot use for root cause.
- **Class imbalance is the norm, not the exception**: IEEE TASE 2020 ([doi:10.1109/tase.2020.2983061](https://doi.org/10.1109/tase.2020.2983061)) builds the FDC framework explicitly for highly imbalanced normal/fault ratios, using random-forest sensor-importance ranking plus t-SNE visualization as engineer-facing aids.
- **Models retrain constantly**: the Ringwood-group review of automatic control and ML for semiconductor manufacturing (Maynooth ePrints 2012) notes new products enter production monthly and tool behavior shifts across maintenance cycles, so VM/FDC models live in permanent update mode. Model lifecycle management is the production problem; fit-once accuracy is the paper problem.

## 6. Tool condition monitoring: the machining canon

The TCM canon in one sweep: Tönshoff 1988 and Dornfeld 1990 establish sensor fusion and neural networks for indirect wear estimation (CIRP Annals); Teti et al. 2010 consolidate three decades; Sick 2002 reviews a decade of ANN-based online indirect monitoring in turning (MSSP, [doi:10.1006/mssp.2001.1460](https://doi.org/10.1006/mssp.2001.1460)); Serin et al. 2020 (IJAMT, [doi:10.1007/s00170-020-05449-w](https://doi.org/10.1007/s00170-020-05449-w), 400+ citations) and Nasir & Sassani 2021 (IJAMT, [doi:10.1007/s00170-021-07325-7](https://doi.org/10.1007/s00170-021-07325-7), 360+ citations) cover the deep-learning era; Zhao, Yan, Chen, Mao, Wang, Gao 2018 (MSSP, [doi:10.1016/j.ymssp.2018.05.050](https://doi.org/10.1016/j.ymssp.2018.05.050)) is the canonical deep-learning-for-machine-health survey from Robert Gao's group.

The current frontier, per Liu et al., *A systematic review of cross-condition tool wear monitoring technologies oriented toward industrial applications*, MSSP December 2026 ([doi:10.1016/j.ymssp.2026.115385](https://doi.org/10.1016/j.ymssp.2026.115385), with Steven Y. Liang of Georgia Tech): **the field's unsolved core is cross-condition generalization**. Models trained at one combination of speed/feed/depth/material degrade when conditions change, which in production is constantly. The mitigations that dominate the recent literature:

- **Meta-learning for small samples across conditions**: Li et al., CIRP Annals 2019 ([doi:10.1016/j.cirp.2019.03.010](https://doi.org/10.1016/j.cirp.2019.03.010)) for varying cutting conditions; Zhang et al., MSSP 2024 ([doi:10.1016/j.ymssp.2024.111444](https://doi.org/10.1016/j.ymssp.2024.111444)) for multi-condition small-sample scenarios.
- **Hybrid physics-plus-data models**: Ma et al., MSSP 2023 ([doi:10.1016/j.ymssp.2023.110599](https://doi.org/10.1016/j.ymssp.2023.110599)) embeds tool-life physics (Taylor-family models) into a probabilistic state-space framework, because pure data-driven wear models starve on realistic sample counts.

## 7. Ultrasonic-assisted hard-brittle machining: the thin but direct evidence

For the specific process family of ultrasonic-assisted machining of SiC/ceramic semiconductor equipment parts, the direct literature is sparse, which is itself a verified finding:

- Liu, Lin, Fang 2011 ([doi:10.4028/www.scientific.net/AMR.314-316.1754](https://doi.org/10.4028/www.scientific.net/AMR.314-316.1754)) is the first tool-wear monitoring study in rotary ultrasonic machining of SiC, using accelerometer, force, and AE with microscope wear ground truth. Venue is low-tier; it is cited here as the canonical origin of the subfield, per project rules.
- The KSPE 2025 SiC ultrasonic-machining AE study cited in section 3 is the closest published neighbor to the exact target process: SiC workpiece, ultrasonic machining, AE-based state classification with classical ML.
- Diamond-coated tooling wear monitored by AE with decision trees below 6% class error: Precision Engineering 2021 ([doi:10.1016/j.precisioneng.2021.07.019](https://doi.org/10.1016/j.precisioneng.2021.07.019), dry milling of SiC-reinforced composite at up to 900 m/min on a 30,000 rpm center).
- Tool-wear experimental mechanics for ultrasonic vibration-assisted milling of C/SiC (IJAMT 2020, [doi:10.1007/s00170-020-05060-z](https://doi.org/10.1007/s00170-020-05060-z)) and turning of SiCf/SiC (IJAMT 2023, [doi:10.1007/s00170-023-10896-2](https://doi.org/10.1007/s00170-023-10896-2)) characterize wear morphology but do not yet close the loop to deployable monitoring models.

Honest reading: the ultrasonic hard-brittle niche has no benchmark dataset, no cross-machine study, and no production deployment paper as of this verification date. The canonical TCM/RUL methods transfer, but anyone working this niche is effectively building the reference literature, not following it.

## 8. Label scarcity, small samples, and transfer learning

The verified public datasets and their honest limits:

- **NASA PCoE Milling dataset** (Agogino & Goebel 2007, BEST Lab UC Berkeley, [NASA PCoE repository](https://www.nasa.gov/ames/intelligent-systems/pcoe/datasets/)): 16 milling inserts run to failure across 8 operating conditions, AE/vibration/current channels, microscope flank-wear labels. It is the field's default benchmark, and it is tiny.
- **PHM Society 2010 Data Challenge**: high-speed CNC milling cutter RUL with dynamometer, accelerometer, and AE ([phmsociety.org](https://phmsociety.org/phm_competition/2010-phm-society-conference-data-challenge/)).
- **The size warning is canonical**: the PHM Europe 2012 benchmarking study ([doi:10.36001/phme.2012.v1i1.1409](https://doi.org/10.36001/phme.2012.v1i1.1409)) analyzes these datasets and states plainly that two to three run-to-failure trajectories per condition make effective data-driven modeling difficult, pushing the field toward physics-informed models (Taylor tool-life family) at realistic sample sizes. This is the single most important calibration fact for anyone planning data collection: trajectory count per condition is the binding constraint, and it is expensive because each trajectory consumes a tool.

Transfer learning is the field's answer to new-machine cold start. Verified state:

- Domain adaptation for rotating machinery is consolidated in Xiao et al., *Domain generalization for rotating machinery fault diagnosis: A survey*, Advanced Engineering Informatics 2024 ([doi:10.1016/j.aei.2024.103063](https://doi.org/10.1016/j.aei.2024.103063), 300+ citations) and Chen et al., IEEE TIM 2023 ([doi:10.1109/tim.2023.3244237](https://doi.org/10.1109/tim.2023.3244237)).
- Cross-machine transfer is the production-shaped problem: Qian et al., IEEE TIE 2023 ([doi:10.1109/tie.2023.3234142](https://doi.org/10.1109/tie.2023.3234142)) targets fine-grained class-wise alignment across machines, because global domain alignment alone fails when fault-class distributions differ between machines.
- Caveat per project rules: most of this literature validates on bearings in rotating-machinery test rigs. Direct evidence for machine tools, and especially for ultrasonic hard-brittle machining, is thin. Treat bearing-rig transfer results as method evidence, not as process evidence.

## 9. The reliability-engineering canon: where lifetime labels actually come from

Run-to-failure field data is scarce (section 8), so the mature discipline for generating lifetime evidence is accelerated testing, a 30-year-old statistical field whose canon is Meeker, Escobar, Lu, *Accelerated Degradation Tests: Modeling and Analysis*, Technometrics 1998 ([doi:10.1080/00401706.1998.10485191](https://doi.org/10.1080/00401706.1998.10485191), Iowa State/LSU statistics groups) and Escobar & Meeker, *A Review of Accelerated Test Models*, Statistical Science 2006 ([doi:10.1214/088342306000000321](https://doi.org/10.1214/088342306000000321)). The core ideas:

- **Degradation beats failure-time counting.** Components reliable enough to rarely fail during testing still degrade measurably. A model linking degradation level to failure lets one infer the failure-time distribution from degradation measurements, which is exactly the health-indicator logic of section 2 with a statistical estimation theory underneath (mixed-effects nonlinear regression, maximum likelihood, simulation-based confidence intervals).
- **Acceleration is extrapolation, and the authors say so honestly.** Units are tested at elevated temperature or stress and life at use conditions is predicted through physically motivated acceleration models. Escobar and Meeker state that the extrapolation is justified "correctly or incorrectly" on the basis of such models: model risk is the dominant risk of the method, which is why validation against field failures remains necessary.
- **The stochastic standard is the Wiener degradation process** and its extensions, where accelerating stress enters through the drift coefficient; this is the model family behind most degradation-based reliability analysis in the current literature.
- **Physics-plus-data fusion is the validated pattern for electronic and mechanical components**: the NASA power-MOSFET prognostics lineage (Celaya, Saxena, Saha, Goebel, PHM Society conferences) aged devices under thermal overstress, confirmed the die-attach degradation mechanism by finite-element simulation, and then compared data-driven (Gaussian process regression) and model-based (extended Kalman/particle filter) RUL algorithms on the same accelerated-aging data using standard prognostic metrics. This is the reference architecture for virtual reliability verification: physics simulation explains the mechanism, accelerated tests generate labels, filters and regression do the tracking.
- **Test planning is part of the canon**: the Iowa State work includes methods for planning accelerated repeated-measures degradation tests (choice of stress levels and unit allocation optimizing estimation precision), because accelerated tests are expensive and their design determines what can be estimated at all.

The connection to the rest of this document is direct: accelerated degradation testing is how the field manufactures the labeled trajectories that section 8 shows are otherwise unaffordable, and the Meeker-Escobar statistical machinery is the correct interpretation layer for them. The textbook reference is Meeker & Escobar, *Statistical Methods for Reliability Data* (Wiley), the standard graduate text for this material.

## 10. How production systems actually use these models

The deployment pattern, assembled from the verified evidence above and the production evidence in [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md):

1. **Training is offline, on historian data**: feature pipelines and models are built against archived process data with offline labels (microscope wear readings, maintenance records, downstream quality outcomes). There is no online gradient updates in production; the fab canon (Maynooth review) and the Micron RL deployment both show retraining as a managed lifecycle event.
2. **Inference splits by rate**: feature extraction runs at the edge next to the DAQ; model scoring runs on-prem against the joined context; only features, scores, and health indicators cross into the plant data platform, not raw waveforms.
3. **Outputs are advisory, not actuating**: contribution plots and T²/SPE excursions drive engineer diagnosis (Intel MVFD); recommended operating conditions are presented to operators before any closed-loop step (the staged autonomy pattern documented publicly in the KG Steel tin-plating line program). Direct actuation is a separate, later, heavily gated stage per [cnc-equipment-agent-control-and-ontologies.md](cnc-equipment-agent-control-and-ontologies.md).
4. **Model health is itself monitored**: drift across maintenance cycles is a named open problem in the VM reviews; the Micron deployment pattern adds the production rule that a retrained model is deployed only if it outperforms the incumbent on evaluation, with automatic fallback.
5. **The diagnosis loop is two-layer**: fast online detection plus deep offline multivariate analysis for root cause (the MORDA/Qimonda pattern in the evidence doc). Engineers, not models, close the root-cause loop.

## 11. Honest limits

- Most papers validate on one machine, one lab, one dataset. Production-validated systems (Intel MVFD, Micron scheduling) are rare enough to be individually citable.
- Benchmark-to-production transfer is nonlinear, documented numerically in the scheduling literature in the evidence doc: double-digit benchmark gains compressing to low single digits on real factory data.
- The ultrasonic hard-brittle niche is effectively unbuilt territory (section 7).
- Sample economics dominate everything: run-to-failure trajectories are the scarcest resource in the domain because each costs a tool and machine time, and the PHM Europe 2012 benchmarking analysis shows the canonical public datasets sit below the threshold where purely data-driven modeling is reliable.

## 12. Consequences for LISA

1. **The two-plane data architecture is a domain-pack invariant**: low-rate standardized equipment state (MTConnect/OPC UA semantics) joined with high-rate DAQ-derived features. Domain packs should model both planes and their join explicitly.
2. **The oracle substrate already exists in public**: NASA PCoE milling and the PHM 2010 challenge are citable, downloadable, run-to-failure datasets with microscope-verified labels. They are the honest substrate for verifiable equipment-ML experiments, with the PHM Europe 2012 small-sample warning baked into acceptance criteria.
3. **Model outputs belong in the advisory layer of the control hierarchy**: anything consuming T²/SPE-style scores, wear estimates, or RUL predictions feeds supervisory decision support, and any path from those outputs toward parameter changes passes the same solver-verified envelope gates defined in [cnc-equipment-agent-control-and-ontologies.md](cnc-equipment-agent-control-and-ontologies.md).
4. **Model lifecycle is a first-class system component**: retraining cadence, incumbent-versus-challenger deployment evaluation, and drift monitoring are control-plane responsibilities, matching the project's existing verifier/evidence architecture rather than living in notebooks.
