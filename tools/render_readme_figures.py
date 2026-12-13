"""Regenerate the README figures under docs/media/.

Pure standard-library SVG generation so the figures are reproducible anywhere:

    python tools/render_readme_figures.py

The visual system is deliberately restrained: flat geometry, hairline rules,
two accent colors, and typography carrying the hierarchy.  The terminal panel
uses output captured from the deterministic offline fixture suite, with only
machine-specific paths abbreviated.
"""

from __future__ import annotations

import html
import math
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "docs" / "media"

SANS = "Inter,ui-sans-serif,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "ui-monospace,'Cascadia Mono','SFMono-Regular','Segoe UI Mono',Consolas,'Liberation Mono',Menlo,monospace"

# Neutrals.
PAPER = "#ffffff"
INK = "#111418"
BODY = "#29313d"
MUTED = "#626d7d"
FAINT = "#8a93a1"
HAIRLINE = "#d6dae0"
RULE = "#e8eaee"
CONNECTOR = "#b8bec7"
PANEL = "#f7f8fa"
PANEL_BLUE = "#f3f6fe"

# The complete accent system: one blue and one copper.  Dark-background blue
# is a tint of the same blue accent, introduced only for contrast in the
# terminal panel.
BLUE = "#2457c5"
COPPER = "#9a5b07"
DARK_BLUE = "#8aa7ff"

# Terminal neutrals.
DARK = "#0d1117"
DARK_RAISED = "#111722"
DARK_LINE = "#2c3542"
DARK_TEXT = "#e6eaf0"
DARK_MUTED = "#98a2b3"

STROKE = 1.0
ARROW_STROKE = 1.15


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def fmt(value: float) -> str:
    """Format SVG coordinates compactly and deterministically."""
    if abs(value - round(value)) < 0.0001:
        return str(round(value))
    return f"{value:.1f}".rstrip("0").rstrip(".")


def _sans_char_units(ch: str) -> float:
    """Conservative Helvetica/Arial-like width estimate, in em units.

    SVG viewers use different fallback fonts across operating systems.  The
    generator therefore lays out against a deliberately conservative estimate
    rather than exact font metrics.  This is used for collision detection and
    column-fit checks, not for rendering.
    """
    if ch == " ":
        return 0.28
    if ch in "iljtfI.,;:!|'’`":
        return 0.30
    if ch in "[](){}":
        return 0.36
    if ch in "/\\-–—":
        return 0.42
    if ch in "mw":
        return 0.82
    if ch in "MW@#%&":
        return 0.88
    if ch.isupper():
        return 0.68
    if ch.isdigit():
        return 0.56
    if ch in "·•":
        return 0.34
    if ch in "→←↑↓":
        return 0.78
    if ch == "…":
        return 0.82
    if ch in "+*^=<>":
        return 0.55
    if ch.islower():
        return 0.52
    return 0.55


def estimate_text_width(
    content: str,
    size: float,
    *,
    family: str = SANS,
    weight: str | int = "normal",
    letter_spacing: float = 0.0,
) -> float:
    """Return a conservative rendered-width estimate in SVG user units."""
    if not content:
        return 0.0
    if family == MONO:
        units = 0.62 * len(content)
    else:
        units = sum(_sans_char_units(ch) for ch in content)
        if str(weight) not in {"normal", "400"}:
            units *= 1.045
    # CSS letter-spacing is small here, but including it after every glyph is
    # the conservative choice when fallback fonts are wider than expected.
    return units * size + max(0, len(content) - 1) * letter_spacing


@dataclass(frozen=True)
class TextBox:
    content: str
    x0: float
    x1: float
    y0: float
    y1: float

    def intersects(self, other: TextBox, padding: float = 0.6) -> bool:
        return not (
            self.x1 + padding <= other.x0
            or other.x1 + padding <= self.x0
            or self.y1 + padding <= other.y0
            or other.y1 + padding <= self.y0
        )


