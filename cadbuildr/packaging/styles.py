"""Dieline builders: one function per style, internal dimensions ``L x W x D``.

Every builder returns a :class:`~cadbuildr.packaging.dieline.Dieline` drawn
interior up. Conventions (all from FEFCO Recommendation No. 101, §6.3):
crease-to-crease of a length panel = ``L + t``, of a breadth panel =
``W + t``, between the horizontal creases of a flap case = ``D + 2 t``.

Codes: FEFCO / ESBO *International Fibreboard Case Code* (corrugated,
https://www.fefco.org/sites/default/files/documents/FEFCO_Codes_of_Designs.pdf)
and the ECMA *Code of Folding Carton Styles* (folding boxboard).

Estimated (shop practice, not from the codes, which give styles but not
proportions): slot width ``max(2 t, 3 mm)``; glue-flap taper (30 % of its
width at each end); tuck-flap depth ``0.35 (W + t)`` (at least 1.5x the
board's minimum flap); dust-flap depth ``0.6 (W + t)`` capped at ``0.45 (L + t)``;
friction-lock nick ``max(1.5 mm, t)`` at each end of the tuck crease;
crash-lock lock-tongue depth ``0.2 W``; mailer ear width ``0.3 W``; the
telescope-lid clearance (1 mm); tray wall height ``D + t/2``.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from .board import Board
from .dieline import Dieline, Pt
from .errors import DimensionError

# Hinge placements (in thicknesses) — see dieline.py.
WALL = dict(h=0.5, s=0.0)  # a wall / panel of the tube
FLAP_IN = dict(h=0.5, s=-0.5)  # inner flap layer (minor flaps, dust flaps)
FLAP_OUT = dict(h=0.5, s=0.5)  # outer flap layer (major flaps, lids)
FLAP_OUT2 = dict(h=0.5, s=1.5)  # second outer layer (full-overlap major)
GLUE_IN = dict(h=0.5, s=-1.0)  # glue flap / corner flap one layer inside
FOLD_OVER = dict(h=1.0, s=0.0)  # 180-degree fold onto the inner face


def _check_dims(
    L: float, W: float, D: float, style: str, need_l_ge_w: bool = True
) -> None:
    for k, v in (("L", L), ("W", W), ("D", D)):
        if v <= 0:
            raise DimensionError(f"{style}: internal {k} must be > 0 mm, got {v}")
    if need_l_ge_w and W > L:
        raise DimensionError(
            f"{style}: W ({W}) > L ({L}); L is the longer side at the opening — swap them"
        )


def slot_width(board: Board) -> float:
    return max(2.0 * board.t, 3.0)


def _glue_flap(
    dl: Dieline,
    name: str,
    x: float,
    y0: float,
    y1: float,
    width: float,
    west: bool = True,
) -> None:
    """A tapered glue flap on the vertical crease ``x`` (``y0..y1``)."""
    c = min(0.3 * width, (y1 - y0) / 4.0)
    xo = x - width if west else x + width
    dl.add(name, [(x, y0), (x, y1), (xo, y1 - c), (xo, y0 + c)], role="glue")


def _tube(
    dl: Dieline,
    widths: Sequence[float],
    names: Sequence[str],
    height: float,
    glue: float,
    roles: Sequence[str] = (),
) -> List[float]:
    """Body panels side by side (x), ``0..height`` (y), joined by creases,
    glue flap west of the first; returns the crease x positions."""
    xs = [0.0]
    for w in widths:
        xs.append(xs[-1] + w)
    for i, n in enumerate(names):
        dl.rect(n, xs[i], 0.0, xs[i + 1], height, role=(roles[i] if roles else "body"))
    for i in range(1, len(names)):
        dl.fold(names[i - 1], names[i], (xs[i], 0.0), (xs[i], height), step=0, **WALL)
    # the glue flap lies inside the last panel: keep it clear of the next corner
    glue = min(glue, widths[-1] - 2.0 * dl.t)
    _glue_flap(dl, "glue_flap", 0.0, 0.0, height, glue)
    dl.fold(names[0], "glue_flap", (0.0, 0.0), (0.0, height), step=0, **GLUE_IN)
    dl.glue_to("glue_flap", names[-1])
    gx = -glue
    dl.glue_area(
        [
            (gx + 0.15 * glue, 0.3 * glue),
            (-0.15 * glue, 0.3 * glue),
            (-0.15 * glue, height - 0.3 * glue),
            (gx + 0.15 * glue, height - 0.3 * glue),
        ],
        "manufacturer's joint",
    )
    return xs


def _flaps(
    dl: Dieline,
    xs: Sequence[float],
    names: Sequence[str],
    y: float,
    depths: Sequence[float],
    steps: Sequence[int],
    layers: Sequence[dict],
    slot: float,
    prefix: str,
    up: bool,
) -> None:
    """One flap per body panel along the horizontal crease ``y`` (above it
    when ``up``), separated by slots centred on the vertical creases."""
    n = len(names)
    for i, body in enumerate(names):
        a = xs[i] + slot / 2.0
        b = xs[i + 1] - slot / 2.0
        d = depths[i]
        if d <= 0:
            continue
        y1 = y + d if up else y - d
        name = f"{prefix}_{body}"
        dl.rect(name, a, min(y, y1), b, max(y, y1), role="flap")
        dl.fold(body, name, (a, y), (b, y), step=steps[i], **layers[i])


def _tuck_ring(
    x0: float, x1: float, y: float, depth: float, up: bool, r: float
) -> List[Pt]:
    """A tuck flap on the crease ``y`` (``x0..x1``) with rounded outer corners."""
    sgn = 1.0 if up else -1.0
    r = max(0.0, min(r, depth * 0.8, (x1 - x0) / 3.0))
    pts: List[Pt] = [(x0, y)]
    n = 6
    yt = y + sgn * depth
    # west side up to the rounded corner, around, east side down
    for k in range(n + 1):
        a = math.pi / 2 * k / n
        pts.append((x0 + r - r * math.cos(a), yt - sgn * r + sgn * r * math.sin(a)))
    for k in range(n + 1):
        a = math.pi / 2 * k / n
        pts.append((x1 - r + r * math.sin(a), yt - sgn * r + sgn * r * math.cos(a)))
    pts.append((x1, y))
    return pts


# --------------------------------------------------------------------------- #
# FEFCO 02: slotted cases
# --------------------------------------------------------------------------- #


def fefco_0201(
    L: float,
    W: float,
    D: float,
    board: Board,
    glue: Optional[float] = None,
    style: str = "FEFCO 0201",
) -> Dieline:
    """FEFCO 0201 regular slotted container (RSC): four body panels, a
    manufacturer's joint, all flaps (W + t) / 2 deep so the outer flaps meet."""
    _check_dims(L, W, D, style)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, Dp = L + t, W + t, D + 2 * t
    names = ["side_1", "end_1", "side_2", "end_2"]
    glue = glue or max(
        board.min_glue_flap, 30.0 if board.kind == "corrugated" else 12.0
    )
    xs = _tube(dl, [Lp, Wp, Lp, Wp], names, Dp, glue)
    slot = slot_width(board)
    full = style == "FEFCO 0203"
    major = Wp if full else Wp / 2.0
    # inner flaps meet across the inside length L (not L + t)
    minor = min(Wp / 2.0, L / 2.0 - 0.5)
    depths = [major, minor, major, minor]
    layers = [FLAP_OUT, FLAP_IN, FLAP_OUT2 if full else FLAP_OUT, FLAP_IN]
    n_steps = 3 if full else 2
    for prefix, y, up, s0 in (
        ("bottom", 0.0, False, 1),
        ("top", Dp, True, 1 + n_steps),
    ):
        # minors first, then the outer flaps (one after the other when they overlap)
        steps = [s0 + 1, s0, s0 + (2 if full else 1), s0]
        _flaps(dl, xs, names, y, depths, steps, layers, slot, prefix, up)
    return dl


