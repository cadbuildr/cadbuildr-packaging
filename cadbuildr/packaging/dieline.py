"""The dieline model: panels, folds, cut / crease / perforation / glue lines.

A :class:`Dieline` is a flat blank drawn **interior surface up** (the way
FEFCO Rec. 101 lays a case out to measure it) in millimetres:

* panels — CCW polygons that touch only along creases;
* folds — a crease shared by a parent and a child panel, with the closed
  angle (toward +Z, the interior), the fold-sequence step, and where the
  rigid 3D hinge sits (``h``: depth in the board, ``s``: shift into the
  child, both in board thicknesses);
* extra lines — open cuts (slits, friction locks), perforations, non-folding
  creases (pre-glued diagonals of a crash-lock) and glue areas.

Everything else is derived: the **cut** contour is every panel edge that is
not covered by a crease (so slots and notches come out of the panel shapes),
the blank area, the flatpack :class:`FlatPart` used for nesting / export, the
panel transforms for any fold state, and the collision samples the checks use.

3D model: each panel is a rigid slab ``z = 0..t`` hinged about a line
parallel to its crease. ``h = 0.5`` (board midplane) for a 90-degree fold
puts the inside face of the folded panel half a caliper from the crease, which
with the FEFCO 101 crease allowances (+t per length / breadth panel) gives
the internal dimension exactly; flaps that lie in a second layer shift by
``s`` thicknesses; a 180-degree fold-over hinges on the inner face (``h = 1``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from cadbuildr.flatpack import FlatPart
from cadbuildr.flatpack import geometry2d as g2

from .board import DIE_CUTTER, Board
from .errors import DielineError

Pt = Tuple[float, float]
Ring = List[Pt]

_TOL = 1e-6


@dataclass
class Panel2D:
    """One panel of the blank (CCW polygon, holes clockwise)."""

    name: str
    ring: Ring
    role: str = "body"
    holes: List[Ring] = field(default_factory=list)

    @property
    def area(self) -> float:
        return abs(g2.signed_area(self.ring)) - sum(
            abs(g2.signed_area(h)) for h in self.holes
        )

    @property
    def centroid(self) -> Pt:
        xs = [p[0] for p in self.ring]
        ys = [p[1] for p in self.ring]
        return (sum(xs) / len(xs), sum(ys) / len(ys))


@dataclass
class Fold:
    """A crease between ``parent`` and ``child``; ``p0 -> p1`` runs with the
    child on its left (so a positive angle lifts the child toward +Z)."""

    parent: str
    child: str
    p0: Pt
    p1: Pt
    angle: float = 90.0  # closed angle, degrees
    step: int = 0
    h: float = 0.5  # hinge depth (thicknesses from the outer face)
    s: float = 0.0  # hinge shift into the child (thicknesses)

    @property
    def length(self) -> float:
        return math.hypot(self.p1[0] - self.p0[0], self.p1[1] - self.p0[1])


@dataclass
class BlankPart(FlatPart):
    """A flatpack :class:`FlatPart` that also carries the non-cut lines of a
    dieline (creases, perforations, glue areas) for the layered export."""

    creases: List[List[Pt]] = field(default_factory=list)
    perfs: List[List[Pt]] = field(default_factory=list)
    glue: List[Ring] = field(default_factory=list)
    dieline: Any = None


def _rot(axis: np.ndarray, angle: float) -> np.ndarray:
    a = axis / np.linalg.norm(axis)
    x, y, z = a
    c, s = math.cos(angle), math.sin(angle)
    C = 1 - c
    return np.array(
        [
            [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
        ]
    )


class Dieline:
    """A flat blank: panels + folds + extra lines (see the module docstring).

    Args:
        name: label (engraved on the nested sheet).
        board: the :class:`Board` (caliper ``t`` drives the 3D hinges).
        style: style code (``"FEFCO 0201"``, ``"ECMA A20.20"``...).
        internal: requested internal dimensions ``(L, W, D)``.
    """

    def __init__(
        self, name: str, board: Board, style: str = "", internal: Sequence[float] = ()
    ):
        self.name = name
        self.board = board
        self.style = style
        self.internal = tuple(float(v) for v in internal)
        self.panels: Dict[str, Panel2D] = {}
        self.folds: List[Fold] = []
        self.slits: List[List[Pt]] = []
        self.perfs: List[List[Pt]] = []
        self.glue: List[Tuple[Ring, str]] = []
        self.extra_creases: List[List[Pt]] = []
        self.glued: List[Tuple[str, str]] = []  # panels glued face to face
        self.notes: List[str] = []
        self.root: Optional[str] = None

    @property
    def t(self) -> float:
        return self.board.t

    # ------------------------------------------------------------------ #
    # Building
    # ------------------------------------------------------------------ #

    def add(
        self, name: str, ring: Sequence[Pt], role: str = "body", holes=()
    ) -> Panel2D:
        if name in self.panels:
            raise DielineError(f"{self.name}: duplicate panel {name!r}")
        r = g2.clean(g2.oriented([(float(x), float(y)) for x, y in ring], ccw=True))
        if len(r) < 3 or abs(g2.signed_area(r)) < _TOL:
            raise DielineError(f"{self.name}: panel {name!r} has no area")
        p = Panel2D(name, r, role, [g2.oriented(h, ccw=False) for h in holes])
        self.panels[name] = p
        if self.root is None:
            self.root = name
        return p

    def rect(
        self, name: str, x0: float, y0: float, x1: float, y1: float, role: str = "body"
    ) -> Panel2D:
        if x1 - x0 <= _TOL or y1 - y0 <= _TOL:
            raise DielineError(
                f"{self.name}: panel {name!r} is {x1 - x0:.2f} x {y1 - y0:.2f} mm (must be positive)"
            )
        return self.add(name, g2.rect(x0, y0, x1, y1), role)

    def fold(
        self,
        parent: str,
        child: str,
        p0: Pt,
        p1: Pt,
        angle: float = 90.0,
        step: int = 0,
        h: float = 0.5,
        s: float = 0.0,
    ) -> Fold:
        """Join ``child`` to ``parent`` along the crease ``p0 - p1`` (any
        direction; it is turned so the child is on its left)."""
        for k in (parent, child):
            if k not in self.panels:
                raise DielineError(f"{self.name}: fold names unknown panel {k!r}")
        if any(f.child == child for f in self.folds):
            raise DielineError(
                f"{self.name}: panel {child!r} already has a parent fold"
            )
        if child == self.root:
            raise DielineError(
                f"{self.name}: the root panel {child!r} cannot be folded"
            )
        p0 = (float(p0[0]), float(p0[1]))
        p1 = (float(p1[0]), float(p1[1]))
        cx, cy = self.panels[child].centroid
        d = (p1[0] - p0[0], p1[1] - p0[1])
        if math.hypot(*d) < _TOL:
            raise DielineError(f"{self.name}: zero-length crease {parent}->{child}")
        if d[0] * (cy - p0[1]) - d[1] * (cx - p0[0]) < 0:
            p0, p1 = p1, p0
        for k in (parent, child):
            if not self._on_boundary(self.panels[k].ring, p0, p1):
                raise DielineError(
                    f"{self.name}: crease {parent}->{child} {p0}-{p1} is not on the edge of {k!r}"
                )
        f = Fold(parent, child, p0, p1, float(angle), int(step), float(h), float(s))
        self.folds.append(f)
        return f

    def slit(self, *pts: Pt) -> None:
        """An open cut (friction-lock nick, lock slit) through the board."""
        self.slits.append([(float(x), float(y)) for x, y in pts])

    def perforation(self, *pts: Pt) -> None:
        self.perfs.append([(float(x), float(y)) for x, y in pts])

    def crease(self, *pts: Pt) -> None:
        """A crease that is not a fold of the rigid model (pre-glued diagonal)."""
        self.extra_creases.append([(float(x), float(y)) for x, y in pts])

    def glue_area(self, ring: Sequence[Pt], label: str = "glue") -> None:
        self.glue.append(([(float(x), float(y)) for x, y in ring], label))

    def glue_to(self, a: str, b: str) -> None:
        self.glued.append((a, b))

    @staticmethod
    def _on_boundary(ring: Ring, p0: Pt, p1: Pt) -> bool:
        n = len(ring)
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            if _collinear_overlap(a, b, p0, p1) is not None:
                return True
        return False

    # ------------------------------------------------------------------ #
    # Tree
    # ------------------------------------------------------------------ #

    def parent_fold(self, name: str) -> Optional[Fold]:
        for f in self.folds:
            if f.child == name:
                return f
        return None

    def ordered_folds(self) -> List[Fold]:
        """Folds parent-first (every panel reachable from the root)."""
        out: List[Fold] = []
        placed = {self.root}
        todo = list(self.folds)
        while todo:
            ready = [f for f in todo if f.parent in placed]
            if not ready:
                lost = sorted({f.child for f in todo})
                raise DielineError(
                    f"{self.name}: panels {lost} are not connected to {self.root!r}"
                )
            for f in ready:
                out.append(f)
                placed.add(f.child)
                todo.remove(f)
        missing = set(self.panels) - placed
        if missing:
            raise DielineError(
                f"{self.name}: panels {sorted(missing)} have no fold to the blank"
            )
        return out

    @property
    def steps(self) -> List[int]:
        return sorted({f.step for f in self.folds})

    def fold_angles(self, fold: float = 1.0) -> Dict[str, float]:
        """Angle (deg) of each child for the global ``fold`` value 0..1: the
        fold sequence runs step by step (each step takes an equal share)."""
        fold = min(1.0, max(0.0, float(fold)))
        steps = self.steps
        k = len(steps) or 1
        out = {}
        for f in self.folds:
            i = steps.index(f.step)
            progress = min(1.0, max(0.0, fold * k - i))
            out[f.child] = f.angle * progress
        return out

    def step_angles(self, upto: int, partial: float = 1.0) -> Dict[str, float]:
        """Angles with every step before ``upto`` closed and step ``upto`` at ``partial``."""
        out = {}
        for f in self.folds:
            if f.step < upto:
                out[f.child] = f.angle
            elif f.step == upto:
                out[f.child] = f.angle * partial
            else:
                out[f.child] = 0.0
        return out

    # ------------------------------------------------------------------ #
    # Kinematics
    # ------------------------------------------------------------------ #

    def hinge_frame(self, f: Fold) -> np.ndarray:
        """4x4 hinge frame in blank coordinates: z along the crease, x into
        the child, origin on the hinge line."""
        t = self.t
        d = np.array([f.p1[0] - f.p0[0], f.p1[1] - f.p0[1], 0.0])
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0], 0.0])
        o = np.array([f.p0[0], f.p0[1], f.h * t]) + n * f.s * t
        M = np.eye(4)
        M[:3, 0] = n
        M[:3, 1] = np.cross(d, n)
        M[:3, 2] = d
        M[:3, 3] = o
        return M

    def transforms(
        self, angles: Optional[Dict[str, float]] = None
    ) -> Dict[str, np.ndarray]:
        """World 4x4 of every panel (blank coordinates -> world) for ``angles``
        (deg per child; default: closed)."""
        if angles is None:
            angles = self.fold_angles(1.0)
        T = {self.root: np.eye(4)}
        for f in self.ordered_folds():
            A = self.hinge_frame(f)
            R = np.eye(4)
            R[:3, :3] = _rot(
                np.array([0.0, 0.0, 1.0]), math.radians(angles.get(f.child, 0.0))
            )
            T[f.child] = T[f.parent] @ A @ R @ np.linalg.inv(A)
        return T

    def corners(self, angles=None) -> np.ndarray:
        """Every panel corner (both faces) in world coordinates, ``(n, 3)``."""
        T = self.transforms(angles)
        pts = []
        for name, p in self.panels.items():
            for z in (0.0, self.t):
                for x, y in p.ring:
                    pts.append((T[name] @ np.array([x, y, z, 1.0]))[:3])
        return np.array(pts)

    def extent(self, angles=None) -> Tuple[float, float, float]:
        c = self.corners(angles)
        s = c.max(axis=0) - c.min(axis=0)
        return float(s[0]), float(s[1]), float(s[2])

    # ------------------------------------------------------------------ #
    # Lines
    # ------------------------------------------------------------------ #

    def crease_lines(self) -> List[List[Pt]]:
        return [[f.p0, f.p1] for f in self.folds] + [
            list(c) for c in self.extra_creases
        ]

    def cut_segments(self) -> Tuple[List[Tuple[Pt, Pt]], List[List[Pt]]]:
        """(boundary segments, extra slits): every panel edge minus the parts
        covered by a crease; two panels touching along a cut give a slit."""
        segs: List[Tuple[Pt, Pt]] = []
        for p in self.panels.values():
            n = len(p.ring)
            for i in range(n):
                a, b = p.ring[i], p.ring[(i + 1) % n]
                covered = []
                for f in self.folds:
                    if p.name not in (f.parent, f.child):
                        continue
                    iv = _collinear_overlap(a, b, f.p0, f.p1)
                    if iv is not None:
                        covered.append(iv)
                for u0, u1 in _subtract([(0.0, 1.0)], covered):
                    if (u1 - u0) * math.dist(a, b) < 1e-4:
                        continue
                    segs.append((_lerp(a, b, u0), _lerp(a, b, u1)))
        # collinear, opposite, overlapping segments: two panels touching along
        # a cut (a friction-lock nick, a slit) -> the overlap is a slit
        slits: List[List[Pt]] = []
        changed = True
        while changed:
            changed = False
            for i in range(len(segs)):
                a, b = segs[i]
                for j in range(len(segs)):
                    if j == i:
                        continue
                    c, d = segs[j]
                    iv = _collinear_overlap(a, b, d, c)
                    if iv is None:
                        continue
                    # opposite direction only
                    if (b[0] - a[0]) * (d[0] - c[0]) + (b[1] - a[1]) * (
                        d[1] - c[1]
                    ) >= 0:
                        continue
                    u0, u1 = iv
                    p0, p1 = _lerp(a, b, u0), _lerp(a, b, u1)
                    slits.append([p0, p1])
                    jv = _collinear_overlap(c, d, p1, p0)
                    rest_i = [
                        (_lerp(a, b, x0), _lerp(a, b, x1))
                        for x0, x1 in _subtract([(0.0, 1.0)], [iv])
                    ]
                    rest_j = [
                        (_lerp(c, d, x0), _lerp(c, d, x1))
                        for x0, x1 in _subtract([(0.0, 1.0)], [jv] if jv else [])
                    ]
                    keep = [s for k, s in enumerate(segs) if k not in (i, j)]
                    segs = keep + [s for s in rest_i + rest_j if math.dist(*s) > 1e-4]
                    changed = True
                    break
                if changed:
                    break
        return segs, slits

    def cut_loops(self) -> Tuple[Ring, List[Ring], List[List[Pt]]]:
        """(outline, holes, slits) of the blank as the die cuts it."""
        segs, slits = self.cut_segments()
        out_of: Dict[Tuple[float, float], List[int]] = {}
        for i, (a, _) in enumerate(segs):
            out_of.setdefault(_key(a), []).append(i)
        used = [False] * len(segs)
        loops: List[Ring] = []
        for i in range(len(segs)):
            if used[i]:
                continue
            loop: Ring = []
            j = i
            while j is not None and not used[j]:
                used[j] = True
                a, b = segs[j]
                loop.append(a)
                nxt = [k for k in out_of.get(_key(b), []) if not used[k]]
                j = nxt[0] if nxt else None
            if len(loop) >= 3:
                loops.append(g2.clean(loop))
        if not loops:
            raise DielineError(f"{self.name}: no cut contour")
        loops.sort(key=lambda r: -g2.signed_area(r))
        outline = loops[0]
        holes = [
            g2.oriented(r, ccw=False)
            for r in loops[1:]
            if abs(g2.signed_area(r)) > 1e-3
        ]
        for p in self.panels.values():
            holes.extend(p.holes)
        return outline, holes, slits + [list(s) for s in self.slits]

    # ------------------------------------------------------------------ #
    # Sizes
    # ------------------------------------------------------------------ #

    @property
    def area(self) -> float:
        """Board area of the blank (mm2), cut-outs removed."""
        return sum(p.area for p in self.panels.values())

    @property
    def size(self) -> Tuple[float, float]:
        x0, y0, x1, y1 = g2.bbox([p.ring for p in self.panels.values()])
        return x1 - x0, y1 - y0

    @property
    def rect_area(self) -> float:
        """Area of the blank's bounding rectangle (mm2)."""
        w, h = self.size
        return w * h

    def weight_g(self) -> float:
        return self.area * 1e-6 * self.board.grammage

    def line_lengths(self) -> Dict[str, float]:
        """Rule lengths (mm) the die needs: cut, crease, perforation."""
        outline, holes, slits = self.cut_loops()
        cut = g2.ring_length(outline) + sum(g2.ring_length(h) for h in holes)
        cut += sum(g2.ring_length(s, closed=False) for s in slits)
        crease = sum(g2.ring_length(c, closed=False) for c in self.crease_lines())
        perf = sum(g2.ring_length(c, closed=False) for c in self.perfs)
        return {"cut": cut, "crease": crease, "perforation": perf}

    def flat_part(
        self,
        label: Optional[str] = None,
        sheet_size=(1600.0, 1200.0),
        machine=DIE_CUTTER,
    ) -> BlankPart:
        """The blank as a flatpack part (nesting, SVG / DXF export)."""
        outline, holes, slits = self.cut_loops()
        x0, y0, x1, y1 = g2.bbox([outline])
        label = label or self.name
        return BlankPart(
            label=label,
            stock=self.board.as_sheet(sheet_size),
            machine=machine,
            outline=outline,
            holes=holes,
            slits=slits,
            texts=[
                (
                    label,
                    (x0 + x1) / 2.0,
                    (y0 + y1) / 2.0,
                    max(4.0, min(12.0, (y1 - y0) / 20.0)),
                )
            ],
            panel=None,
            compensate=False,
            creases=self.crease_lines(),
            perfs=[list(p) for p in self.perfs],
            glue=[list(r) for r, _ in self.glue],
            dieline=self,
        )

    # ------------------------------------------------------------------ #
    # Collisions
    # ------------------------------------------------------------------ #

    def _crease_edges(self, name: str) -> List[Tuple[Pt, Pt]]:
        return [(f.p0, f.p1) for f in self.folds if name in (f.parent, f.child)]

    def samples(self, name: str, per_panel: int = 600) -> np.ndarray:
        """Mid-thickness sample points of a panel (blank coordinates), away
        from its creases by one caliper (the rigid hinge corners)."""
        cache = self.__dict__.setdefault("_samples", {})
        if name in cache:
            return cache[name]
        p = self.panels[name]
        x0, y0, x1, y1 = g2.bbox([p.ring])
        step = max(0.25 * self.t, math.sqrt(max(p.area, 1.0) / per_panel))
        xs = np.arange(x0 + step / 2, x1, step)
        ys = np.arange(y0 + step / 2, y1, step)
        if len(xs) == 0 or len(ys) == 0:
            cache[name] = np.zeros((0, 3))
            return cache[name]
        X, Y = np.meshgrid(xs, ys)
        P = np.column_stack([X.ravel(), Y.ravel()])
        P = P[g2.points_in_material(P, p.ring, p.holes)]
        P = P[_far_from(P, self._crease_edges(name), 1.0 * self.t)]
        out = np.vstack(
            [
                np.column_stack([P, np.full(len(P), z * self.t)])
                for z in (0.25, 0.5, 0.75)
            ]
        )
        cache[name] = out
        return out

    def collisions(
        self, angles: Optional[Dict[str, float]] = None, min_points: int = 2
    ) -> List[Dict[str, Any]]:
        """Pairs of panels whose material overlaps in the fold state ``angles``
        (default closed): ``[{a, b, points, depth_mm}]``. Overlaps within one
        caliper of a crease (the rigid-hinge corners) are not counted."""
        T = self.transforms(angles)
        t = self.t
        eps = 0.05 * t
        names = list(self.panels)
        world = {}
        for n in names:
            S = self.samples(n)
            if len(S):
                H = np.column_stack([S, np.ones(len(S))])
                world[n] = (T[n] @ H.T).T[:, :3]
        inv = {n: np.linalg.inv(T[n]) for n in names}
        boxes = {}
        for n in names:
            c = []
            for z in (0.0, t):
                for x, y in self.panels[n].ring:
                    c.append((T[n] @ np.array([x, y, z, 1.0]))[:3])
            c = np.array(c)
            boxes[n] = (c.min(axis=0) - eps, c.max(axis=0) + eps)
        out = []
        for i, a in enumerate(names):
            if a not in world:
                continue
            Wa = world[a]
            for b in names:
                if b == a:
                    continue
                lo, hi = boxes[b]
                inbox = np.all((Wa >= lo) & (Wa <= hi), axis=1)
                if not inbox.any():
                    continue
                H = np.column_stack([Wa[inbox], np.ones(int(inbox.sum()))])
                L = (inv[b] @ H.T).T[:, :3]
                hit = (L[:, 2] > eps) & (L[:, 2] < t - eps)
                if not hit.any():
                    continue
                L = L[hit]
                pb = self.panels[b]
                inside = g2.points_in_material(L[:, :2], pb.ring, pb.holes)
                L = L[inside]
                if len(L) == 0:
                    continue
                L = L[_far_from(L[:, :2], self._crease_edges(b), 1.0 * t)]
                # keep only points clearly inside b (not grazing its cut edges)
                if len(L):
                    rings = [pb.ring] + list(pb.holes)
                    L = L[g2.points_ring_distance(L[:, :2], rings) > 0.5 * t]
                if len(L) >= min_points:
                    key = tuple(sorted((a, b)))
                    if any(tuple(sorted((o["a"], o["b"]))) == key for o in out):
                        continue
                    out.append({"a": a, "b": b, "points": int(len(L))})
        return out

    def sequence_collisions(
        self, sweep: Iterable[float] = (0.35, 0.7, 1.0)
    ) -> List[Dict[str, Any]]:
        """Collisions while folding in sequence: every step is swept (closed
        earlier steps, this step at each ``sweep`` fraction, later steps flat)."""
        found = []
        seen = set()
        for k in self.steps:
            for frac in sweep:
                for c in self.collisions(self.step_angles(k, frac)):
                    key = tuple(sorted((c["a"], c["b"])))
                    if key in seen:
                        continue
                    seen.add(key)
                    found.append(dict(c, step=k, fraction=frac))
        return found