def _orientation(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segments_intersect(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    o1 = _orientation(*a1, *a2, *b1)
    o2 = _orientation(*a1, *a2, *b2)
    o3 = _orientation(*b1, *b2, *a1)
    o4 = _orientation(*b1, *b2, *a2)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    epsilon = 1e-9

    def on_segment(
        point: tuple[float, float],
        start: tuple[float, float],
        end: tuple[float, float],
    ) -> bool:
        return (
            min(start[0], end[0]) - epsilon <= point[0] <= max(start[0], end[0]) + epsilon
            and min(start[1], end[1]) - epsilon <= point[1] <= max(start[1], end[1]) + epsilon
        )

    return any(
        (
            abs(o1) < epsilon and on_segment(b1, a1, a2),
            abs(o2) < epsilon and on_segment(b2, a1, a2),
            abs(o3) < epsilon and on_segment(a1, b1, b2),
            abs(o4) < epsilon and on_segment(a2, b1, b2),
        )
    )


def _segment_intersects_text(box: TextBox, x1: float, y1: float, x2: float, y2: float, padding: float = 1.0) -> bool:
    xmin, xmax = box.x0 - padding, box.x1 + padding
    ymin, ymax = box.y0 - padding, box.y1 + padding

    def inside(x: float, y: float) -> bool:
        return xmin <= x <= xmax and ymin <= y <= ymax

    if inside(x1, y1) or inside(x2, y2):
        return True
    if max(x1, x2) < xmin or min(x1, x2) > xmax or max(y1, y2) < ymin or min(y1, y2) > ymax:
        return False
    segment = ((x1, y1), (x2, y2))
    edges = [
        ((xmin, ymin), (xmax, ymin)),
        ((xmax, ymin), (xmax, ymax)),
        ((xmax, ymax), (xmin, ymax)),
        ((xmin, ymax), (xmin, ymin)),
    ]
    return any(_segments_intersect(segment[0], segment[1], edge[0], edge[1]) for edge in edges)


def _arrow_geometry(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    head_length: float = 6.2,
    head_width: float = 4.6,
) -> tuple[float, float, str]:
    """Return the shortened shaft endpoint and arrowhead polygon points."""
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= head_length:
        raise ValueError("arrow segment is shorter than its arrowhead")
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    shaft_x, shaft_y = x2 - ux * head_length, y2 - uy * head_length
    base_x, base_y = shaft_x, shaft_y
    perp_x, perp_y = -uy * head_width / 2, ux * head_width / 2
    points = (
        f"{fmt(x2)},{fmt(y2)} "
        f"{fmt(base_x + perp_x)},{fmt(base_y + perp_y)} "
        f"{fmt(base_x - perp_x)},{fmt(base_y - perp_y)}"
    )
    return shaft_x, shaft_y, points


class Figure:
    """Small SVG canvas with text-fit and text-collision validation."""

    def __init__(self, width: float, height: float, *, title: str, description: str) -> None:
        self.width = width
        self.height = height
        self.title = title
        self.description = description
        self.elements: list[str] = []
        self.text_boxes: list[TextBox] = []
        self.guarded_segments: list[tuple[float, float, float, float]] = []

    def raw(self, markup: str) -> None:
        self.elements.append(markup)

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str = "none",
        stroke: str = HAIRLINE,
        sw: float = STROKE,
        dash: str | None = None,
    ) -> None:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(
            f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{fmt(sw)}"{dash_attr}/>'
        )

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        color: str = HAIRLINE,
        sw: float = STROKE,
        dash: str | None = None,
        arrow: str | None = None,
        guard: bool = False,
    ) -> None:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        shaft_x2, shaft_y2 = x2, y2
        if arrow:
            if arrow not in {"neutral", "blue", "copper"}:
                raise ValueError(f"unknown arrow tone: {arrow}")
            shaft_x2, shaft_y2, arrow_points = _arrow_geometry(x1, y1, x2, y2)
            arrowhead = f'<polygon points="{arrow_points}" fill="{color}"/>'
        else:
            arrowhead = None
        self.raw(
            f'<line x1="{fmt(x1)}" y1="{fmt(y1)}" x2="{fmt(shaft_x2)}" y2="{fmt(shaft_y2)}" '
            f'stroke="{color}" stroke-width="{fmt(sw)}" stroke-linecap="square"{dash_attr}/>'
        )
        if arrowhead:
            self.raw(arrowhead)
        if guard:
            self.guarded_segments.append((x1, y1, x2, y2))

    def path(
        self,
        points: list[tuple[float, float]],
        *,
        color: str = HAIRLINE,
        sw: float = STROKE,
        dash: str | None = None,
        arrow: str | None = None,
        guard: bool = False,
    ) -> None:
        if len(points) < 2:
            raise ValueError("a path needs at least two points")
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        render_points = list(points)
        arrowhead: str | None = None
        if arrow:
            if arrow not in {"neutral", "blue", "copper"}:
                raise ValueError(f"unknown arrow tone: {arrow}")
            x1, y1 = points[-2]
            x2, y2 = points[-1]
            length = math.hypot(x2 - x1, y2 - y1)
            head_length = 6.2
            if length <= head_length:
                raise ValueError("arrow path final segment is shorter than its arrowhead")
            ux, uy = (x2 - x1) / length, (y2 - y1) / length
            shaft_x, shaft_y = x2 - ux * head_length, y2 - uy * head_length
            half_width = 2.4
            perp_x, perp_y = -uy * half_width, ux * half_width
            arrowhead = (
                f'<polygon points="{fmt(x2)},{fmt(y2)} {fmt(shaft_x + perp_x)},{fmt(shaft_y + perp_y)} '
                f'{fmt(shaft_x - perp_x)},{fmt(shaft_y - perp_y)}" fill="{color}"/>'
            )
            render_points[-1] = (shaft_x, shaft_y)
        d = "M " + " L ".join(f"{fmt(x)} {fmt(y)}" for x, y in render_points)
        self.raw(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{fmt(sw)}" '
            f'stroke-linecap="square" stroke-linejoin="miter"{dash_attr}/>'
        )
        if arrowhead:
            self.raw(arrowhead)
        if guard:
            for index in range(len(points) - 1):
                x1, y1 = points[index]
                x2, y2 = points[index + 1]
                self.guarded_segments.append((x1, y1, x2, y2))

    def square(
        self,
        cx: float,
        cy: float,
        size: float,
        *,
        fill: str = PAPER,
        stroke: str = INK,
        sw: float = STROKE,
    ) -> None:
        self.rect(cx - size / 2, cy - size / 2, size, size, fill=fill, stroke=stroke, sw=sw)

    def text(
        self,
        x: float,
        y: float,
        content: str,
        *,
        size: float = 12.0,
        fill: str = BODY,
        anchor: str = "start",
        weight: str | int = "normal",
        family: str = SANS,
        letter_spacing: float = 0.0,
        uppercase: bool = False,
        max_width: float | None = None,
    ) -> None:
        rendered = content.upper() if uppercase else content
        width = estimate_text_width(
            rendered,
            size,
            family=family,
            weight=weight,
            letter_spacing=letter_spacing,
        )
        if max_width is not None and width > max_width:
            raise ValueError(
                f"text overflows its allocation in {self.title!r}: {rendered!r} "
                f"estimated {width:.1f}px > {max_width:.1f}px"
            )
        if anchor == "middle":
            x0, x1 = x - width / 2, x + width / 2
        elif anchor == "end":
            x0, x1 = x - width, x
        elif anchor == "start":
            x0, x1 = x, x + width
        else:
            raise ValueError(f"unsupported text anchor: {anchor}")
        ascent = 0.78 * size
        descent = 0.24 * size
        self.text_boxes.append(TextBox(rendered, x0, x1, y - ascent, y + descent))
        spacing = f' letter-spacing="{fmt(letter_spacing)}"' if letter_spacing else ""
        self.raw(
            f'<text x="{fmt(x)}" y="{fmt(y)}" font-family="{family}" font-size="{fmt(size)}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{spacing}>{esc(rendered)}</text>'
        )

    def segment_text(
        self,
        x: float,
        y: float,
        segments: list[tuple[str, str]],
        *,
        size: float = 12.5,
        family: str = MONO,
        weight: str | int = "normal",
        max_width: float | None = None,
    ) -> None:
        """Append one text element with colored tspans, preserving spaces."""
        content = "".join(part for part, _color in segments)
        width = estimate_text_width(content, size, family=family, weight=weight)
        if max_width is not None and width > max_width:
            raise ValueError(
                f"terminal line overflows its allocation in {self.title!r}: {content!r} "
                f"estimated {width:.1f}px > {max_width:.1f}px"
            )
        self.text_boxes.append(TextBox(content, x, x + width, y - 0.78 * size, y + 0.24 * size))
        tspans = "".join(f'<tspan fill="{color}">{esc(part)}</tspan>' for part, color in segments if part)
        self.raw(
            f'<text x="{fmt(x)}" y="{fmt(y)}" xml:space="preserve" font-family="{family}" '
            f'font-size="{fmt(size)}" font-weight="{weight}">{tspans}</text>'
        )

    def micro(
        self,
        x: float,
        y: float,
        content: str,
        *,
        fill: str = MUTED,
        anchor: str = "start",
        size: float = 10.2,
        weight: str | int = 600,
        max_width: float | None = None,
    ) -> None:
        self.text(
            x,
            y,
            content,
            size=size,
            fill=fill,
            anchor=anchor,
            weight=weight,
            family=MONO,
            letter_spacing=1.25,
            uppercase=True,
            max_width=max_width,
        )

    def validate(self) -> None:
        for box in self.text_boxes:
            if box.x0 < -0.5 or box.x1 > self.width + 0.5 or box.y0 < -0.5 or box.y1 > self.height + 0.5:
                raise ValueError(
                    f"text outside canvas in {self.title!r}: {box.content!r} "
                    f"at ({box.x0:.1f},{box.y0:.1f})–({box.x1:.1f},{box.y1:.1f})"
                )
        for index, first in enumerate(self.text_boxes):
            for second in self.text_boxes[index + 1 :]:
                if first.intersects(second):
                    raise ValueError(
                        f"text collision in {self.title!r}: {first.content!r} "
                        f"({first.x0:.1f},{first.y0:.1f},{first.x1:.1f},{first.y1:.1f}) intersects "
                        f"{second.content!r} ({second.x0:.1f},{second.y0:.1f},{second.x1:.1f},{second.y1:.1f})"
                    )
        for x1, y1, x2, y2 in self.guarded_segments:
            for box in self.text_boxes:
                if _segment_intersects_text(box, x1, y1, x2, y2):
                    raise ValueError(
                        f"connector intersects text in {self.title!r}: {box.content!r} "
                        f"near segment ({x1:.1f},{y1:.1f})–({x2:.1f},{y2:.1f})"
                    )

    def render(self) -> str:
        self.validate()
        inner = "\n".join(
            [
                f"<title>{esc(self.title)}</title>",
                f"<desc>{esc(self.description)}</desc>",
                *self.elements,
            ]
        )
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(self.width)}" height="{fmt(self.height)}" '
            f'viewBox="0 0 {fmt(self.width)} {fmt(self.height)}" shape-rendering="geometricPrecision" '
            f'text-rendering="optimizeLegibility">\n{inner}\n</svg>\n'
        )