def fefco_0203(
    L: float, W: float, D: float, board: Board, glue: Optional[float] = None
) -> Dieline:
    """FEFCO 0203 full-overlap slotted container: as 0201, but the outer
    flaps are the full breadth (W + t), so they overlap completely."""
    return fefco_0201(L, W, D, board, glue, style="FEFCO 0203")


def fefco_0711(
    L: float,
    W: float,
    D: float,
    board: Board,
    glue: Optional[float] = None,
    style: str = "FEFCO 0711",
) -> Dieline:
    """FEFCO 0711 ready-glued case with a crash-lock (auto) bottom and RSC top flaps."""
    _check_dims(L, W, D, style)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, Dp = L + t, W + t, D + 2 * t
    names = ["side_1", "end_1", "side_2", "end_2"]
    glue = glue or max(
        board.min_glue_flap, 30.0 if board.kind == "corrugated" else 12.0
    )
    xs = _tube(dl, [Lp, Wp, Lp, Wp], names, Dp, glue)
    slot = slot_width(board)
    _crash_lock_bottom(dl, xs, names, Wp, slot)
    _flaps(
        dl,
        xs,
        names,
        Dp,
        [Wp / 2, min(Wp / 2, L / 2 - 0.5), Wp / 2, min(Wp / 2, L / 2 - 0.5)],
        [4, 3, 4, 3],
        [FLAP_OUT, FLAP_IN, FLAP_OUT, FLAP_IN],
        slot,
        "top",
        True,
    )
    return dl


