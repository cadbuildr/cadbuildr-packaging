"""Inserts: slotted cross-dividers and die-cut pads with product cut-outs.

* :class:`PartitionSet` — a cell partition: long strips slotted from the top,
  cross strips slotted from the bottom, half the height each, slot width
  ``t + clearance`` so they slide together. Cells are equal.
* :class:`DieCutInsert` — a flat pad with product cut-outs from a 2D outline
  (``"x,y x,y ..."``, flatpack's point syntax) in a grid; the check keeps the
  board between cut-outs and to the pad edge above ``max(3 t, 3 mm)``.

Each strip / pad is a :class:`~cadbuildr.packaging.dieline.Dieline` with one
panel (no folds), so nesting and the layered export work as for boxes.

Estimated: partition clearance (0.5 mm on the slot, 1 mm to the box wall),
minimum web ``max(3 t, 3 mm)``.
"""

from __future__ import annotations

from typing import List, Tuple

import numpy as np

from cadbuildr.flatpack import parse_points
from cadbuildr.flatpack import geometry2d as g2
from cadbuildr.foundation import Assembly, StringParameter, make_anchor
from cadbuildr.foundation.checks import issue
from cadbuildr.foundation.library import Num, OneOf, assembly

from .board import BOARDS, Board, resolve_board
from .dieline import Dieline
from .errors import InsertError
from .folded import BoardPanel

__all__ = ["DieCutInsert", "PartitionSet", "partition_strips"]

_BOARD_NAMES = list(BOARDS)


def partition_strips(
    L: float,
    W: float,
    H: float,
    board: Board,
    n_long: int,
    n_cross: int,
    clearance: float = 0.5,
    wall_gap: float = 1.0,
) -> Tuple[List[Dieline], List[float], List[float]]:
    """Strip dielines plus the long-strip y and cross-strip x positions
    (centre lines, inside the box ``L x W``)."""
    if n_long < 0 or n_cross < 0 or n_long + n_cross == 0:
        raise InsertError("a partition needs at least one strip")
    t = board.t
    ys = [W * (j + 1) / (n_long + 1) for j in range(n_long)]
    xs = [L * (i + 1) / (n_cross + 1) for i in range(n_cross)]
    sw = t + clearance
    half = H / 2.0
    min_web = max(3 * t, 3.0)
    for lo, hi, what in ((0.0, L, xs), (0.0, W, ys)):
        pos = [lo] + list(what) + [hi]
        if min(b - a for a, b in zip(pos, pos[1:])) < sw + min_web:
            raise InsertError(
                f"cells too small for {len(what)} strips with {t:g} mm board"
            )
    if H < 2 * min_web:
        raise InsertError(
            f"partition height {H} too low for slots ({2 * min_web:.1f} mm minimum)"
        )
    out = []
    lx0, lx1 = wall_gap, L - wall_gap
    for j, y in enumerate(ys):
        ring = [(lx0, 0.0), (lx1, 0.0), (lx1, H)]
        for x in sorted(xs, reverse=True):  # slots from the top
            ring += [
                (x + sw / 2, H),
                (x + sw / 2, H - half),
                (x - sw / 2, H - half),
                (x - sw / 2, H),
            ]
        ring += [(lx0, H)]
        dl = Dieline(f"long divider {j + 1}", board, "partition", (L, W, H))
        dl.add("strip", ring, role="insert")
        out.append(dl)
    cy0, cy1 = wall_gap, W - wall_gap
    for i, x in enumerate(xs):
        ring = [(cy0, 0.0)]
        for y in sorted(ys):  # slots from the bottom
            ring += [
                (y - sw / 2, 0.0),
                (y - sw / 2, half),
                (y + sw / 2, half),
                (y + sw / 2, 0.0),
            ]
        ring += [(cy1, 0.0), (cy1, H), (cy0, H)]
        dl = Dieline(f"cross divider {i + 1}", board, "partition", (L, W, H))
        dl.add("strip", ring, role="insert")
        out.append(dl)
    return out, ys, xs