def frame(fig: Figure) -> None:
    fig.rect(0.5, 0.5, fig.width - 1, fig.height - 1, fill=PAPER, stroke=RULE, sw=1)


def header(fig: Figure, left: str, right: str) -> None:
    fig.micro(48, 35, left, fill=INK)
    fig.micro(fig.width - 48, 35, right, fill=MUTED, anchor="end")
    fig.line(48, 56, fig.width - 48, 56, color=HAIRLINE, sw=1)


def process_card(
    fig: Figure,
    x: float,
    y: float,
    w: float,
    h: float,
    number: str,
    title: str,
    lines: list[str],
    *,
    accent: bool = False,
) -> None:
    fig.rect(x, y, w, h, fill=PANEL_BLUE if accent else PAPER, stroke=BLUE if accent else HAIRLINE, sw=1)
    fig.text(x + 16, y + 25, number, size=10.0, fill=BLUE, family=MONO, weight=600)
    fig.text(
        x + 43,
        y + 25,
        title,
        size=10.4,
        fill=INK,
        family=MONO,
        weight=600,
        letter_spacing=0.65,
        uppercase=True,
        max_width=w - 59,
    )
    fig.line(x + 16, y + 38, x + w - 16, y + 38, color=RULE, sw=1)
    for index, line in enumerate(lines):
        fig.text(x + 16, y + 62 + index * 19, line, size=11.2, fill=MUTED, max_width=w - 32)