def _crash_lock_bottom(dl: Dieline, xs, names, Wp: float, slot: float) -> None:
    """Crash-lock (auto) bottom: the two side flaps interlock with a tongue
    and two lugs; the end flaps carry the pre-glued 45-degree fold."""
    t = dl.t
    half = Wp / 2.0
    lock = max(0.2 * (Wp - t), 2 * t)
    for i, body in enumerate(names):
        a, b = xs[i] + slot / 2.0, xs[i + 1] - slot / 2.0
        w = b - a
        name = f"bottom_{body}"
        if i == 0:  # tongue in the middle
            q0, q1 = a + 0.25 * w, b - 0.25 * w
            ring = [
                (a, 0),
                (a, -half),
                (q0, -half),
                (q0, -half - lock),
                (q1, -half - lock),
                (q1, -half),
                (b, -half),
                (b, 0),
            ]
            dl.add(name, ring, role="lock")
            dl.fold(body, name, (a, 0), (b, 0), step=2, **FLAP_OUT)
        elif i == 2:  # two lugs round the tongue
            q0, q1 = a + 0.25 * w - 0.5, b - 0.25 * w + 0.5
            ring = [
                (a, 0),
                (a, -half - lock),
                (q0, -half - lock),
                (q0, -half),
                (q1, -half),
                (q1, -half - lock),
                (b, -half - lock),
                (b, 0),
            ]
            dl.add(name, ring, role="lock")
            dl.fold(body, name, (a, 0), (b, 0), step=2, **FLAP_OUT2)
        else:  # end flaps: glue triangles, 45-degree pre-glued crease
            d = min(half, 0.45 * w)
            ring = [(a, 0), (a + 0.15 * w, -d), (b - 0.15 * w, -d), (b, 0)]
            dl.add(name, ring, role="crash")
            dl.fold(body, name, (a, 0), (b, 0), step=1, **FLAP_IN)
            k = min(d, 0.5 * w)
            dl.crease((a, 0), (a + k, -k))
            dl.glue_area(
                [
                    (a + 0.2 * k, -0.05 * k),
                    (a + k * 0.95, -0.85 * k),
                    (a + 0.6 * w, -0.85 * k),
                    (a + 0.6 * w, -0.05 * k),
                ],
                "crash-lock glue",
            )
            dl.notes.append(
                f"{name}: the pre-glued 45-degree crease is drawn; the 3D model closes it as a plain 90-degree flap"
            )


# --------------------------------------------------------------------------- #
# FEFCO 03: telescope (lid and base trays)
# --------------------------------------------------------------------------- #


