"""Regenerate the README figures under docs/media/.

Pure standard-library SVG generation so the figures are reproducible anywhere:

    python tools/render_readme_figures.py

The terminal-demo figure embeds real captured output from the offline
fixture suite (deterministic mock provider, no API keys). The architecture
and research-program figures are simplified visual summaries; the binding
specifications remain the documents under docs/.
"""

from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "docs" / "media"

SANS = "-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "ui-monospace,'Cascadia Mono',Consolas,'Liberation Mono',monospace"

INK = "#1f2328"
MUTED = "#59636e"
FAINT = "#818c98"
CARD = "#ffffff"
BORDER = "#d0d7de"
GREEN = "#1a7f37"
AMBER = "#9a6700"
SLATE = "#59636e"
BLUE = "#0550ae"
TEAL = "#0a7ea4"
BOX_FILL = "#f6f8fa"
ACCENT_FILL = "#ddf4e4"
TERM_BG = "#0d1117"
TERM_FG = "#e6edf3"
TERM_DIM = "#9198a1"
TERM_GREEN = "#3fb950"
TERM_BLUE = "#58a6ff"
TERM_BORDER = "#3d444d"


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def text(x: float, y: float, content: str, size: float = 12, fill: str = INK,
         anchor: str = "start", weight: str = "normal", family: str = SANS,
         spacing: float | None = None) -> str:
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{ls}>{esc(content)}</text>')


def rrect(x: float, y: float, w: float, h: float, fill: str, stroke: str = BORDER,
          rx: float = 8, sw: float = 1, dash: str | None = None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')


def arrow(x1: float, y1: float, x2: float, y2: float, color: str = FAINT,
          dashed: bool = False, sw: float = 1.6) -> str:
    d = ' stroke-dasharray="5 4"' if dashed else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" '
            f'stroke-width="{sw}" marker-end="url(#arrowhead)"{d}/>')


def svg(width: float, height: float, body: list[str]) -> str:
    defs = (
        '<defs><marker id="arrowhead" markerWidth="8" markerHeight="7" refX="7" refY="3.5" '
        'orient="auto"><polygon points="0 0, 8 3.5, 0 7" fill="#818c98"/></marker></defs>'
    )
    inner = "\n".join([defs, *body])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">\n{inner}\n</svg>\n')


def stage_box(x: float, y: float, w: float, h: float, title: str,
              lines: list[str], fill: str = BOX_FILL, stroke: str = BORDER,
              title_fill: str = INK) -> list[str]:
    cx = x + w / 2
    out = [rrect(x, y, w, h, fill, stroke)]
    out.append(text(cx, y + 21, title, size=12.5, weight="600", fill=title_fill, anchor="middle"))
    for i, line in enumerate(lines):
        out.append(text(cx, y + 39 + i * 14.5, line, size=10.5, fill=MUTED, anchor="middle"))
    return out