def _rect_edge_point(cx: float, cy: float, hw: float, hh: float, tx: float, ty: float) -> tuple[float, float]:
    dx, dy = tx - cx, ty - cy
    candidates: list[float] = []
    if dx:
        candidates.append(hw / abs(dx))
    if dy:
        candidates.append(hh / abs(dy))
    if not candidates:
        return cx, cy
    t = min(candidates)
    return cx + dx * t, cy + dy * t


def _shortened_end(x1: float, y1: float, x2: float, y2: float, amount: float) -> tuple[float, float]:
    length = math.hypot(x2 - x1, y2 - y1)
    if length <= amount:
        return x2, y2
    ratio = (length - amount) / length
    return x1 + (x2 - x1) * ratio, y1 + (y2 - y1) * ratio


def render_hero() -> str:
    fig = Figure(
        1200,
        560,
        title="One verification control plane across science and engineering domains",
        description=(
            "A disciplined radial diagram connecting biology, materials science, optics, "
            "semiconductors, finance, and infrastructure to one verification control plane."
        ),
    )
    frame(fig)
    header(fig, "LISA / domain topology", "implemented domains · research directions")

    cx, cy = 600.0, 315.0
    card_x, card_y, card_w, card_h = 450.0, 246.0, 300.0, 138.0

    nodes = [
        ("infrastructure", "executable fixture suite", 600.0, 129.0, "top", True),
        ("manufacturing design", "geometric oracle library", 916.0, 221.0, "right", True),
        ("semiconductors", "process + equipment research", 916.0, 407.0, "right", False),
        ("optics", "computational lithography research", 600.0, 499.0, "bottom", False),
        ("materials", "inverse-design research", 284.0, 407.0, "left", False),
        ("biology", "biomanufacturing-control research", 284.0, 221.0, "left", False),
    ]

    # Hairline radial connectors first; type and nodes sit above them.
    for _label, _sub, nx, ny, _side, _current in nodes:
        sx, sy = _rect_edge_point(cx, cy, card_w / 2, card_h / 2, nx, ny)
        ex, ey = _shortened_end(sx, sy, nx, ny, 8.0)
        fig.line(sx, sy, ex, ey, color=CONNECTOR, sw=1, guard=True)

    fig.rect(card_x, card_y, card_w, card_h, fill=PANEL_BLUE, stroke=BLUE, sw=1.2)
    fig.micro(cx, card_y + 27, "LISA", fill=BLUE, anchor="middle")
    fig.text(cx, card_y + 54, "VERIFICATION", size=19, fill=INK, anchor="middle", weight=600)
    fig.text(cx, card_y + 81, "CONTROL PLANE", size=19, fill=INK, anchor="middle", weight=600)
    fig.text(
        cx,
        card_y + 103,
        "solver proposes · oracle decides",
        size=10.8,
        fill=MUTED,
        anchor="middle",
        family=MONO,
        max_width=card_w - 28,
    )
    fig.text(
        cx,
        card_y + 120,
        "evidence replays",
        size=10.8,
        fill=MUTED,
        anchor="middle",
        family=MONO,
        max_width=card_w - 28,
    )

    for label, sub, nx, ny, side, current in nodes:
        fig.square(nx, ny, 7, fill=BLUE if current else PAPER, stroke=BLUE if current else INK, sw=1)
        if side == "right":
            tx, anchor = nx + 22, "start"
            ty, sy = ny - 4, ny + 14
        elif side == "left":
            tx, anchor = nx - 22, "end"
            ty, sy = ny - 4, ny + 14
        elif side == "top":
            tx, anchor = nx, "middle"
            ty, sy = ny - 34, ny - 17
        else:
            tx, anchor = nx, "middle"
            ty, sy = ny + 24, ny + 42
        fig.text(tx, ty, label, size=14.2, fill=INK, anchor=anchor, weight=600, max_width=225)
        fig.text(tx, sy, sub, size=10.8, fill=MUTED, anchor=anchor, family=MONO, max_width=250)

    return fig.render()


