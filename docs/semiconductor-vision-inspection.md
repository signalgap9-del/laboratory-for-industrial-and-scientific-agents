# Semiconductor vision inspection — physics, multi-stage cascade, and why ML pilots stall

Status: analysis v1, 2026-12-25. Domain-reference and ML-engineering analysis of wafer/die defect inspection in semiconductor manufacturing. Primary sources DOI-resolved; vendor-reported HVM figures labeled as such. Companion: [semiconductor-process-and-equipment-map.md](semiconductor-process-and-equipment-map.md), [ml-boundaries-and-reward-hacking.md](ml-boundaries-and-reward-hacking.md).

## 1. Why semiconductor vision is not standard computer vision

In consumer or general-industrial vision, the defect is clearly resolved and the task is recognizing an object in an RGB image. In front-end semiconductor inspection at advanced nodes, the target defect is often **smaller than the optical wavelength** — the task is not image recognition in the usual sense, it is **signal-to-noise extraction under extreme throughput constraints**.

Two tool families handle patterned-wafer defect inspection in fabs (IJEM review, `10.1088/2631-7990/ac64d7`):

| modality | physics & resolution | throughput & fab role |
|---|---|---|
| Optical far-field (brightfield & darkfield) | Broadband/laser illumination; Rayleigh scattering scales as $d^6 / \lambda^4$ — SNR and contrast, not raw resolution, bind detectability. Background line-edge roughness (LER) and line-width roughness (LWR) of the nanopattern drown weak defect scatter. | ~88% of the wafer inspection market. Large field of view, low-dose exposure — the inline workhorse that scans full wafers at fab speed. |
| E-beam (SEM inspection / review) | Electron beam resolves features down to ~1 nm; detects both physical and voltage-contrast (electrical) defects. | Ultra-small field of view makes full-wafer scanning prohibitively slow. Multi-column e-beam arrays boost rate, but Coulomb repulsion limits beam pitch and demands tight stitching/alignment — still far slower than optical. Used for targeted review and hot-spot sampling. |

Because no single tool has both nm-scale resolution and full-wafer throughput, inspection is engineered as a **multi-stage funnel**, never a single end-to-end neural network.

## 2. The actual production cascade

Production inspection combines physics, design geometry, rule-based differencing, and targeted ML at specific bottlenecks (Applied Materials OTF-ADC `10.1109/asmc.1999.798239`; KLA TerascanHR SCL `10.1117/12.835192`; SPIE D2D double arbitration `10.1117/12.2196931`; Onto Innovation HVM architecture, SPIE 2026-04 `10.1117/12.3104197`):

1. **Reference differencing — Die-to-Die (D2D) and Die-to-Database (D2DB).** D2D compares adjacent identical dies on the wafer; double arbitration (comparing die B against both A and C) resolves which die actually carries the defect and suppresses random optical noise (`10.1117/12.2196931`). D2DB compares against rendered design data (GDSII/OASIS) to catch repeating reticle defects that D2D cancels out.
2. **Design-aware Sensitivity Control Layers (SCL).** Global thresholds fail because sub-resolution assist features (SRAF) and optical proximity correction (OPC) structures trigger massive false positives. Partitioning the die into care areas via design layers allows high sensitivity in active/critical zones while suppressing false alarms in non-critical structures (up to 100x false-detection reduction reported on DRAM/Flash, `10.1117/12.835192`).
3. **Inline Real-Time Classification (RTC) / Nuisance Filtering.** Optical tools output huge raw candidate lists dominated by **nuisance defects** — real physical variations (color/film thickness variation, grain roughness, minor LER) that do **not** affect electrical yield. Lightweight inline ML (e.g., binary segmentation models) strips optical artifacts and nuisance candidates in real time during scan without choking throughput (up to 95% nuisance reduction reported in HVM, Onto Innovation `10.1117/12.3104197`).
4. **Targeted SEM Review + Micro ADC (Automatic Defect Classification).** High-priority candidates from optical inspection are sent to an automated SEM review tool (sampling hundreds of locations per wafer, not millions). Fine-grained classifiers bin high-resolution SEM images into defect classes (bridge, open, particle, scratch, void, residue) and separate **killer defects** (yield-limiting) from benign ones (`10.1109/cstic52283.2021.9461464`). Tracking classified counts rather than raw defect totals exposes hidden process excursions early (`10.1109/asmc.1999.798239`).
5. **Macro Whole-Wafer Bin Map (WBM) Classification.** Across the full wafer, die-level pass/fail or defect-coordinate maps form spatial signatures (center, donut, edge-ring, scratch, local cluster) that trace directly to specific equipment mechanisms (CMP pad wear, chuck temperature gradient, etch-ring drift, robot-arm handling scratch) (`10.1109/tsm.2020.2994357`; `10.1109/tsm.2020.3010984`).

