# Equipment ML evaluation protocols: how to measure without self-deception

Verified 2027-01-01. Companion to [equipment-timeseries-ml-training-and-deployment.md](equipment-timeseries-ml-training-and-deployment.md), which covers how the models are trained and used. This document covers the sharper question: **how to evaluate fault detection, anomaly detection, and RUL models such that the numbers mean something in production**. The literature consensus is blunt: in this domain, evaluation design is harder than model design, and most published numbers are inflated by protocol errors that are individually well documented. Every claim traces to a resolved primary source.

## 1. The point-adjust scandal: the field's canonical warning

The single most important evaluation paper in time-series anomaly detection is Kim, Choi, Choi, Lee, Yoon, *Towards a Rigorous Evaluation of Time-series Anomaly Detection*, AAAI 2022 ([arXiv:2109.05257](https://arxiv.org/abs/2109.05257), Sungroh Yoon's group at Seoul National University). Verified findings:

- Most published TAD papers apply **point adjustment (PA)** before scoring: if any single point inside an anomaly segment is detected, the entire segment is counted as detected.
- Under PA, **a random anomaly score can be adjusted into state-of-the-art detection performance**. The ranking of methods under PA is therefore meaningless.
- Even with PA forbidden, an **untrained model** achieves detection performance comparable to existing deep methods on several standard benchmark datasets, because parts of those benchmarks are solvable by trivial statistics.

Operational reading: any anomaly-detection F1 above 0.9 reported on standard benchmarks (SMAP, MSL, SMD, SWaT family) should be assumed inflated until the evaluation protocol is inspected. When reading or producing numbers, the first question is never "which model" but "which protocol."

## 2. Range-based metrics: the correct precision/recall for time series

The canonical fix is Tatbul, Lee, Zdonik, Alam, Gottschlich, *Precision and Recall for Time Series*, NeurIPS 2018 ([proceedings.neurips.cc](https://proceedings.neurips.cc/paper/2018/hash/8f468c873a32bb0619eaeb2050ba45d1-Abstract.html), Intel Labs/MIT CSAIL and Brown). Real anomalies are range-based events, not points; the paper extends precision and recall to ranges with tunable domain preferences, rewarding early detection and penalizing fragmented detections. This is the metric family (`range-based precision/recall`, `RANGE_PR_AUC`) that serious evaluation harnesses implement.

The benchmark infrastructure follows the same canon:

- **TSB-UAD**: Paparrizos, Kang, Boniol, Tsay, Palpanas, Franklin, *TSB-UAD: An End-to-End Benchmark Suite for Univariate Time-Series Anomaly Detection*, PVLDB 15(8), 2022. Curated, deduplicated anomaly benchmarks correcting the triviality and mislabeling problems of the legacy datasets.
- **TimeEval** (Hasso Plattner Institute, [timeeval.readthedocs.io](https://timeeval.readthedocs.io/en/latest/)): evaluation tool that runs the algorithm x dataset x hyperparameter cross-product with consistent metrics including `RANGE_PR_AUC`, plus runtime measurement.
- **MIT Orion** ([github.com/sintel-dev/Orion](https://github.com/sintel-dev/Orion), MIT Data to AI Lab): unsupervised time-series anomaly detection pipelines with a maintained benchmarking leaderboard; the evaluation methodology is documented in Alnegheimish, *Orion: A Machine Learning Framework for Unsupervised Time Series Anomaly Detection*, MIT SM thesis 2022 ([dspace.mit.edu](https://dspace.mit.edu/entities/publication/45bef537-2a23-4a73-976d-99eb17d777d8), advisors Veeramachaneni and Marzouk), including the human-in-the-loop refinement stage that production use actually needs.

## 3. Split discipline: where leakage actually enters

The dominant leakage mode in equipment ML is not test-set contamination by duplication but **structural adjacency**:

- **Window-level random splits leak.** Adjacent overlapping windows share almost all their content; a random train/test split over windows puts near-duplicates of every test window in training. Accuracy inflates toward 1 regardless of model quality. Correct splits are made at the unit of independence: the run-to-failure trajectory, the operating condition, or the machine.
- **Trajectory-level splitting** is the minimum standard for wear/RUL work: all windows from one tool's life stay on one side of the split.
- **Condition-level and machine-level splitting** is the stronger test that matches the deployment question. Per the cross-condition canon in the companion document (Liu et al., MSSP 2026, [doi:10.1016/j.ymssp.2026.115385](https://doi.org/10.1016/j.ymssp.2026.115385)), generalization across conditions is the field's unsolved core, so the evaluation that matters is exactly the one most papers avoid: train on a subset of conditions or machines, test on held-out ones.
- **Sample-count honesty**: per the PHM Europe 2012 benchmarking analysis ([doi:10.36001/phme.2012.v1i1.1409](https://doi.org/10.36001/phme.2012.v1i1.1409)), two to three trajectories per condition sit below the threshold for reliable purely data-driven modeling. Report N per condition alongside every metric; a score without its sample count is not interpretable.

## 4. RUL evaluation: why regression metrics mislead

RUL is not a regression problem wearing a hardhat. The evaluation canon, per Lei et al. MSSP 2018 ([doi:10.1016/j.ymssp.2017.11.016](https://doi.org/10.1016/j.ymssp.2017.11.016)) and Si et al. EJOR 2011 ([doi:10.1016/j.ejor.2010.11.018](https://doi.org/10.1016/j.ejor.2010.11.018)):

- **Asymmetric cost**: late predictions (overestimating remaining life) are operationally far more expensive than early ones, because a late prediction means unplanned failure. The PHM scoring function used in the NASA turbofan challenges penalizes late predictions more heavily than early ones; a model that is accurate on average but occasionally late can score worse than a consistently conservative model. MAE treats both directions equally and therefore measures the wrong thing.
- **Prediction quality is time-indexed**: alpha-lambda accuracy evaluates whether the prediction at a specific time before failure falls within a tolerance band around the true RUL. A single aggregate number hides the only thing that matters operationally: whether the model becomes accurate *early enough* to act. A model that is precise one hour before failure and useless one week before failure has near-zero maintenance value.
- **Health-indicator quality dominates**: the field evaluates HIs on monotonicity and trendability properties before any prediction model is fit, per the Lei 2018 pipeline. Degradation that is not monotone-trendable in the HI will not become predictable by adding model capacity.
- **Uncertainty is part of the output**: the statistical canon (Si 2011) treats RUL as a distribution, not a point. Point predictions without intervals are not deployable for maintenance decisions because the decision (replace now vs run one more shift) depends on the tail, not the mean.

Implementation reference: **NASA ProgPy** ([github.com/nasa/progpy](https://github.com/nasa/progpy), NASA Open Source Agreement) is the space agency's own prognostics framework with physics-based and data-driven degradation models, state estimation, and RUL metrics, maintained by the same organization that produced the canonical datasets.

## 5. FDC evaluation: the operational cost structure

For fault detection over process telemetry, the evaluation quantities that matter are fixed by operations, not by statistics:

- **False alarm rate is the constraint, detection rate is the objective.** Every false alarm costs engineer time; a system that cries wolf is unplugged within weeks, which is documented behavior in the fab deployment literature (see the MVFD discussion in [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md)). Evaluation must report detection performance *at a fixed, operationally acceptable false-alarm rate*, not at whichever threshold flattered the paper.
- **Detection latency is a first-class metric.** A fault detected after the wafer batch or the part is scrap is a postmortem, not a detection. T²/SPE systems report latency implicitly through control-chart run lengths; neural systems often do not report it at all, which is a red flag when reading.
- **Diagnosability is part of the deliverable.** Per FDC-CNN (IEEE TSM 2017, [doi:10.1109/tsm.2017.2676245](https://doi.org/10.1109/tsm.2017.2676245)), fab engineers reject detectors that cannot localize the fault in variable-and-time terms; evaluation of an FDC system includes whether its output supports root-cause isolation, not only whether it alarms.

## 6. The open-source verification stack

Catalog of verified tooling for building evaluation gates, with provenance:

| Tool | Source | Role |
|---|---|---|
| MIT Orion | MIT Data to AI Lab | anomaly pipelines + benchmark leaderboard methodology |
| TimeEval | Hasso Plattner Institute | cross-product evaluation harness, range-based metrics |
| TSB-UAD / TSB-AD | Paparrizos/Palpanas lineage (PVLDB) | corrected anomaly benchmarks |
| NASA ProgPy | NASA Ames | prognostics models + RUL metrics |
| RUL datasets (C-MAPSS, N-CMAPSS, FEMTO, XJTU-SY) | NASA / PRONOSTIA / Xi'an Jiaotong | run-to-failure benchmark data |
| STUMPY | matrix profile community | strong non-deep anomaly baseline; always beat this first |
| tsfresh | open community | automated feature extraction for sensor windows |
| PyOD / DeepOD | open community | outlier-detection baselines behind unified APIs |
| PyPOTS | open community | time-series ML with missing values |
| River | open community | online/streaming ML and drift detection |
| sktime | open community | unified time-series ML interfaces |

Two usage rules fall out of the canon in sections 1 and 3:

1. **Always run the degenerate baselines.** Random scores under your protocol (the Kim 2022 test) and an untrained or trivially simple model (STUMPY matrix profile or threshold rules). If the sophisticated model does not clearly beat these under a PA-free, trajectory-split, range-based protocol, there is no evidence it works.
2. **Benchmark datasets are for method comparison, not production evidence.** The benchmark-to-production compression documented in the companion document applies here with full force.

## 7. Courseware anchors for the underlying mathematics

Verified graduate-level courses covering the math this document assumes:

- **MIT OCW 2.830J Control of Manufacturing Processes** (Hardt and Boning, [ocw.mit.edu](https://ocw.mit.edu/courses/2-830j-control-of-manufacturing-processes-sma-6303-spring-2008/)): statistical process control, run-by-run control, adaptive control, taught in semiconductor manufacturing context. Boning's group is the canonical academic source for R2R control. Full problem sets and solutions public.
- **MIT OCW 2.161 Signal Processing: Continuous and Discrete** (Rowell, [ocw.mit.edu](https://ocw.mit.edu/courses/2-161-signal-processing-continuous-and-discrete-fall-2008/)): spectral analysis, filter design, system identification. The reading-the-spectrum skill.
- **Georgia Tech ISYE 6810 Systems Monitoring and Prognostics** ([oscar.gatech.edu](https://oscar.gatech.edu/pls/bprod/bwckctlg.p_disp_course_detail?cat_term_in=202608&crse_numb_in=6810&subj_code_in=ISYE)): sensor-based condition monitoring, degradation-process modeling, fault diagnostics and prognostics with stochastic methods. The exact graduate course for this domain, from the institution of the RUL canon's leading group.

## 8. Consequences for LISA

1. **Evaluation is a verifier responsibility, not a notebook habit.** The protocol decisions in this document (split level, metric family, false-alarm constraint, latency reporting, degenerate baselines) belong in executable gates with the same status as the project's existing verifiers: a result that cannot pass the gate is not evidence, matching the rule that solver rationale is never evidence of success.
2. **The oracle substrate must carry its protocol with it.** NASA PCoE milling, PHM 2010, C-MAPSS, FEMTO fixtures in LISA should ship with their correct split definitions and degenerate-baseline scores frozen as fixtures, so any future model claim is measured against the same honest ruler.
3. **The two-plane deployment architecture implies two-plane evaluation.** High-rate detection performance (latency, range-based detection) and low-rate decision quality (maintenance scheduling value, false-alarm cost) are different measurements; conflating them produces models that demo well and deploy poorly.
4. **Uncertainty-carrying outputs are the interface contract.** RUL distributions and health indicators with confidence structure are what the supervisory layer may consume; point predictions without intervals should fail the interface verifier for maintenance-relevant outputs.
