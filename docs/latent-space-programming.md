# Latent-Space Programming (LSP): Dated Analysis and Comparison with Weight-Space Programming

Status: analysis v1, 2026-12-31. Companion to [weight-space-programming.md](weight-space-programming.md). Primary source: CMU Robotics Institute project release by Shantanu Jaiswal, Anurag Bagchi, Martial Hebert, and Deepak Pathak (CMU / Skild AI), announced 2026-12-29/30 (*Latent Space Programming*). **Evidence caveat:** as of 2026-12-31, only the project page and author announcements are public; full paper and code release are stated by the authors as forthcoming. All numbers below are attributed to the authors' project page and public Physics-IQ Verified leaderboard records, not independent reproduction.

## 1. What Latent-Space Programming is

Latent-Space Programming (LSP) uses a frontier LLM (reportedly OpenAI GPT-6.3 Astra and GPT-6.2 Sol in the physics evaluations; GPT-6.1 Sol in image editing) to write and iteratively execute Python programs that directly read and modify the **temporary intermediate internal states** of an open-weights generative model during inference, without updating any model weights.

In the visual/video generation setting (applied to the open-weights video model MiniMax-H3), the LLM-authored program operates on three internal surfaces rather than final pixels:
1. **Encoder features** (spatial/semantic intermediate representations)
2. **Noised diffusion latents** during sampling (including targeted local spatiotemporal re-noising and test-time gradient refinement of the temporary latent tensor, not network weights)
3. **Diffusion Transformer attention maps** (steering temporal attention back to earlier frames to preserve object identity/trajectory consistency)

The LLM inspects the rendered output, edits the latent-manipulation program, and re-runs in a closed loop until the target physical or visual constraint is satisfied.

## 2. Reported benchmark results and verified limitations (2026-12-31)

Reported project-page figures on physical video generation benchmarks (base model: MiniMax-H3):

| Benchmark & Task | MiniMax-H3 Base | Prior Best Cited | LSP (GPT-6.2 Sol) | LSP (GPT-6.3 Astra) |
|---|---|---|---|---|
| Physics-IQ Verified (Image-to-Video) | 39.8% | 55.1% (NVIDIA Cosmos3-Super, best-of-8) | 61.1% | 64.9% |
| Physics-IQ Verified (Video-to-Video) | 47.9% | 66.1% (Odyssey-3 Pro) | 68.4% | 72.2% |
| World Models' Last Exam (Physics subset) | 54.9% | 62.17% (Odyssey-3) | 70.2% | 70.5% |

**Explicit limitations documented on the project page and author responses (2026-12-31):**
- **Not yet independently audited:** Scores are not yet entered on the official Physics-IQ Verified public leaderboard, and full paper/code have not yet shipped.
- **Not real-time:** Iterative program execution + re-rendering cannot run inside online low-latency control loops.
- **Hard white-box requirement:** Requires inspectable/mutable intermediate tensors during generation: works on open-weights models (e.g., MiniMax-H3), structurally unusable on closed API-only models.
- **Cherry-picking / feedback caveats:** Several visual demos include sample selection or human feedback in the iteration loop.

## 3. Comparison: Weight-Space Programming (WSP) vs. Latent-Space Programming (LSP)

| Axis | Weight-Space Programming (MIT CSAIL, Nov 2026) | Latent-Space Programming (CMU / Skild AI, Dec 2026) |
|---|---|---|
| **Mutable surface** | Static network parameters ($\theta$) | Ephemeral per-generation intermediate states (latents, attention maps, features) |
| **Blast radius of a bad edit** | Permanent corruption of model weights; fragile at multi-billion-parameter scale | Isolated to a single inference rollout; base weights remain frozen and intact |
| **Primary strength today** | Compiling tiny, fast, sparse controllers (e.g., 253-param tractor steering) or surgical small-LM repairs | Imposing spatiotemporal/physical consistency on large open-weights generative/world models without retraining |
| **Verification dependency** | High: WEBench failures stem from unchecked false assumptions | High: the outer LLM loop relies on inspecting outputs against physical/task criteria |

## 4. Implications for LISA

1. **Test-time programmatic steering of world models is a real alternative to retraining, with the exact same oracle bottleneck.** Just as WSP reliability tracks oracle availability ([weight-space-programming.md](weight-space-programming.md)), LSP's closed loop ("write latent edit → render → check → revise") is only as trustworthy as its verifier. In physical domains, visual LLM self-critique is a noisy proxy; pairing programmatic steering with deterministic physics/geometry/envelope verifiers is the missing engineering seam.
2. **White-box open-weights infrastructure remains strategic.** Both WSP and LSP structurally require open-weights models served locally where intermediate states or parameters are inspectable, reinforcing LISA's offline-first, open-model posture over black-box-only API assumptions.
3. **Not a control-loop primitive today.** Because LSP is iterative and offline/slow, its near-term industrial relevance is offline simulation, synthetic fault/scenario generation, and world-model testing rather than live L0–L2 equipment actuation. Re-evaluate once the full paper and code drop.
