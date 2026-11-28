"""Folded 3D model: one thin solid per panel, revolute fold joints between them.

:class:`BoardPanel` extrudes a dieline panel (blank coordinates, ``z = 0..t``,
interior face at ``z = t``). Its crease anchors carry the fold interfaces:

* ``Crease(length, angle)`` on the parent (``fold_<child>``) and
  ``FoldEdge(length, angle)`` on the child (``fold``) — a **revolute** mate
  about the crease (anchor +Z along the crease, +X into the child); the
  joint ``angle`` is the fold, 0 = flat, limited to ``0..closed angle``.

:class:`FoldedPackage` is the base of every box: it grounds the dieline's
root panel and connects every other panel to its parent with the angle the
``fold`` input (0..1) gives through the fold sequence (step after step), so
the viewer's fold slider animates the blank from flat to closed.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np

from cadbuildr.foundation import (
    Assembly,
    Extrusion,
    Part,
    Sketch,
    StringParameter,
    make_anchor,
)
from cadbuildr.foundation.interfaces import Interface, mate_rule, same_value

from .checks import package_checks
from .dieline import Dieline

__all__ = ["BoardPanel", "Crease", "FoldEdge", "FoldedPackage"]


class Crease(Interface):
    """A crease on the parent panel (+Z along the crease, +X into the child)."""

    PARAMS = ("length", "angle")
    ROLE = "female"


class FoldEdge(Interface):
    """The folding edge of a child panel (same frame as its ``Crease``)."""

    PARAMS = ("length", "angle")
    ROLE = "male"


@mate_rule(FoldEdge, Crease, joint="revolute", flip=False, equal=["length"])
def fold_on_crease(edge, crease, ctx):
    """A panel folding about its crease (angle 0 = flat blank)."""
    ctx.require(
        same_value(edge.angle, crease.angle, tol=1e-6),
        f"fold angle {edge.angle} != crease angle {crease.angle}",
    )
    return None


class BoardPanel(Part):
    """One panel of a dieline as a thin solid (``z = 0..t``, blank coordinates)."""

    def __init__(self, dieline: Dieline, name: str, color: Optional[str] = None):
        p = dieline.panels[name]
        t = dieline.t
        self.panel_name = name
        self.role = p.role
        self.name = StringParameter(value=name)
        self.thickness = t
        self.add_operation(Extrusion(self._ring(p.ring), start=0.0, end=t))
        for h in p.holes:
            self.add_operation(
                Extrusion(self._ring(h), start=-0.5, end=t + 0.5, cut=True)
            )
        for f in dieline.folds:
            if name not in (f.parent, f.child):
                continue
            M = dieline.hinge_frame(f)
            anchor = make_anchor(
                f"fold_{f.child}" if f.parent == name else "fold",
                tuple(float(v) for v in M[:3, 3]),
                z_axis=tuple(float(v) for v in M[:3, 2]),
                x_axis=tuple(float(v) for v in M[:3, 0]),
            )
            self.add_anchor(anchor)
            spec = (Crease if f.parent == name else FoldEdge)(
                length=round(f.length, 4), angle=float(f.angle)
            )
            self.add_interface(spec, anchor)
        cx, cy = p.centroid
        self.add_anchor(make_anchor("face_in", (cx, cy, t)))
        self.add_anchor(make_anchor("face_out", (cx, cy, 0.0), z_down=True))
        self.paint(color or dieline.board.color)

    def _ring(self, ring):
        s = Sketch(self.xy())
        s.pencil.move_to(*ring[0])
        for x, y in ring[1:]:
            s.pencil.line_to(x, y)
        return s.pencil.close()


class FoldedPackage(Assembly):
    """Base of the folded boxes: ``self.dieline``, ``self.panels`` and the checks."""

    def _fold_up(
        self, dieline: Dieline, fold: float, prefix: str = "", place=None
    ) -> Dict[str, BoardPanel]:
        """Build the panels of ``dieline`` and fold them to ``fold`` (0..1).
        ``place = (at, z_axis, x_axis)`` grounds the root panel's ``face_in``
        anchor there (default: the root at the assembly origin)."""
        fold = float(fold)
        if not 0.0 <= fold <= 1.0:
            from .errors import PackagingError

            raise PackagingError(f"fold must be in 0..1, got {fold}")
        angles = dieline.fold_angles(fold)
        panels: Dict[str, BoardPanel] = {}
        root = BoardPanel(dieline, dieline.root)
        if prefix:
            root.name = StringParameter(value=prefix + dieline.root)
        panels[dieline.root] = root
        if place is None:
            self.ground(root)
        else:
            self.ground(
                root.anchor("face_in"), at=place[0], z_axis=place[1], x_axis=place[2]
            )
        for f in dieline.ordered_folds():
            child = BoardPanel(dieline, f.child)
            if prefix:
                child.name = StringParameter(value=prefix + f.child)
            panels[f.child] = child
            self.connect(
                child.interface("fold"),
                panels[f.parent].interface(f"fold_{f.child}"),
                angle=math.radians(angles[f.child]),
                limits=(0.0, math.radians(f.angle)),
            )
        return panels

    def _setup(
        self,
        dieline: Dieline,
        fold: float,
        requirements: Optional[Dict[str, Any]] = None,
    ) -> None:
        object.__setattr__(self, "_dieline", dieline)
        object.__setattr__(self, "_requirements", dict(requirements or {}))
        self.fold = float(fold)
        self.panels = self._fold_up(dieline, fold)

    @property
    def dieline(self) -> Dieline:
        return self.__dict__["_dieline"]

    def dielines(self) -> List[Dieline]:
        return [self.dieline]

    def __checks__(self):
        cache = self.__dict__.get("_check_cache")
        if cache is None:
            cache = []
            for dl in self.dielines():
                cache.extend(
                    package_checks(dl, **self.__dict__.get("_requirements", {}))
                )
            object.__setattr__(self, "_check_cache", cache)
        return list(cache)

    def dieline_svg(self, sheet=None) -> str:
        from .export import dieline_svg

        return dieline_svg(self, sheet)

    def dieline_dxf(self, sheet=None) -> str:
        from .export import dieline_dxf

        return dieline_dxf(self, sheet)

    @property
    def board_area(self) -> float:
        """Board area of the blank(s), m2."""
        return sum(dl.area for dl in self.dielines()) * 1e-6

    def __bom__(self) -> dict:
        """BOM data (common BOM contract): one die-cut blank per dieline."""
        dls = self.dielines()
        board = dls[0].board
        return {
            "procurement": "make",
            "process": "die-cut and folded",
            "material": board.name,
            "spec": ", ".join(dl.style for dl in dls),
            "board_area_m2": round(self.board_area, 5),
            "mass_g": round(sum(dl.weight_g() for dl in dls), 1),
            "cost": round(self.board_area * board.price_m2, 3),
        }