def tray(
    L: float,
    W: float,
    D: float,
    board: Board,
    style: str = "FEFCO 0300 tray",
    name: str = "tray",
    corner: Optional[float] = None,
) -> Dieline:
    """A four-wall tray: base, two long walls with corner flaps glued inside
    the end walls, two end walls. Wall height ``D + t/2`` (the floor's inner
    face to the wall top is ``D``)."""
    _check_dims(L, W, D, style)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, H = L + t, W + t, D + 0.5 * t
    corner = corner or min(max(board.min_flap, 0.35 * W), Wp / 2.0 - slot_width(board))
    if corner < board.min_flap * 0.5:
        raise DimensionError(f"{style}: W={W} too small for corner flaps")
    gap = slot_width(board) / 2.0
    dl.rect("base", 0, 0, Lp, Wp, role="base")
    dl.rect("wall_front", 0, -H, Lp, 0, role="body")
    dl.rect("wall_back", 0, Wp, Lp, Wp + H, role="body")
    dl.rect("wall_left", -H, gap, 0, Wp - gap, role="body")
    dl.rect("wall_right", Lp, gap, Lp + H, Wp - gap, role="body")
    dl.fold("base", "wall_front", (0, 0), (Lp, 0), step=0, **WALL)
    dl.fold("base", "wall_back", (0, Wp), (Lp, Wp), step=0, **WALL)
    dl.fold("base", "wall_left", (0, gap), (0, Wp - gap), step=2, **WALL)
    dl.fold("base", "wall_right", (Lp, gap), (Lp, Wp - gap), step=2, **WALL)
    top = H - max(gap, 0.5)
    for wall, y0, y1 in (("wall_front", -top, -gap), ("wall_back", Wp + gap, Wp + top)):
        for side, x, west in (("l", 0.0, True), ("r", Lp, False)):
            n = f"corner_{wall[5:]}_{side}"
            xo = x - corner if west else x + corner
            c = min(0.25 * corner, (y1 - y0) / 4)
            ring = (
                [(x, y0), (x, y1), (xo, y1 - c), (xo, y0 + c)]
                if wall == "wall_front"
                else [(x, y0), (x, y1), (xo, y1 - c), (xo, y0 + c)]
            )
            dl.add(n, ring, role="glue")
            dl.fold(wall, n, (x, y0), (x, y1), step=1, **GLUE_IN)
            dl.glue_to(n, "wall_left" if west else "wall_right")
    return dl


def telescope(
    L: float,
    W: float,
    D: float,
    board: Board,
    lid_depth: Optional[float] = None,
    clearance: float = 1.0,
) -> Tuple[Dieline, Dieline]:
    """FEFCO 0310-style telescope box: a base tray and a lid tray whose
    internal size is the base's outside plus ``clearance`` all round.
    Returns ``(base, lid)``."""
    t = board.t
    base = tray(L, W, D, board, style="FEFCO 0310 base", name="base")
    ld = D if lid_depth is None else float(lid_depth)
    if ld <= 0 or ld > D + 1e-9:
        raise DimensionError(f"FEFCO 0310: lid_depth must be in (0, D={D}], got {ld}")
    lid = tray(
        L + 2 * t + 2 * clearance,
        W + 2 * t + 2 * clearance,
        ld,
        board,
        style="FEFCO 0310 lid",
        name="lid",
    )
    return base, lid


# --------------------------------------------------------------------------- #
# FEFCO 04: folders (wrap-around, mailers)
# --------------------------------------------------------------------------- #


