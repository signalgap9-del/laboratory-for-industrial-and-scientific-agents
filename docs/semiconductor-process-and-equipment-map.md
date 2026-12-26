# Semiconductor process and equipment map — the physical substrate

Status: analysis v1, 2026-12-25. Domain-reference document: what the processes are, what the equipment measures, where FDC/APC/R2R actually sit, how SECS/GEM/EDA overlay the physics, and the world as equipment makers see it. Foundation-level domain knowledge (stable over decade timescales); where node-specific or vendor-specific facts matter they must be re-verified against dated sources before being used in claims. Companion: [iiot-data-plane-and-faction-analysis.md](iiot-data-plane-and-faction-analysis.md) (the protocol layer above this physics).

## 1. Frontend process flow — a loop, not a line

Fabrication is not a linear sequence: deposit → lithography → etch → (implant) → clean/CMP repeats per layer. Logic devices run this loop 30-40+ times, which is why a wafer spends 4-8 weeks in the fab.

| step | equipment families | what happens |
|---|---|---|
| deposition | CVD (PECVD/LPCVD), ALD, PVD sputter | films are grown in chambers via plasma/thermal reaction of precursor gases |
| lithography | scanner (ASML-dominated), coater/developer track | pattern printing — the most expensive tools and tightest environmental control in the fab |
| etch | plasma etch (CCP/ICP) | material removal along the pattern; chamber state hits yield directly — the most FDC-developed equipment family |
| ion implant | implanters | dopants driven in by energy/dose/angle |
| CMP | polishers | chemical-mechanical planarization — the reset before the next layer |
| clean | single-wafer and wet benches | interleaved throughout |

## 2. Instrumentation — what the equipment measures

Plasma-chamber tools (etch/deposition) produce the richest traces:

- **RF forward/reflected power** — VI probe. Reflected-power shape reveals match condition and chamber impedance drift.
- **Chamber pressure** — capacitance manometer (Baratron-class); paired with throttle-valve position.
- **Gas flows** — per-line mass flow controllers, setpoint vs actual; drift here is an aging signal.
- **OES (optical emission spectroscopy)** — plasma emission spectra; the core of endpoint detection, thousands of channels per time step.
- **Temperatures** — electrostatic chuck, chamber wall.
- CMP: platen/head rpm, downforce profile, slurry flow; endpoint via friction or eddy-current signals.
- Lithography differs structurally: its critical outputs are dose/focus/overlay — metrology values, not continuous process traces.

Physical structure that matters for analytics: most equipment traces are **multivariate time series at 1-10 Hz**, while RF and OES run much faster. Trace *shape* carries process physics — step-change transients, drift from chamber seasoning, wafer-to-wafer repeatability. FDC is the discipline of reading these shapes.

## 3. Where FDC / APC / R2R actually sit

- **FDC (fault detection and classification):** monitoring over equipment sensor traces — univariate SPC at the simple end, multivariate statistics (PCA, T²-type statistics) at the mature end. Mostly a *watcher*: excursions raise alarms or halt the tool. Runs outside the real-time process loop.
- **R2R (run-to-run control):** the one mature automatic feedback loop in fabs. Metrology results from prior runs adjust recipe offsets for the next run — EWMA controllers are the standard form; typical targets are CMP polish time and etch biases. Operates strictly per-run, never inside the process step.
- **APC** is the umbrella: FDC + R2R + virtual metrology (predicting metrology outcomes from sensor traces without measuring).

Structural observation: after fifty years of process maturity, automatic feedback in production fabs lives **only at the slow supervisory layer**. Millisecond-to-second control inside the process is entirely deterministic, embedded in the tool controller. The control-hierarchy pattern documented across this program (agents/learned systems advise, deterministic systems execute) is not a proposal here — it is the architecture the most automated factories on earth converged on.

## 4. How SECS/GEM/EDA overlay this physics

```
sensor → embedded tool controller → SECS/GEM interface → fab host
                                     ↘ EDA/Interface A (newer path)
```

- **GEM (SEMI E30):** events/alarms/variables the host subscribes to. Critically, the *list* of collectible data is defined by the equipment maker — data openness is a vendor differentiator, decided here.
- **EDA/Interface A:** self-describing equipment models with high-rate structured collection — the modern path for fast traces. Legacy GEM has structural limits for high-rate trace extraction, which is why high-rate FDC often runs inside the tool first and exposes results upward.

## 5. The equipment maker's world — customer-of-ingkle perspective

- Equipment makers ship machine + control software + GEM interface. Their customers (fabs) demand data access for FDC; pressure toward EDA comes from this direction.
- Vendor differentiation increasingly includes data services on top of process know-how and control software.
- A connectivity/analytics company sits between tool and fab: for the equipment maker, a channel to productize their equipment data; for the fab, a unified view across multi-vendor fleets. Correctness of this layer bounds everything above it — semantic loss at collection is invisible upstream.

## 6. One-line map

Process physics becomes sensor traces; traces ride GEM/EDA upward; FDC watches, R2R adjusts slowly, real-time control stays deterministic forever. That is the operating picture any equipment-operations AI work must fit inside.