def render_control_plane() -> str:
    fig = Figure(
        1120,
        550,
        title="LISA control plane: solver proposes, oracle decides, evidence replays",
        description=(
            "A grid process diagram of task inputs, isolated solver proposal, independent "
            "verification, replayable evidence, and the post-training feedback loop."
        ),
    )
    frame(fig)
    header(fig, "LISA / control plane", "patch generation + offline validation")

    # Control-plane inputs are one rectangular, internally divided input block.
    fig.rect(48, 96, 230, 190, fill=PANEL, stroke=HAIRLINE)
    fig.micro(64, 119, "control-plane inputs", fill=INK)
    fig.text(64, 145, "01", size=10, fill=BLUE, family=MONO, weight=600)
    fig.text(91, 145, "domain pack", size=10.4, fill=INK, family=MONO, weight=600,
             letter_spacing=0.65, uppercase=True, max_width=160)
    fig.text(64, 168, "fixture tasks + expectations", size=11.1, fill=MUTED, max_width=198)
    fig.text(64, 185, "domain oracles + fixtures", size=11.1, fill=MUTED, max_width=198)
    fig.line(64, 204, 262, 204, color=HAIRLINE)
    fig.text(64, 229, "02", size=10, fill=BLUE, family=MONO, weight=600)
    fig.text(91, 229, "isolated workspace", size=10.4, fill=INK, family=MONO, weight=600,
             letter_spacing=0.65, uppercase=True, max_width=170)
    fig.text(64, 252, "copied inputs only", size=11.1, fill=MUTED, max_width=198)
    fig.text(64, 269, "original fixtures hash-locked", size=11.1, fill=MUTED, max_width=198)

    # Main proposal → decision → evidence path.
    process_card(
        fig,
        320,
        130,
        200,
        120,
        "03",
        "solver adapter",
        ["mock · endpoint · external", "returns a unified diff only"],
    )
    process_card(
        fig,
        575,
        130,
        215,
        120,
        "04",
        "independent oracle",
        ["domain verifiers execute", "execution decides correctness"],
        accent=True,
    )
    process_card(
        fig,
        848,
        130,
        224,
        120,
        "05",
        "evidence bundle",
        ["SHA-256 artifact hashes", "provider-independent replay"],
    )

    boundary_x = 547.5
    fig.micro(boundary_x, 112, "trust boundary", fill=MUTED, anchor="middle", size=9.5)
    fig.line(boundary_x, 124, boundary_x, 270, color=CONNECTOR, sw=1, dash="3 5", guard=True)

    fig.line(278, 190, 313, 190, color=FAINT, sw=ARROW_STROKE, arrow="neutral", guard=True)
    fig.line(520, 190, 568, 190, color=FAINT, sw=ARROW_STROKE, arrow="neutral", guard=True)
    fig.line(790, 190, 841, 190, color=FAINT, sw=ARROW_STROKE, arrow="neutral", guard=True)
    fig.text(296, 174, "input", size=9.4, fill=MUTED, anchor="middle", family=MONO)
    fig.text(530, 174, "diff", size=9.4, fill=MUTED, anchor="middle", family=MONO)
    fig.text(819, 174, "verdict", size=9.4, fill=MUTED, anchor="middle", family=MONO)

    # Post-training loop: verified evidence moves right-to-left through the
    # data-manufacturing lane, then the promoted checkpoint re-enters as a solver.
    panel_x, panel_y, panel_w, panel_h = 320, 302, 752, 126
    fig.rect(panel_x, panel_y, panel_w, panel_h, fill=PAPER, stroke=HAIRLINE)
    fig.micro(panel_x + panel_w / 2, panel_y + 22, "post-training loop", fill=COPPER, anchor="middle")

    station_y, station_h, station_w = 346, 56, 152
    stations = [
        (884, "evidence selection", "oracle-passed bundles"),
        (704, "dataset construction", "filtered rows + pairs"),
        (524, "training", "SFT · QLoRA · DPO"),
        (344, "promotion gate", "strict pass^k regression"),
    ]
    for station_index, (sx, title, body) in enumerate(stations):
        fig.rect(sx, station_y, station_w, station_h, fill=PANEL, stroke=HAIRLINE)
        fig.text(
            sx + station_w / 2,
            station_y + station_h + 17,
            f"{6 + station_index:02d}",
            size=8.8,
            fill=COPPER,
            anchor="middle",
            family=MONO,
            weight=600,
        )
        fig.text(
            sx + 12,
            station_y + 21,
            title,
            size=9.7,
            fill=INK,
            family=MONO,
            weight=600,
            letter_spacing=0.35,
            uppercase=True,
            max_width=station_w - 24,
        )
        fig.text(sx + 12, station_y + 41, body, size=10.7, fill=MUTED, max_width=station_w - 24)

    # Copper feedback connectors.  Arrows point in the direction of data flow.
    fig.line(960, 250, 960, 339, color=COPPER, sw=ARROW_STROKE, arrow="copper", guard=True)
    fig.text(970, 283, "verified outcomes", size=9.4, fill=COPPER, family=MONO)
    for x1, x2 in ((884, 856), (704, 676), (524, 496)):
        fig.line(x1, station_y + station_h / 2, x2, station_y + station_h / 2,
                 color=COPPER, sw=ARROW_STROKE, arrow="copper", guard=True)
    fig.line(420, 346, 420, 257, color=COPPER, sw=ARROW_STROKE, arrow="copper", guard=True)
    fig.text(432, 283, "promoted checkpoint", size=9.4, fill=COPPER, family=MONO)

    # Invariants are set as a restrained footnote grid, not as a warning banner.
    fig.line(48, 456, 1072, 456, color=HAIRLINE)
    columns = [
        (48, "solver isolation", "Verifier expectations remain confined to the oracle."),
        (408, "patch confinement", "Writes stay inside the copied workspace."),
        (768, "correctness authority", "Only verifier output records correctness."),
    ]
    for x, label, body in columns:
        fig.micro(x, 478, label, fill=INK, size=9.6)
        fig.text(x, 499, body, size=11.2, fill=MUTED, max_width=300)
    fig.line(388, 466, 388, 510, color=RULE)
    fig.line(748, 466, 748, 510, color=RULE)

    return fig.render()