@assembly(
    category="Inserts",
    name="Slotted partition (cross dividers)",
    configurations={
        "6 bottles 2x3": dict(length=300, width=200, height=200, rows=2, cols=3),
        "24 cells 4x6": dict(
            length=400, width=300, height=150, rows=4, cols=6, board="B flute 32 ECT"
        ),
    },
    bom={"procurement": "make"},
)
class PartitionSet(Assembly):
    """Slotted cross-dividers that split a box into ``rows x cols`` equal cells.

    Args:
        length: inside length of the box (mm, X).
        width: inside width of the box (mm, Y).
        height: divider height (mm).
        rows: cells across the width (long strips = rows - 1).
        cols: cells along the length (cross strips = cols - 1).
        board: board grade.
        clearance: slot width minus the caliper (mm).
    """

    def __init__(
        self,
        length: Num(min=50, max=1500, step=1, unit="mm") = 300,
        width: Num(min=50, max=1000, step=1, unit="mm") = 200,
        height: Num(min=20, max=800, step=1, unit="mm") = 150,
        rows: Num(min=1, max=12, step=1) = 2,
        cols: Num(min=1, max=12, step=1) = 3,
        board: OneOf[_BOARD_NAMES] = "B flute 32 ECT",
        clearance: Num(min=0, max=3, step=0.1, unit="mm") = 0.5,
    ):
        b = resolve_board(board)
        L, W, H = float(length), float(width), float(height)
        nr, nc = int(round(rows)), int(round(cols))
        if nr < 1 or nc < 1 or nr * nc < 2:
            raise InsertError(
                f"PartitionSet: rows x cols must make at least 2 cells (got {nr} x {nc})"
            )
        dls, ys, xs = partition_strips(L, W, H, b, nr - 1, nc - 1, float(clearance))
        object.__setattr__(self, "_dielines", dls)
        self.board = b
        self.cells = (nr, nc)
        self.strips = []
        t = b.t
        # long strips: blank x -> X, blank y -> Z, thickness -> -Y
        R_long = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
        # cross strips: blank x -> Y, blank y -> Z, thickness -> +X
        R_cross = [[0, 0, 1], [1, 0, 0], [0, 1, 0]]
        for k, dl in enumerate(dls):
            p = BoardPanel(dl, "strip")
            p.name = StringParameter(value=dl.name.replace(" ", "_"))
            if k < len(ys):
                at, R = (0.0, ys[k] + t / 2, 0.0), R_long
            else:
                at, R = (xs[k - len(ys)] - t / 2, 0.0, 0.0), R_cross
            p.add_anchor(make_anchor("origin", (0.0, 0.0, 0.0)))
            self.ground(
                p.anchor("origin"),
                at=at,
                z_axis=[r[2] for r in R],
                x_axis=[r[0] for r in R],
            )
            self.strips.append(p)
        self.add_anchor(make_anchor("floor", (L / 2, W / 2, 0.0)))

    def dielines(self) -> List[Dieline]:
        return list(self.__dict__["_dielines"])

    def __checks__(self):
        return []