def render_control_plane() -> str:
    width, x0, bw, gap = 1024.0, 32.0, 160.0, 40.0
    y0, bh = 30.0, 66.0
    step = bw + gap
    centers = [x0 + i * step + bw / 2 for i in range(5)]

    stages = [
        ("DomainPack", ["fixture tasks +", "expectations + oracles"]),
        ("Isolated workspace", ["copied inputs only;", "originals hash-locked"]),
        ("AgentAdapter", ["mock / endpoint /", "external coding CLI"]),
        ("Independent oracle", ["domain verifiers decide", "correctness"]),
        ("EvidenceBundle", ["hashes, diffs,", "replay spec, oracle page"]),
    ]

    body: list[str] = [rrect(0.5, 0.5, width - 1, 296, CARD, BORDER, rx=10)]
    for i, (title, lines) in enumerate(stages):
        body += stage_box(x0 + i * step, y0, bw, bh, title, lines)
    for i in range(4):
        ax1 = x0 + i * step + bw + 5
        ax2 = x0 + (i + 1) * step - 5
        body.append(arrow(ax1, y0 + bh / 2, ax2, y0 + bh / 2))

    py = y0 + bh + 54
    body.append(rrect(x0, py, width - 2 * x0, 56, ACCENT_FILL, "#1a7f37", rx=8))
    body.append(text(width / 2, py + 22, "Post-training loop — verified outcomes become training signal",
                     size=12.5, weight="600", fill=GREEN, anchor="middle"))
    body.append(text(width / 2, py + 42,
                     "trajectory capture → verification-filtered SFT → correction-pair DPO → pass^k promotion gates",
                     size=11, fill="#2da44e", anchor="middle", family=MONO))

    mid_y = (y0 + bh + py) / 2
    body.append(arrow(centers[4], y0 + bh + 2, centers[4], py - 2, color=GREEN))
    body.append(text(centers[4] - 14, mid_y + 3, "verified outcomes", size=10, fill=GREEN, anchor="end"))
    body.append(arrow(centers[2], py - 2, centers[2], y0 + bh + 2, color=GREEN, dashed=True))
    body.append(text(centers[2] + 14, mid_y + 3, "promoted checkpoints re-enter as solvers",
                     size=10, fill=GREEN))

    gy = py + 56 + 14
    body.append(rrect(x0, gy, width - 2 * x0, 30, "#fff8f0", "#d4a72c", rx=6))
    body.append(text(width / 2, gy + 19.5,
                     "the solver never sees verifier expectations · patches are confined to the workspace copy · "
                     "original fixtures are hash-locked · the verifier is the only correctness oracle",
                     size=11, fill=AMBER, anchor="middle"))
    return svg(width, gy + 44, body)


def chip_flow(x: float, y: float, max_x: float, items: list[str], dot: str,
              chip_h: float = 26.0, gap: float = 10.0) -> tuple[list[str], float]:
    """Flow chips left-to-right, wrapping at max_x. Returns elements and final y."""
    out: list[str] = []
    cx, cy = x, y
    for item in items:
        w = len(item) * 6.55 + 30
        if cx + w > max_x and cx > x:
            cx = x
            cy += chip_h + 8
        out.append(rrect(cx, cy, w, chip_h, BOX_FILL, BORDER, rx=chip_h / 2))
        out.append(f'<circle cx="{cx + 14:.1f}" cy="{cy + chip_h / 2:.1f}" r="4" fill="{dot}"/>')
        out.append(text(cx + 24, cy + chip_h / 2 + 4, item, size=11.5, fill=INK))
        cx += w + gap
    return out, cy


def render_research_program() -> str:
    width = 1024.0
    label_w = 208.0
    x0 = 16.0
    lane_x = x0 + label_w + 14
    max_x = width - 20

    lanes = [
        ("Verification depth", "shipped", GREEN, [
            "independent domain oracles", "numeric tolerance provenance",
            "frozen regression bands", "provider-free evidence replay",
            "generated oracle evidence page",
        ]),
        ("Post-training spine", "implemented — mock-backed", BLUE, [
            "solver-visible trajectory capture", "verification-filtered SFT datasets",
            "correction-pair DPO", "strict pass^k promotion gates",
            "vLLM serving + TRL trainers (runpod bundle)",
        ]),
        ("Operational ontologies", "active research — next wedge", AMBER, [
            "SHACL shapes as first-class verifiers", "typed objects, actions, constraints",
            "NIST QIF + OntoSTEP anchors", "existential-rules / certain-answer foundations",
        ]),
        ("Science + engineering domains", "direction", SLATE, [
            "infra-config repair — current wedge", "semiconductor process engineering",
            "optics / computational lithography", "materials inverse design",
            "biology / biomanufacturing control", "finance / market simulation",
        ]),
    ]

    body: list[str] = []
    y = 14.0
    lane_heights: list[float] = []
    # first pass: compute heights (chips wrap) by dry-running layout
    for name, status, color, items in lanes:
        _, end_y = chip_flow(lane_x, y + 8, max_x, items, color)
        lane_h = (end_y - (y + 8)) + 26 + 16
        lane_heights.append(max(lane_h, 52))

    total_h = sum(lane_heights) + 12 * (len(lanes) - 1) + 28 + 44
    body.append(rrect(0.5, 0.5, width - 1, total_h - 1, CARD, BORDER, rx=10))

    for (name, status, color, items), lane_h in zip(lanes, lane_heights):
        body.append(rrect(x0, y, label_w, lane_h, BOX_FILL, BORDER, rx=8))
        body.append(text(x0 + 14, y + 22, name, size=13, weight="600"))
        sw = len(status) * 5.9 + 22
        body.append(rrect(x0 + 14, y + 32, sw, 18, CARD, color, rx=9))
        body.append(f'<circle cx="{x0 + 24:.1f}" cy="{y + 41:.1f}" r="3.5" fill="{color}"/>')
        body.append(text(x0 + 32, y + 45, status, size=10, fill=color))
        chips, _ = chip_flow(lane_x, y + 12, max_x, items, color)
        body += chips
        y += lane_h + 12

    ly = y + 10
    for lx, dot, label in ((x0 + 6, GREEN, "shipped and regression-tested"),
                           (x0 + 230, BLUE, "implemented, mock-backed — never a model-quality claim"),
                           (x0 + 590, AMBER, "active research, literature-anchored in docs/"),
                           (x0 + 900, SLATE, "direction")):
        body.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" fill="{dot}"/>')
        body.append(text(lx + 9, ly + 4, label, size=10.5, fill=MUTED))
    return svg(width, total_h, body)


