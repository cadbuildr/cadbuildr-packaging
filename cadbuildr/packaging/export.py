"""Layered dieline export through flatpack's nesting and writers.

flatpack writes the ``CUT`` (outline, holes, slits), ``ENGRAVE`` (label) and
``SHEET`` (sheet border) layers; this module adds the converting layers a
die maker reads, in the same sheet coordinates:

* ``CREASE`` — every fold line plus the non-folding creases;
* ``PERF`` — perforations, drawn as the cut / tie pattern of the rule;
* ``GLUE`` — glue areas (manufacturer's joint, crash-lock glue).

::

    svg = dieline_svg(carton)            # one blank on its own sheet
    dxf = dieline_dxf([box] * 6, sheet="Corrugated 1600 x 1200")  # nested
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from cadbuildr.flatpack import SheetLayout, nest, to_dxf, to_svg
from cadbuildr.flatpack import geometry2d as g2
from cadbuildr.flatpack.export import _SHEET_GAP

from .board import resolve_sheet_size
from .dieline import BlankPart, Dieline

LAYERS = ("CREASE", "PERF", "GLUE")
_DXF_COLORS = {"CREASE": 5, "PERF": 3, "GLUE": 2}
_SVG_STYLE = {
    "CREASE": 'fill="none" stroke="#0057ff" stroke-width="0.25" stroke-dasharray="3 1.5"',
    "PERF": 'fill="none" stroke="#0a9b2c" stroke-width="0.25"',
    "GLUE": 'fill="#ffd400" fill-opacity="0.35" stroke="#c9a400" stroke-width="0.15"',
}


def dielines_of(obj: Any) -> List[Dieline]:
    """Every dieline of a :class:`Dieline`, a folded box / insert, or a list."""
    if isinstance(obj, Dieline):
        return [obj]
    if isinstance(obj, (list, tuple)):
        out: List[Dieline] = []
        for o in obj:
            out.extend(dielines_of(o))
        return out
    dls = getattr(obj, "dielines", None)
    if callable(dls):
        return list(dls())
    dl = getattr(obj, "dieline", None)
    if isinstance(dl, Dieline):
        return [dl]
    raise TypeError(f"no dieline in {type(obj).__name__}")


def blanks(
    obj: Any, sheet: Union[str, Tuple[float, float], None] = None
) -> List[BlankPart]:
    size = resolve_sheet_size(sheet) if sheet is not None else None
    parts = []
    for i, dl in enumerate(dielines_of(obj)):
        kw = {"sheet_size": size} if size else {"sheet_size": _default_sheet(dl)}
        parts.append(dl.flat_part(label=dl.name, **kw))
    return parts


def _default_sheet(dl: Dieline) -> Tuple[float, float]:
    """The smallest standard sheet the blank fits (or the blank plus margins)."""
    from .board import SHEET_SIZES

    w, h = dl.size
    kind = "Corrugated" if dl.board.kind == "corrugated" else ""
    fits = []
    for name, (sx, sy) in SHEET_SIZES.items():
        if kind and not name.startswith(kind):
            continue
        if not kind and name.startswith("Corrugated"):
            continue
        if (w + 10 <= sx and h + 10 <= sy) or (h + 10 <= sx and w + 10 <= sy):
            fits.append((sx * sy, (sx, sy)))
    if fits:
        return min(fits)[1]
    return (max(w, h) + 20.0, min(w, h) + 20.0)


def layout(
    obj: Any,
    sheet: Union[str, Tuple[float, float], None] = None,
    spacing: float = 6.0,
    margin: float = 10.0,
) -> List[SheetLayout]:
    """Blanks nested on standard sheets (flatpack shelf nesting)."""
    parts = blanks(obj, sheet)
    size = resolve_sheet_size(sheet) if sheet is not None else None
    return nest(parts, sheet_size=size, spacing=spacing, margin=margin)


def _as_layouts(obj: Any, sheet=None) -> List[SheetLayout]:
    if isinstance(obj, SheetLayout):
        return [obj]
    if (
        isinstance(obj, (list, tuple))
        and obj
        and all(isinstance(o, SheetLayout) for o in obj)
    ):
        return list(obj)
    return layout(obj, sheet)


def perforation_segments(
    line: Sequence[Tuple[float, float]], cut: float = 6.0, tie: float = 3.0
) -> List[List[Tuple[float, float]]]:
    """A perforation line as its cut segments (``cut`` mm of rule, ``tie`` mm gap)."""
    out = []
    for a, b in zip(line, line[1:]):
        L = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        u = 0.0
        while u < L - 1e-9:
            u1 = min(L, u + cut)
            out.append(
                [
                    g2._add(a, g2._mul(g2._sub(b, a), u / L)),
                    g2._add(a, g2._mul(g2._sub(b, a), u1 / L)),
                ]
            )
            u = u1 + tie
    return out


def _extra(layouts: List[SheetLayout]):
    """(layer, closed, points) of the converting lines in sheet coordinates."""
    y_off = 0.0
    for sheet in layouts:
        for pl in sheet.placements:
            part = pl.part
            if not isinstance(part, BlankPart):
                continue

            def m(p):
                x, y = pl.map(p)
                return (x, y + y_off)

            for c in part.creases:
                yield "CREASE", False, [m(p) for p in c]
            for line in part.perfs:
                for seg in perforation_segments(line):
                    yield "PERF", False, [m(p) for p in seg]
            for ring in part.glue:
                yield "GLUE", True, [m(p) for p in ring]
        y_off += sheet.size[1] + _SHEET_GAP


def dieline_svg(obj: Any, sheet=None) -> str:
    """SVG (mm): flatpack's CUT / ENGRAVE / SHEET plus CREASE / PERF / GLUE groups."""
    layouts = _as_layouts(obj, sheet)
    base = to_svg(layouts, compensate=False)
    height = sum(s.size[1] for s in layouts) + _SHEET_GAP * (len(layouts) - 1)
    groups: Dict[str, List[str]] = {k: [] for k in LAYERS}
    for layer, closed, pts in _extra(layouts):
        d = "M " + " L ".join(f"{x:.3f},{height - y:.3f}" for x, y in pts)
        groups[layer].append(f'<path d="{d}{" Z" if closed else ""}"/>')
    extra = []
    for name in LAYERS:
        extra.append(f'<g id="{name}" {_SVG_STYLE[name]}>')
        extra.extend(groups[name])
        extra.append("</g>")
    return base.replace("</svg>", "\n".join(extra) + "\n</svg>")