def _lerp(a: Pt, b: Pt, u: float) -> Pt:
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def _key(p: Pt) -> Tuple[float, float]:
    return (round(p[0], 4) + 0.0, round(p[1], 4) + 0.0)


def _collinear_overlap(
    a: Pt, b: Pt, p: Pt, q: Pt, tol: float = 1e-4
) -> Optional[Tuple[float, float]]:
    """Parameter interval of segment ``a-b`` covered by the collinear segment
    ``p-q`` (None when not collinear or not overlapping)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    if L2 < 1e-12:
        return None
    L = math.sqrt(L2)
    for r in (p, q):
        if abs((r[0] - a[0]) * dy - (r[1] - a[1]) * dx) / L > tol:
            return None
    u0 = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2
    u1 = ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2
    lo, hi = max(0.0, min(u0, u1)), min(1.0, max(u0, u1))
    if (hi - lo) * L < tol:
        return None
    return (lo, hi)


def _subtract(
    base: List[Tuple[float, float]], cuts: List[Tuple[float, float]]
) -> List[Tuple[float, float]]:
    out = base
    for c0, c1 in cuts:
        nxt = []
        for a, b in out:
            if c1 <= a or c0 >= b:
                nxt.append((a, b))
                continue
            if c0 > a:
                nxt.append((a, c0))
            if c1 < b:
                nxt.append((c1, b))
        out = nxt
    return out


def _far_from(P: np.ndarray, segs: List[Tuple[Pt, Pt]], dist: float) -> np.ndarray:
    """Mask of points farther than ``dist`` from every segment."""
    keep = np.ones(len(P), dtype=bool)
    for a, b in segs:
        A = np.array(a)
        AB = np.array(b) - A
        L2 = max(float(AB @ AB), 1e-12)
        t = np.clip(((P - A) @ AB) / L2, 0.0, 1.0)
        Q = A + t[:, None] * AB
        keep &= np.hypot(*(P - Q).T) > dist
    return keep