def term_line(segments: list[tuple[str, str]], x: float, y: float, size: float = 12.5) -> list[str]:
    out: list[str] = []
    cx = x
    for content, color in segments:
        tspan_text = esc(content)
        out.append(f'<text x="{cx:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{size}" '
                   f'fill="{color}">{tspan_text}</text>')
        cx += len(content) * size * 0.602
    return out


def render_terminal() -> str:
    width = 920.0
    size = 12.5
    lh = 19.5

    # Real captured output (deterministic offline run, paths shortened).
    lines: list[list[tuple[str, str]]] = [
        [("$ ", TERM_GREEN), ("practicum demo", TERM_FG)],
        [("practicum demo: ", TERM_DIM), ("status=solved", TERM_GREEN)],
        [("task=dockerfile-latest-no-user iterations=1", TERM_DIM)],
        [("evidence=.practicum/demo/dockerfile-latest-no-user-…/evidence.json", TERM_DIM)],
        [("The deterministic mock proposed a patch; the independent verifier decided the result.", TERM_FG)],
        [],
        [("$ ", TERM_GREEN), ("practicum run --suite fixtures/infra-config --out .practicum/check", TERM_FG)],
        [("practicum suite: ", TERM_DIM), ("tasks=8 solved=8", TERM_GREEN)],
        [("summary=.practicum/check/suite-summary.json", TERM_DIM)],
        [],
        [("$ ", TERM_GREEN), ("practicum oracle --suite fixtures/infra-config --out docs/oracle.md", TERM_FG)],
        [("practicum oracle: ", TERM_DIM), ("passed=true ", TERM_GREEN), ("tasks=8", TERM_DIM)],
        [("numeric_checks=2 replay_failures=0", TERM_GREEN)],
        [("page=docs/oracle.md", TERM_DIM)],
        [],
        [("$ ", TERM_GREEN), ("practicum replay --bundle .practicum/check/…/evidence.json", TERM_FG)],
        [("practicum replay: ", TERM_DIM), ("passed=true", TERM_GREEN),
         ("  — re-verified with no provider, no API key, no network", TERM_DIM)],
    ]

    chrome_h = 34.0
    pad_x = 18.0
    top = chrome_h + 14
    height = top + len(lines) * lh + 14

    body = [rrect(0.5, 0.5, width - 1, height - 1, TERM_BG, TERM_BORDER, rx=10)]
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        body.append(f'<circle cx="{22 + i * 20}" cy="17.5" r="6" fill="{c}"/>')
    body.append(text(width / 2, 22, "offline run — no API keys, no network", size=11.5,
                     fill=TERM_DIM, anchor="middle", family=MONO))

    y = top + 6
    for segments in lines:
        if segments:
            body += term_line(segments, pad_x, y, size)
        y += lh
    return svg(width, height, body)