def fefco_0409(
    L: float, W: float, D: float, board: Board, glue: Optional[float] = None
) -> Dieline:
    """FEFCO 0409 wrap-around blank: bottom, side, top, side and a closing
    flap glued inside the bottom; end flaps close the two ends (the bottom
    and top flaps outside, the side flaps inside). The product lies on the
    bottom panel and the blank wraps round it."""
    style = "FEFCO 0409"
    _check_dims(L, W, D, style, need_l_ge_w=False)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, Dp = L + 2 * t, W + t, D + t
    names = ["bottom", "side_1", "top", "side_2"]
    xs = [0.0, Wp, Wp + Dp, 2 * Wp + Dp, 2 * Wp + 2 * Dp]
    for i, n in enumerate(names):
        dl.rect(n, xs[i], 0, xs[i + 1], Lp)
    for i in range(1, 4):
        dl.fold(names[i - 1], names[i], (xs[i], 0), (xs[i], Lp), step=1, **WALL)
    glue = glue or max(board.min_glue_flap, 30.0)
    x = xs[-1]
    _glue_flap(dl, "closing_flap", x, 0.0, Lp, glue, west=False)
    dl.fold("side_2", "closing_flap", (x, 0), (x, Lp), step=0, **GLUE_IN)
    dl.glue_to("closing_flap", "bottom")
    slot = slot_width(board)
    # bottom / top end flaps (outer layer) meet across D; side end flaps
    # (inner layer) meet across the inside width W
    depths = [Dp / 2, W / 2 - 0.5, Dp / 2, W / 2 - 0.5]
    for prefix, y, up, s0 in (("end_a", 0.0, False, 2), ("end_b", Lp, True, 4)):
        _flaps(
            dl,
            xs,
            names,
            y,
            depths,
            [s0 + 1, s0, s0 + 1, s0],
            [FLAP_OUT, FLAP_IN, FLAP_OUT, FLAP_IN],
            slot,
            prefix,
            up,
        )
    return dl