def render_research_program() -> str:
    fig = Figure(
        1120,
        590,
        title="LISA research program maturity",
        description=(
            "A minimal status table-timeline for verification depth, the post-training "
            "spine, operational ontologies, and physical AI with autonomous agents."
        ),
    )
    frame(fig)
    header(fig, "LISA / research program", "maturity by verification status")

    x0, x1, x2, x3 = 48, 308, 718, 1072
    table_y, header_h, row_h = 84, 52, 94
    table_h = header_h + row_h * 4
    fig.rect(x0, table_y, x3 - x0, table_h, fill=PAPER, stroke=HAIRLINE)
    fig.rect(x0, table_y, x3 - x0, header_h, fill=PANEL, stroke=HAIRLINE)

    # Column and timeline-grid rules.
    for x in (x1, x2):
        fig.line(x, table_y, x, table_y + table_h, color=HAIRLINE)
    col_w = (x3 - x2) / 4
    centers = [x2 + col_w * (i + 0.5) for i in range(4)]
    for i in range(1, 4):
        x = x2 + col_w * i
        fig.line(x, table_y, x, table_y + table_h, color=RULE)

    fig.micro(x0 + 16, table_y + 32, "lane", fill=INK, size=9.5)
    fig.micro(x1 + 16, table_y + 32, "mechanism / evidence", fill=INK, size=9.5)
    heading_data = [
        (centers[0], ["shipped"]),
        (centers[1], ["implemented"]),
        (centers[2], ["active", "research"]),
        (centers[3], ["direction"]),
    ]
    for cx, lines in heading_data:
        if len(lines) == 1:
            fig.micro(cx, table_y + 32, lines[0], fill=MUTED, anchor="middle", size=8.9)
        else:
            fig.micro(cx, table_y + 24, lines[0], fill=MUTED, anchor="middle", size=8.9)
            fig.micro(cx, table_y + 39, lines[1], fill=MUTED, anchor="middle", size=8.9)

    rows = [
        {
            "number": "01",
            "title": ["Verification depth"],
            "evidence": "verifier-contract · oracle",
            "mechanism": [
                "infrastructure fixture oracles · numeric tolerance provenance",
                "frozen regression bands · provider-independent evidence replay",
            ],
            "status_index": 0,
            "proof": "8 fixtures",
            "tone": "blue",
        },
        {
            "number": "02",
            "title": ["Post-training spine"],
            "evidence": "training-loop-architecture · runpod",
            "mechanism": [
                "solver-visible trajectories · verification-filtered SFT",
                "correction-pair DPO · strict pass^k promotion gates",
            ],
            "status_index": 1,
            "proof": "mock-backed",
            "tone": "blue",
        },
        {
            "number": "03",
            "title": ["Operational ontologies"],
            "evidence": "ontology-grounded-environments",
            "mechanism": [
                "SHACL shapes as first-class verifiers · typed objects/actions",
                "NIST QIF + OntoSTEP anchors · certain-answer foundations",
            ],
            "status_index": 2,
            "proof": "literature",
            "tone": "copper",
        },
        {
            "number": "04",
            "title": ["Physical AI / belief models", "autonomous agents"],
            "evidence": "research-backlog",
            "mechanism": [
                "belief-state estimation under partial observability",
                "prediction–correction world models · oracle-verified evidence",
            ],
            "status_index": 3,
            "proof": "R1–R4",
            "tone": "neutral",
        },
    ]

    for row_index, row in enumerate(rows):
        top = table_y + header_h + row_index * row_h
        if row_index:
            fig.line(x0, top, x3, top, color=HAIRLINE)
        mid = top + 47

        fig.text(x0 + 16, top + 27, row["number"], size=10, fill=BLUE, family=MONO, weight=600)
        title_y = top + 27
        for title_line in row["title"]:
            fig.text(x0 + 46, title_y, title_line, size=13.5, fill=INK, weight=600, max_width=x1 - x0 - 62)
            title_y += 19
        fig.text(x0 + 16, top + 73, row["evidence"], size=9.5, fill=MUTED, family=MONO,
                 max_width=x1 - x0 - 32)

        mechanism_y = top + 30
        for line in row["mechanism"]:
            fig.text(x1 + 16, mechanism_y, line, size=11.2, fill=BODY, max_width=x2 - x1 - 32)
            mechanism_y += 21

        # A quiet baseline and column ticks make the maturity matrix readable
        # without turning the lanes into bubbles or progress bars.
        fig.line(x2 + 8, mid, x3 - 8, mid, color=RULE)
        for cx in centers:
            fig.line(cx, mid - 3, cx, mid + 3, color=HAIRLINE)
        marker_x = centers[row["status_index"]]
        if row["tone"] == "blue":
            fig.square(marker_x, mid, 8, fill=BLUE, stroke=BLUE)
        elif row["tone"] == "copper":
            fig.square(marker_x, mid, 8, fill=COPPER, stroke=COPPER)
        else:
            fig.square(marker_x, mid, 8, fill=PAPER, stroke=MUTED)
        fig.text(marker_x, mid + 24, row["proof"], size=10.0, fill=MUTED, anchor="middle", family=MONO,
                 max_width=col_w - 6)

    fig.line(x0, 532, x3, 532, color=HAIRLINE)
    fig.micro(x0, 554, "status note", fill=INK, size=9.5)
    fig.text(
        x0 + 112,
        554,
        "Status denotes control-plane maturity; mock-backed fixtures exercise harness wiring.",
        size=10.8,
        fill=MUTED,
        max_width=x3 - x0 - 112,
    )
    return fig.render()