def render_hero() -> str:
    """Hub-and-spoke hero: one verification layer, many sciences.

    Dark research-poster aesthetic built from radial gradients and a
    Gaussian-blur glow filter — no raster assets.
    """
    width, height = 1200.0, 430.0
    cx, cy = 600.0, 205.0

    defs_extra = (
        '<defs>'
        '<radialGradient id="coreglow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#7ee7ff" stop-opacity="0.95"/>'
        '<stop offset="35%" stop-color="#39a0e8" stop-opacity="0.55"/>'
        '<stop offset="100%" stop-color="#0b1020" stop-opacity="0"/>'
        '</radialGradient>'
        '<radialGradient id="nodeglow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#9ecbff" stop-opacity="0.42"/>'
        '<stop offset="100%" stop-color="#9ecbff" stop-opacity="0"/>'
        '</radialGradient>'
        '<filter id="soft" x="-80%" y="-80%" width="260%" height="260%">'
        '<feGaussianBlur stdDeviation="3.2"/>'
        '</filter>'
        '<linearGradient id="edge" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#39a0e8" stop-opacity="0.55"/>'
        '<stop offset="100%" stop-color="#39a0e8" stop-opacity="0.10"/>'
        '</linearGradient>'
        + '<marker id="arrowhead" markerWidth="8" markerHeight="7" refX="7" refY="3.5" orient="auto">'
        '<polygon points="0 0, 8 3.5, 0 7" fill="#818c98"/></marker>'
        '</defs>'
    )

    # (label, sublabel, x, y, label side) — ellipse around the core
    nodes = [
        ("biology", "biomanufacturing control", 210.0, 92.0, "above"),
        ("materials science", "inverse design", 220.0, 322.0, "below"),
        ("optics", "computational lithography", 600.0, 356.0, "below"),
        ("semiconductors", "process + equipment oracles", 982.0, 322.0, "below"),
        ("finance", "market simulation", 990.0, 92.0, "above"),
        ("infrastructure", "config repair — current wedge", 600.0, 48.0, "right"),
    ]

    parts: list[str] = []
    parts.append(f'<rect width="{width}" height="{height}" fill="#0b1020" rx="12"/>')
    # faint grid dots for poster texture
    dots = []
    for gx in range(40, 1200, 80):
        for gy in range(30, 430, 80):
            dots.append(f'<circle cx="{gx}" cy="{gy}" r="1" fill="#1c2b4a"/>')
    parts.append("".join(dots))

    # edges first so nodes sit on top
    for label, sub, nx, ny, _mode in nodes:
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{nx}" y2="{ny}" stroke="url(#edge)" stroke-width="1.4"/>')

    # core glow + rings
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="150" fill="url(#coreglow)"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="58" fill="none" stroke="#7ee7ff" stroke-opacity="0.8" stroke-width="1.6"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="70" fill="none" stroke="#7ee7ff" stroke-opacity="0.25" stroke-width="1" stroke-dasharray="3 5"/>')
    parts.append(text(cx, cy - 6, "verification", size=17, fill="#eaf7ff", anchor="middle", weight="600"))
    parts.append(text(cx, cy + 15, "control plane", size=17, fill="#eaf7ff", anchor="middle", weight="600"))
    parts.append(text(cx, cy + 34, "the solver proposes · the oracle disposes", size=9.5, fill="#8fb8d8", anchor="middle", family=MONO))

    # domain nodes
    for label, sub, nx, ny, mode in nodes:
        parts.append(f'<circle cx="{nx}" cy="{ny}" r="27" fill="url(#nodeglow)"/>')
        parts.append(f'<circle cx="{nx}" cy="{ny}" r="6.5" fill="#9ecbff" filter="url(#soft)"/>')
        parts.append(f'<circle cx="{nx}" cy="{ny}" r="4" fill="#eaf4ff"/>')
        if mode == "above":
            lx, ly, anchor = nx, ny - 46, "middle"
        elif mode == "below":
            lx, ly, anchor = nx, ny + 44, "middle"
        else:
            lx, ly, anchor = nx + 30, ny - 4, "start"
        parts.append(text(lx, ly, label, size=14.5, fill="#d8e8ff", anchor=anchor, weight="600"))
        parts.append(text(lx, ly + 14, sub, size=9.5, fill="#7d94b8", anchor=anchor, family=MONO))

    body = [defs_extra, *parts]
    inner = "\n".join(body)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">\n{inner}\n</svg>\n')



def render_ecosystem_tree() -> str:
    """Color-coded integration tree: how agents, models, oracles, and the
    post-training loop compose around the control plane."""
    rows = [
        ("practicum control plane", INK, "700", 0),
        ("├─ solvers — bring your own agent", BLUE, "700", 0),
        ("│  ├─ Claude Code · Codex CLI · OpenHands SDK · deepagents-style runtimes", INK, "normal", 0),
        ("│  │     managed adapters: workspace-scoped execution, budget caps, diff conversion", MUTED, "normal", 0),
        ("│  ├─ Harbor ecosystem — sandboxed agent evaluation + RL rollouts (terminal-bench)", INK, "normal", 0),
        ("│  └─ any OpenAI-compatible endpoint — the provider seam", INK, "normal", 0),
        ("├─ models — bring your own model (open weights frontier)", TEAL, "700", 0),
        ("│  ├─ Inkling 2 / Inkling 2 Mini — open MoE, QLoRA-post-training-friendly", INK, "normal", 0),
        ("│  ├─ Qwen3.x · DeepSeek V4 · GLM 5.x · Gemma 4 — via PolyStrata/Strata on one consumer GPU", INK, "normal", 0),
        ("│  └─ vLLM · SGLang · Ollama when consumer hardware is outgrown", MUTED, "normal", 0),
        ("├─ oracles — bring your own oracle", GREEN, "700", 0),
        ("│  ├─ shipped: GitHub Actions · Dockerfile · Kubernetes · OpenTofu structural verifiers", INK, "normal", 0),
        ("│  └─ next: SHACL shape constraints · solver-backed geometric checks · domain simulators", MUTED, "normal", 0),
        ("├─ post-training loop", AMBER, "700", 0),
        ("│  ├─ verifier-filtered SFT · QLoRA (TRL/PEFT) · correction-pair DPO · pass^k gates", INK, "normal", 0),
        ("│  └─ convergent ecosystem: Harbor rollouts · NVIDIA NeMo Fabric / Helix / Relay", MUTED, "normal", 0),
        ("└─ domains — where oracle-grade checkability decides what agents are worth", SLATE, "700", 0),
        ("   ├─ now: infrastructure configuration — the executable wedge with unambiguous oracles", INK, "normal", 0),
        ("   ├─ the ontology wedge: operational ontologies — typed objects, actions, SHACL constraints", INK, "normal", 0),
        ("   └─ targets: semiconductor process · optics/lithography · materials inverse design", INK, "normal", 0),
        ("         biology/biomanufacturing · finance/market simulation · mechanical/CAD engineering", MUTED, "normal", 0),
    ]
    width = 1024.0
    lh = 24.0
    pad = 20.0
    height = pad * 2 + lh * len(rows) + 6
    body = [rrect(0.5, 0.5, width - 1, height - 1, CARD, BORDER, rx=10)]
    y = pad + 14
    for content, color, weight, _ in rows:
        body.append(text(pad + 6, y, content, size=12.5, fill=color, weight=weight, family=MONO))
        y += lh
    return svg(width, height, body)

def main() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    figures = {
        "hero.svg": render_hero(),
        "ecosystem-tree.svg": render_ecosystem_tree(),
        "control-plane.svg": render_control_plane(),
        "research-program.svg": render_research_program(),
        "terminal-demo.svg": render_terminal(),
    }
    for name, content in figures.items():
        path = MEDIA / name
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({len(content)} bytes)")

    MEDIA.mkdir(parents=True, exist_ok=True)
    figures = {
        "control-plane.svg": render_control_plane(),
        "research-program.svg": render_research_program(),
        "terminal-demo.svg": render_terminal(),
    }
    for name, content in figures.items():
        path = MEDIA / name
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