def mailer(
    L: float,
    W: float,
    D: float,
    board: Board,
    reinforced: bool = True,
    tear_strip: bool = False,
) -> Dieline:
    """FEFCO 0421 / 0427 one-piece mailer (die-cut folder).

    Base; rear wall -> lid -> front tuck flap; front wall; side walls doubled
    by a roll-over (outer side, spine, inner side with locking tabs into base
    slots); ears on the front and rear walls fold between the side layers.
    ``reinforced`` (0427): the front wall is doubled too and the lid has dust
    flaps that close the side gaps; 0421 has a single front wall and none.
    """
    style = "FEFCO 0427" if reinforced else "FEFCO 0421"
    _check_dims(L, W, D, style, need_l_ge_w=False)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    c = max(0.5, 0.25 * t)  # running clearance between layers (Estimated)
    front_layers = 1.5 if reinforced else 0.5
    Lb = L + 5 * t + 2 * c
    Wb = W + (front_layers + 0.5) * t + c
    Hr = D + t  # rear wall: base and lid single
    Hs = D  # side / front outer height: the spine top meets the lid
    if D < 6 * t + 10:
        raise DimensionError(
            f"{style}: D={D} too shallow for {t:g} mm board (needs >= {6 * t + 10:.1f})"
        )
    if D > 0.75 * min(L, W):
        raise DimensionError(
            f"{style}: D={D} deeper than 0.75 x min(L, W) = {0.75 * min(L, W):.1f}; the rolled "
            "inner walls must swing inside the box (use a 0201 / 0203 for deep boxes)"
        )
    dl.rect("base", 0, 0, Lb, Wb, role="base")
    # rear wall, lid, tuck
    dl.rect("rear", 0, Wb, Lb, Wb + Hr)
    dl.fold("base", "rear", (0, Wb), (Lb, Wb), step=0, **WALL)
    y_lid = Wb + Hr
    dl.rect("lid", 0, y_lid, Lb, y_lid + Wb, role="lid")
    dl.fold("rear", "lid", (0, y_lid), (Lb, y_lid), step=7, **WALL)
    inner_x = (
        3.5 if reinforced else 2.5
    ) * t + c  # inside the inner sides (+ dust flaps)
    tuck_d = min(max(1.5 * board.min_flap, 0.6 * D), D - 2 * t)
    x0, x1 = inner_x + c, Lb - inner_x - c
    y_tk = y_lid + Wb
    dl.add(
        "tuck",
        _tuck_ring(x0, x1, y_tk, tuck_d, True, min(10.0, tuck_d / 2)),
        role="tuck",
    )
    dl.fold(
        "lid",
        "tuck",
        (x0, y_tk),
        (x1, y_tk),
        step=6,
        h=0.5,
        s=-(front_layers + 0.5) - c / t,
    )
    # front wall
    ear_w = min(max(board.min_flap, 0.3 * W), W / 2 - 2 * t)
    dl.rect("front", 0, -Hs, Lb, 0)
    dl.fold("base", "front", (0, 0), (Lb, 0), step=0, **WALL)
    if reinforced:
        fx0, fx1 = 2.5 * t + 2 * c, Lb - 2.5 * t - 2 * c
        dl.rect("front_spine", fx0, -Hs - t, fx1, -Hs, role="spine")
        dl.fold("front", "front_spine", (fx0, -Hs), (fx1, -Hs), step=3, **WALL)
        Hfi = Hs - 1.5 * t - c
        dl.rect("front_inner", fx0, -Hs - t - Hfi, fx1, -Hs - t)
        dl.fold(
            "front_spine", "front_inner", (fx0, -Hs - t), (fx1, -Hs - t), step=3, **WALL
        )
    # sides (west / east)
    sy0, sy1 = (front_layers + 0.5) * t + c, Wb - t - c
    Hi = Hs - 1.5 * t - c
    tab_w = min(30.0, 0.25 * (sy1 - sy0))
    tab_d = 1.5 * t
    for side, sgn, xb, roll in (("left", -1.0, 0.0, 4), ("right", 1.0, Lb, 5)):
        outer = f"side_{side}"
        dl.rect(outer, min(xb, xb + sgn * Hs), 0, max(xb, xb + sgn * Hs), Wb)
        dl.fold("base", outer, (xb, 0), (xb, Wb), step=2, **WALL)
        xs1 = xb + sgn * Hs
        xs2 = xs1 + sgn * 2 * t
        spine = f"spine_{side}"
        dl.rect(spine, min(xs1, xs2), sy0, max(xs1, xs2), sy1, role="spine")
        dl.fold(outer, spine, (xs1, sy0), (xs1, sy1), step=roll, **WALL)
        xs3 = xs2 + sgn * Hi
        inner = f"inner_{side}"
        ty = [sy0 + 0.2 * (sy1 - sy0), sy1 - 0.2 * (sy1 - sy0) - tab_w]
        ring = [(xs2, sy0), (xs3, sy0)]
        for ya in ty:
            ring += [
                (xs3, ya),
                (xs3 + sgn * tab_d, ya + 0.15 * tab_w),
                (xs3 + sgn * tab_d, ya + 0.85 * tab_w),
                (xs3, ya + tab_w),
            ]
        ring += [(xs3, sy1), (xs2, sy1)]
        dl.add(inner, ring, role="lock")
        dl.fold(spine, inner, (xs2, sy0), (xs2, sy1), step=roll, **WALL)
        # base slots that take the tabs (inner side midplane at 2t + c inboard)
        xm = xb - sgn * (2 * t + c)
        holes = []
        for ya in ty:
            holes.append(_slot_ring(xm, ya - 0.5, ya + tab_w + 0.5, t + 0.6))
        dl.panels["base"].holes.extend(holes)
        # ears on the rear and front walls
        for wall, ys in (
            ("rear", (Wb + t, Wb + Hs - 1.5 * t)),
            ("front", (-Hs + 1.5 * t, -t)),
        ):
            ear = f"ear_{wall}_{side}"
            xe = xb + sgn * ear_w
            k = min(0.3 * ear_w, (ys[1] - ys[0]) / 3)
            if wall == "rear":
                ring = [
                    (xb, ys[0]),
                    (xe, ys[0]),
                    (xe, ys[1] - k),
                    (xb + sgn * (ear_w - k), ys[1]),
                    (xb, ys[1]),
                ]
            else:
                ring = [
                    (xb, ys[1]),
                    (xe, ys[1]),
                    (xe, ys[0] + k),
                    (xb + sgn * (ear_w - k), ys[0]),
                    (xb, ys[0]),
                ]
            dl.add(ear, ring, role="ear")
            dl.fold(wall, ear, (xb, ys[0]), (xb, ys[1]), step=1, **GLUE_IN)
        if reinforced:
            dust = f"dust_{side}"
            dd = min(Hs - 3 * t, max(board.min_flap, 0.5 * D))
            dy0, dy1 = (
                y_lid + 0.5 * t + 2 * c,
                y_lid + Wb - (front_layers + 1.5) * t - 2 * c,
            )
            xd = xb + sgn * dd
            k = min(0.3 * dd, (dy1 - dy0) / 4)
            ring = [(xb, dy0), (xd, dy0 + k), (xd, dy1 - k), (xb, dy1)]
            dl.add(dust, ring, role="dust")
            dl.fold(
                "lid", dust, (xb, dy0), (xb, dy1), step=6, h=0.5, s=-3.0 - 2 * c / t
            )
    if tear_strip:
        y = y_lid + 0.5 * Wb
        dl.perforation((0.15 * Lb, y), (0.85 * Lb, y))
    dl.notes.append(
        "rigid-panel model: ears, tuck and lid dust flaps hinge one or more calipers inboard "
        "of their crease so they land in their layer (the board rolls over the spine)"
    )
    return dl