def dieline_dxf(obj: Any, sheet=None) -> str:
    """ASCII DXF (R12, mm): flatpack's CUT / ENGRAVE / SHEET plus CREASE / PERF / GLUE layers."""
    layouts = _as_layouts(obj, sheet)
    base = to_dxf(layouts, compensate=False)
    rows: List[str] = []

    def put(code: int, value: Any) -> None:
        rows.append(str(code))
        rows.append(f"{value:.4f}" if isinstance(value, float) else str(value))

    layer_rows: List[str] = []
    for name in LAYERS:
        layer_rows += [
            "0",
            "LAYER",
            "2",
            name,
            "70",
            "0",
            "62",
            str(_DXF_COLORS[name]),
            "6",
            "CONTINUOUS",
        ]
    for layer, closed, pts in _extra(layouts):
        put(0, "POLYLINE"), put(8, layer), put(66, 1), put(70, 1 if closed else 0)
        for x, y in pts:
            put(0, "VERTEX"), put(8, layer), put(10, float(x)), put(20, float(y))
        put(0, "SEQEND"), put(8, layer)
    head = "2\nLAYER\n70\n3\n"
    if (
        head not in base or "0\nENDTAB\n" not in base
    ):  # pragma: no cover - flatpack format changed
        raise RuntimeError("flatpack DXF layout not recognised")
    out = base.replace(head, f"2\nLAYER\n70\n{3 + len(LAYERS)}\n", 1)
    out = out.replace("0\nENDTAB\n", "\n".join(layer_rows) + "\n0\nENDTAB\n", 1)
    tail = "0\nENDSEC\n0\nEOF\n"
    i = out.rindex(tail)
    return out[:i] + ("\n".join(rows) + "\n" if rows else "") + out[i:]


def board_usage(obj: Any, sheet=None) -> Dict[str, Any]:
    """Board area per blank and the nested sheets: what one run costs."""
    layouts = _as_layouts(obj, sheet)
    blanks_ = [
        p.part for s in layouts for p in s.placements if isinstance(p.part, BlankPart)
    ]
    sheet_area = sum(s.size[0] * s.size[1] for s in layouts) * 1e-6
    blank_area = sum(b.dieline.area for b in blanks_) * 1e-6
    cost = 0.0
    for s in layouts:
        price = s.stock.price
        cost += price
    return {
        "blanks": len(blanks_),
        "sheets": len(layouts),
        "sheet_size": [list(s.size) for s in layouts],
        "blank_area_m2": round(blank_area, 5),
        "board_area_per_box_m2": round(blank_area / max(1, len(blanks_)), 5),
        "sheet_area_m2": round(sheet_area, 5),
        "sheet_area_per_box_m2": round(sheet_area / max(1, len(blanks_)), 5),
        "utilization": round(blank_area / sheet_area, 4) if sheet_area else 0.0,
        "board_cost": round(cost, 3),
        "board_cost_per_box": round(cost / max(1, len(blanks_)), 3),
    }