def render_ecosystem_tree() -> str:
    """Render the ecosystem composition matrix.

    The former Unicode tree is replaced with a typographic matrix: external
    substrates on the left, the control-plane contract in the middle, and the
    portable output on the right.
    """
    fig = Figure(
        1120,
        660,
        title="LISA ecosystem composition matrix",
        description=(
            "A typographic matrix showing how solvers, models, oracles, evidence, "
            "post-training infrastructure, and domains compose with the control plane."
        ),
    )
    frame(fig)
    header(fig, "LISA / composition matrix", "external systems → contracts → outputs")

    x0 = 48
    widths = [150, 370, 340, 164]
    xs = [x0]
    for width in widths:
        xs.append(xs[-1] + width)
    x3 = xs[-1]
    table_y, header_h, row_h = 84, 48, 78
    row_count = 6
    table_h = header_h + row_h * row_count

    fig.rect(x0, table_y, x3 - x0, table_h, fill=PAPER, stroke=HAIRLINE)
    fig.rect(x0, table_y, x3 - x0, header_h, fill=PANEL, stroke=HAIRLINE)
    for x in xs[1:-1]:
        fig.line(x, table_y, x, table_y + table_h, color=HAIRLINE)

    headings = ["layer", "bring your own", "control-plane contract", "portable output"]
    for index, heading in enumerate(headings):
        fig.micro(xs[index] + 16, table_y + 30, heading, fill=INK, size=9.4)
    # The contract column is the control-plane seam; one blue rule, not a color code.
    fig.line(xs[2], table_y + header_h - 1, xs[3], table_y + header_h - 1, color=BLUE, sw=1.2)

    rows = [
        (
            "01",
            "solvers",
            ["deterministic mock · Claude Code · Codex CLI", "custom commands through the external provider"],
            ["managed adapters or manual inspect → edit → verify;", "unified diffs against the workspace only"],
            "trajectories",
        ),
        (
            "02",
            "models",
            ["OpenAI-compatible endpoints", "Hugging Face pinned-revision snapshots"],
            ["explicit base URL and model;", "one response shaped as a unified diff"],
            "proposals",
        ),
        (
            "03",
            "oracles",
            ["Dockerfile · GitHub Actions · Kubernetes · OpenTofu", "build123d + OpenCASCADE CAD constraints"],
            ["independent verifier contract;", "measured evidence supports each verdict"],
            "verdicts",
        ),
        (
            "04",
            "evidence",
            ["JSON schemas · SHA-256 manifests", "local filesystem · S3-compatible stores"],
            ["sealed bundles with SHA-256 manifests;", "provider-independent replay"],
            "audit trail",
        ),
        (
            "05",
            "post-training",
            ["TRL + PEFT reference trainers", "vLLM serving · pass^k evaluation backends"],
            ["oracle-filtered datasets;", "strict pass^k promotion gates"],
            "checkpoints",
        ),
        (
            "06",
            "domains",
            ["infrastructure configuration · manufacturing design", "ontology and scientific research lanes in docs/"],
            ["domain packs bind task fixtures,", "workspaces, and executable oracles"],
            "fixtures + evidence",
        ),
    ]

    for row_index, (number, layer, substrate, contract, output) in enumerate(rows):
        top = table_y + header_h + row_index * row_h
        if row_index:
            fig.line(x0, top, x3, top, color=HAIRLINE)
        center_y = top + row_h / 2

        fig.text(xs[0] + 16, top + 28, number, size=9.8, fill=BLUE, family=MONO, weight=600)
        fig.text(xs[0] + 16, top + 51, layer, size=10.6, fill=INK, family=MONO, weight=600,
                 letter_spacing=0.45, uppercase=True, max_width=widths[0] - 32)

        for line_index, line in enumerate(substrate):
            fig.text(xs[1] + 16, center_y - 7 + line_index * 19, line, size=11.1, fill=BODY,
                     max_width=widths[1] - 32)
        for line_index, line in enumerate(contract):
            fig.text(xs[2] + 16, center_y - 7 + line_index * 19, line, size=11.1, fill=BODY,
                     max_width=widths[2] - 32)
        output_lines = output.split(" ")
        if len(output_lines) > 1 and estimate_text_width(output, 10.4, family=MONO) > widths[3] - 32:
            for line_index, line in enumerate(output_lines):
                fig.text(xs[3] + 16, center_y - 7 + line_index * 18, line, size=10.4, fill=BLUE,
                         family=MONO, max_width=widths[3] - 32)
        else:
            fig.text(xs[3] + 16, center_y + 4, output, size=10.4, fill=BLUE, family=MONO,
                     max_width=widths[3] - 32)

    foot_y = table_y + table_h + 28
    fig.micro(x0, foot_y, "contract rule", fill=INK, size=9.5)
    fig.text(
        x0 + 120,
        foot_y,
        "Implemented rows name code paths in src/lisa. Research lanes are labeled in docs/.",
        size=10.8,
        fill=MUTED,
        max_width=x3 - x0 - 120,
    )
    return fig.render()