def _slot_ring(x: float, y0: float, y1: float, w: float) -> List[Pt]:
    return [(x - w / 2, y0), (x - w / 2, y1), (x + w / 2, y1), (x + w / 2, y0)]


# --------------------------------------------------------------------------- #
# ECMA folding cartons
# --------------------------------------------------------------------------- #


def _tuck_end(
    dl: Dieline,
    xs,
    names,
    y: float,
    up: bool,
    lid_on: str,
    step: int,
    tuck: float,
    dust: float,
    lock: float,
) -> None:
    """A tuck-end closure on the horizontal crease ``y``: a lid on body panel
    ``lid_on`` with a tuck flap (rounded corners, friction-lock nicks), and a
    dust flap on each end panel."""
    t = dl.t
    sgn = 1.0 if up else -1.0
    tag = "top" if up else "bottom"
    i = names.index(lid_on)
    a, b = xs[i], xs[i + 1]
    Wp = xs[2] - xs[1]
    y_lid = y + sgn * Wp
    lid = f"{tag}_lid"
    dl.rect(lid, a, min(y, y_lid), b, max(y, y_lid), role="lid")
    dl.fold(lid_on, lid, (a, y), (b, y), step=step + 1, **FLAP_OUT)
    tk = f"{tag}_tuck"
    # the tuck is a caliper narrower than the lid each side so it clears the
    # side panels inside the box
    ring = _tuck_ring(a + t, b - t, y_lid, tuck, up, min(0.4 * tuck, 8.0))
    dl.add(tk, ring, role="tuck")
    # the crease stops ``lock`` short of each end: friction-lock nicks (cut)
    dl.fold(lid, tk, (a + lock, y_lid), (b - lock, y_lid), step=step, h=0.5, s=-0.5)
    for j, body in enumerate(names):
        if body == lid_on or j % 2 == i % 2:
            continue
        # clear of the tuck flap that slides down inside the front / back panel
        a2, b2 = xs[j] + 0.5 + 1.5 * t, xs[j + 1] - 0.5 - 1.5 * t
        df = f"{tag}_dust_{body}"
        k = min(0.35 * dust, 0.25 * (b2 - a2))
        # leading edge tapers toward the tuck side so the tuck slides past
        toward_tuck = (xs[i] + xs[i + 1]) / 2 > (a2 + b2) / 2
        y1 = y + sgn * dust
        if toward_tuck:
            ring = [(a2, y), (a2, y1), (b2 - k, y1), (b2, y + sgn * k), (b2, y)]
        else:
            ring = [(a2, y), (a2, y + sgn * k), (a2 + k, y1), (b2, y1), (b2, y)]
        dl.add(df, ring, role="dust")
        dl.fold(body, df, (a2, y), (b2, y), step=step, **FLAP_IN)