Note the architectural discipline documented in the 2026 Onto Innovation HVM paper: *"strategically applies AI at specific inspection bottlenecks to enhance rule-based detection... preserving the precision of rule-based inspection."* Even in vision — ML's strongest industrial domain — HVM systems do not replace deterministic physics/rule pipelines with black-box end-to-end models.

## 3. Why ML in fab vision is hard — and why ~83% of pilots stall

A 2026 critical survey of ML-powered semiconductor vision inspection (`10.1016/j.array.2026.100888`) documents a stark deployment gap: controlled studies routinely report **98-99% accuracy**, yet only **~17% of reviewed systems reach full high-volume manufacturing (HVM) deployment**; the rest remain at proof-of-concept or pilot stage. Four structural causes bind production deployment:

1. **Extreme class imbalance on killer defects.** Yield-killing defects are rare by design in a mature fab; nuisance and normal samples dominate by orders of magnitude. Naive accuracy/F1 optimization biases classifiers toward majority classes and misses the exact minority defects that cause wafer scrap (`10.1109/cstic52283.2021.9461464`; `10.1109/tsm.2020.3010984`).
2. **Nuisance vs. Defect of Interest (DOI) is context-dependent.** The same 20 nm particle is benign on an open field and a killer across two dense metal lines. Visual appearance alone is insufficient without design-context overlay and electrical-kill-ratio linkage.
3. **Continuous domain shift — tool, recipe, and process drift.** Accuracy degrades sharply when imaging optics/tool hardware change (`10.1109/tsm.2025.3532897`), when a new process layer or node ramps, or after preventive maintenance shifts background contrast. Static pilot datasets never encounter the production 4Vs (volume, velocity, variety, veracity) (`10.1016/j.array.2026.100888`).
4. **Novel defect discovery and silent mis-binning.** New process excursions create defect classes absent from the training taxonomy. A closed-set classifier silently forces an unknown killer defect into an existing benign/nuisance bin — hiding the excursion until electrical wafer sort weeks later.

## 4. How fabs evaluate ADC — verification lessons for this program

Fab ADC qualification does not trust aggregate accuracy:

- **Per-class accuracy (recall) vs. purity (precision)** are tracked per critical defect bin, not just overall accuracy — a 99% overall score that drops a killer bin is a gate failure.
- **Programmed-defect test wafers / reticles** provide ground-truth physical references with known defect types and sizes (`10.1117/12.2196931`) — the hardware equivalent of frozen regression fixtures.
- **Unknown / "other" rejection routing** — low-confidence or out-of-distribution defects escalate to human engineers rather than being silently forced into a class.

## 5. Implications for this program

- **Same architecture as control and dark factories.** Even in vision inspection, ML does not replace the deterministic substrate — it slots into bounded bottlenecks (nuisance filtering, SEM binning, wafer-map signature recognition) on top of optical physics, design care-areas, and rule-based differencing.
- **The 17% HVM survival rate is an evaluation/verification failure, not a model-architecture failure.** Models pass static pilot splits at 98-99% and die under tool-to-tool shift, rare killer classes, and novel excursions — the exact failure pattern addressed by per-regime gates, sealed OOD splits, and frozen physical-reference fixtures.
- **Domain boundary note for equipment-operations AI.** Inline optical/SEM wafer inspection itself is owned by specialized metrology/inspection OEMs (KLA, Applied Materials, ASML-HMI, Onto Innovation) with tight hardware-software co-design. For an equipment-connectivity/operations layer, the realistic touchpoint is **correlating upstream equipment sensor traces (FDC) with downstream inspection/WBM excursion signatures** — connecting chamber state to yield-limiting spatial patterns without pretending to replace optical inspection hardware.