@assembly(
    category="Inserts",
    name="Die-cut insert with product cut-outs",
    configurations={
        "4 phones": dict(
            length=320,
            width=200,
            outline="0,0 70,0 70,150 0,150",
            rows=1,
            cols=4,
            corner=8,
        ),
        "12 vials": dict(length=200, width=150, outline="circle:18", rows=3, cols=4),
    },
    bom={"procurement": "make"},
)
class DieCutInsert(Assembly):
    """A flat die-cut pad with a grid of product cut-outs.

    Args:
        length: pad length (mm, X).
        width: pad width (mm, Y).
        outline: cut-out outline ``"x,y x,y ..."`` (any orientation), or
            ``"circle:<diameter>"``.
        rows: cut-outs across the width.
        cols: cut-outs along the length.
        corner: radius on the outline's corners (mm, 0 = sharp).
        board: board grade.
        height: height of the pad above the box floor (mm).
    """

    def __init__(
        self,
        length: Num(min=30, max=1500, step=1, unit="mm") = 320,
        width: Num(min=30, max=1000, step=1, unit="mm") = 200,
        outline: str = "0,0 70,0 70,150 0,150",
        rows: Num(min=1, max=20, step=1) = 1,
        cols: Num(min=1, max=20, step=1) = 4,
        corner: Num(min=0, max=50, step=0.5, unit="mm") = 0,
        board: OneOf[_BOARD_NAMES] = "E flute 32 ECT",
        height: Num(min=0, max=500, step=1, unit="mm") = 0,
    ):
        b = resolve_board(board)
        L, W = float(length), float(width)
        nr, nc = int(round(rows)), int(round(cols))
        shape = _outline(str(outline), float(corner))
        x0, y0, x1, y1 = g2.bbox([shape])
        sw, sh = x1 - x0, y1 - y0
        pitch_x, pitch_y = L / nc, W / nr
        holes = []
        centres = []
        for r in range(nr):
            for c in range(nc):
                cx, cy = pitch_x * (c + 0.5), pitch_y * (r + 0.5)
                ring = [
                    (x - (x0 + x1) / 2 + cx, y - (y0 + y1) / 2 + cy) for x, y in shape
                ]
                holes.append(g2.oriented(ring, ccw=False))
                centres.append((cx, cy))
        hx0, hy0, hx1, hy1 = g2.bbox(holes)
        if hx0 < 0 or hy0 < 0 or hx1 > L or hy1 > W:
            raise InsertError(
                f"DieCutInsert: {nr}x{nc} cut-outs of {sw:.1f} x {sh:.1f} mm do not fit a {L:g} x {W:g} pad"
            )
        if sw >= pitch_x or sh >= pitch_y:
            raise InsertError(
                f"DieCutInsert: cut-outs ({sw:.1f} x {sh:.1f}) overlap at pitch {pitch_x:.1f} x {pitch_y:.1f}"
            )
        dl = Dieline(f"insert {L:g}x{W:g}", b, "die-cut insert", (L, W))
        dl.add("pad", g2.rect(0, 0, L, W), role="insert", holes=holes)
        object.__setattr__(self, "_dieline", dl)
        self.board = b
        self.min_web = max(3 * b.t, 3.0)
        pad = BoardPanel(dl, "pad")
        for k, (cx, cy) in enumerate(centres):
            pad.add_anchor(make_anchor(f"pocket_{k}", (cx, cy, b.t)))
        pad.add_anchor(make_anchor("origin", (0.0, 0.0, 0.0)))
        self.ground(pad.anchor("origin"), at=(0.0, 0.0, float(height)))
        self.pad = pad
        self.pockets = len(centres)

    @property
    def dieline(self) -> Dieline:
        return self.__dict__["_dieline"]

    def dielines(self) -> List[Dieline]:
        return [self.dieline]

    def webs(self) -> list:
        """Narrowest board bridges (``(width, p, q)``) below the minimum web."""
        p = self.dieline.panels["pad"]
        return g2.min_webs(p.ring, p.holes, self.min_web)

    def __checks__(self):
        webs = self.webs()
        if not webs:
            return []
        w = webs[0][0]
        return [
            issue(
                "warning",
                "packaging.insert_web",
                f"die-cut insert: {len(webs)} bridge(s) under {self.min_web:.1f} mm (narrowest {w:.2f} mm)",
                delta={"min_web": round(w, 3), "required": self.min_web},
                fix="fewer / smaller cut-outs or a larger pad",
            )
        ]


def _outline(text: str, corner: float) -> List[Tuple[float, float]]:
    text = text.strip()
    if text.startswith("circle:"):
        try:
            d = float(text.split(":", 1)[1])
        except ValueError:
            raise InsertError(
                f"bad circle outline {text!r} (use 'circle:<diameter>')"
            ) from None
        if d <= 0:
            raise InsertError(f"circle diameter must be > 0, got {d}")
        return g2.circle(d / 2, d / 2, d / 2, n=48)
    try:
        pts = parse_points(text)
    except Exception as exc:
        raise InsertError(f"bad outline {text!r}: {exc}") from None
    if len(pts) < 3 or abs(g2.signed_area(pts)) < 1e-6:
        raise InsertError(f"outline {text!r} needs at least 3 points enclosing an area")
    pts = g2.oriented(pts, ccw=True)
    if corner > 0:
        pts = _round_corners(pts, corner)
    return pts


def _round_corners(ring, r, n: int = 6):
    out = []
    m = len(ring)
    for i in range(m):
        a, q, b = np.array(ring[i - 1]), np.array(ring[i]), np.array(ring[(i + 1) % m])
        u, v = a - q, b - q
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        ang = np.arccos(np.clip(u @ v, -1, 1))
        if ang < 1e-3 or ang > np.pi - 1e-3:
            out.append(tuple(q))
            continue
        d = min(r / np.tan(ang / 2), 0.45 * lu, 0.45 * lv)
        rr = d * np.tan(ang / 2)
        p0, p1 = q + u * d, q + v * d
        bis = (u + v) / np.linalg.norm(u + v)
        c = q + bis * (rr / np.sin(ang / 2))
        a0 = np.arctan2(*(p0 - c)[::-1])
        a1 = np.arctan2(*(p1 - c)[::-1])
        da = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
        for k in range(n + 1):
            t = a0 + da * k / n
            out.append((float(c[0] + rr * np.cos(t)), float(c[1] + rr * np.sin(t))))
    return out