def tuck_end_carton(
    L: float,
    W: float,
    D: float,
    board: Board,
    reverse: bool = True,
    glue: Optional[float] = None,
    tuck: Optional[float] = None,
    perforated: bool = False,
) -> Dieline:
    """ECMA A20.20 reverse tuck end (``reverse=True``: the top lid hinges on
    the back panel, the bottom lid on the front) or A15.20 straight tuck end
    (both lids on the back panel). Panels: glue flap, front (L), side (W),
    back (L), side (W); each tuck end = lid + tuck flap with friction-lock
    nicks + two dust flaps."""
    style = "ECMA A20.20" if reverse else "ECMA A15.20"
    _check_dims(L, W, D, style)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, Dp = L + t, W + t, D + 2 * t
    names = ["front", "side_1", "back", "side_2"]
    glue = glue or max(board.min_glue_flap, min(15.0, 0.4 * Wp))
    xs = _tube(dl, [Lp, Wp, Lp, Wp], names, Dp, glue)
    tuck = tuck or max(1.5 * board.min_flap, min(0.35 * Wp, 0.45 * D))
    # a straight tuck end puts both tucks inside the back panel's opposite
    # (the front): together they must fit the depth
    limit = D if reverse else D / 2.0
    if tuck >= limit:
        raise DimensionError(
            f"{style}: tuck {tuck:.1f} mm >= {limit:.1f} mm ("
            + (
                "depth D"
                if reverse
                else "half the depth: both tucks sit inside the front panel"
            )
            + ")"
        )
    dust = min(0.6 * Wp, 0.45 * Lp)
    lock = max(1.5, t)
    _tuck_end(dl, xs, names, Dp, True, "back", 1, tuck, dust, lock)
    _tuck_end(
        dl, xs, names, 0.0, False, "front" if reverse else "back", 3, tuck, dust, lock
    )
    if perforated:
        y = 0.5 * Dp
        dl.perforation((xs[0] + 0.1 * Lp, y), (xs[1] - 0.1 * Lp, y))
    return dl


def crash_lock_carton(
    L: float, W: float, D: float, board: Board, glue: Optional[float] = None
) -> Dieline:
    """ECMA A60-family crash-lock (auto) bottom carton with a tuck top."""
    style = "ECMA A60.20"
    _check_dims(L, W, D, style)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    Lp, Wp, Dp = L + t, W + t, D + 2 * t
    names = ["front", "side_1", "back", "side_2"]
    glue = glue or max(board.min_glue_flap, min(15.0, 0.4 * Wp))
    xs = _tube(dl, [Lp, Wp, Lp, Wp], names, Dp, glue)
    _crash_lock_bottom(dl, xs, names, Wp, slot_width(board) / 2)
    tuck = max(1.5 * board.min_flap, min(0.35 * Wp, 0.45 * D))
    if tuck >= 0.6 * D:
        raise DimensionError(
            f"{style}: depth D={D} too shallow for a {tuck:.1f} mm tuck above a crash-lock bottom"
        )
    _tuck_end(
        dl, xs, names, Dp, True, "back", 3, tuck, min(0.6 * Wp, 0.45 * Lp), max(1.5, t)
    )
    return dl


def sleeve(
    L: float, W: float, D: float, board: Board, glue: Optional[float] = None
) -> Dieline:
    """ECMA sleeve: an open tube (top, side, bottom, side + glue flap),
    ``L`` long, internal ``W`` x ``D`` section."""
    style = "ECMA sleeve"
    _check_dims(L, W, D, style, need_l_ge_w=False)
    t = board.t
    dl = Dieline(f"{style} {L:g}x{W:g}x{D:g}", board, style, (L, W, D))
    glue = glue or max(board.min_glue_flap, min(15.0, 0.4 * D))
    _tube(
        dl, [W + t, D + t, W + t, D + t], ["bottom", "side_1", "top", "side_2"], L, glue
    )
    return dl