def render_terminal() -> str:
    fig = Figure(
        1120,
        560,
        title="Offline fixture-suite terminal capture",
        description=(
            "Monospaced capture of the deterministic offline demo, suite run, oracle "
            "generation, and provider-independent replay; machine-specific paths abbreviated."
        ),
    )
    frame(fig)

    panel_x, panel_y, panel_w, panel_h = 48, 38, 1024, 474
    fig.rect(panel_x, panel_y, panel_w, panel_h, fill=DARK, stroke=DARK_LINE, sw=1)
    fig.rect(panel_x, panel_y, panel_w, 40, fill=DARK_RAISED, stroke=DARK_LINE, sw=1)
    fig.micro(panel_x + 20, panel_y + 25, "LISA / offline fixture run", fill=DARK_TEXT, size=9.6)
    fig.micro(panel_x + panel_w - 20, panel_y + 25, "local fixtures · offline replay", fill=DARK_MUTED,
            anchor="end", size=9.6)

    lines: list[list[tuple[str, str]]] = [
        [("$", DARK_BLUE), (" lisa demo", DARK_TEXT)],
        [("lisa demo: ", DARK_MUTED), ("status=solved", DARK_BLUE)],
        [("task=dockerfile-latest-no-user iterations=1", DARK_MUTED)],
        [("evidence=.lisa/demo/dockerfile-latest-no-user-…/evidence.json", DARK_MUTED)],
        [("report=.lisa/demo/dockerfile-latest-no-user-…/report.md", DARK_MUTED)],
        [("The deterministic mock proposed a patch; the independent verifier decided the result.", DARK_TEXT)],
        [],
        [("$", DARK_BLUE), (" lisa run --suite fixtures/infra-config --out .lisa/check", DARK_TEXT)],
        [("lisa suite: ", DARK_MUTED), ("tasks=8 ", DARK_MUTED), ("solved=8", DARK_BLUE)],
        [("summary=.lisa/check/suite-summary.json", DARK_MUTED)],
        [("report=.lisa/check/suite-report.md", DARK_MUTED)],
        [],
        [("$", DARK_BLUE), (" lisa oracle --suite fixtures/infra-config --out docs/oracle.md", DARK_TEXT)],
        [("lisa oracle: ", DARK_MUTED), ("passed=true", DARK_BLUE), (" tasks=8", DARK_MUTED)],
        [("numeric_checks=2 replay_failures=0", DARK_MUTED)],
        [("page=docs/oracle.md", DARK_MUTED)],
        [],
        [("$", DARK_BLUE), (" lisa replay .lisa/check/bundles/dockerfile-add-cmd-missing-…/evidence.json --out .lisa/replay", DARK_TEXT)],
        [("lisa replay: ", DARK_MUTED), ("passed=true", DARK_BLUE), (" original=solved reverified=solved", DARK_MUTED)],
        [("replay_json=.lisa/replay/replay.json", DARK_MUTED)],
        [("replay_report=.lisa/replay/replay-report.md", DARK_MUTED)],
    ]

    x = panel_x + 20
    y = panel_y + 68
    line_height = 19
    content_width = panel_w - 40
    for segments in lines:
        if segments:
            fig.segment_text(x, y, segments, size=12.5, max_width=content_width)
        y += line_height

    fig.micro(48, 540, "captured offline · paths abbreviated", fill=MUTED, size=9.3)
    fig.text(
        348,
        540,
        "fixture pass counts are harness regression evidence",
        size=10.4,
        fill=MUTED,
        max_width=724,
    )
    return fig.render()


def main() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    figures = {
        "hero.svg": render_hero(),
        "control-plane.svg": render_control_plane(),
        "terminal-demo.svg": render_terminal(),
        "research-program.svg": render_research_program(),
        "ecosystem-tree.svg": render_ecosystem_tree(),
    }
    for name, content in figures.items():
        path = MEDIA / name
        path.write_text(content, encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
