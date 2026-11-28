"""Folding cartons (ECMA Code of Folding Carton Styles), folding boxboard.

Internal ``length x width x depth`` (mm): length and width at the tuck end,
depth between the two ends. Allowances as for corrugated (FEFCO Rec. 101,
one caliper per panel): for a 0.5 mm board they are half a millimetre.

* :class:`ReverseTuckEndCarton` — ECMA A20.20 (tuck flaps on opposite panels);
* :class:`StraightTuckEndCarton` — ECMA A15.20 (both tucks on the back panel);
* :class:`CrashLockCarton` — ECMA A60-family crash-lock (auto) bottom, tuck top;
* :class:`CartonTray` — ECMA B-series four-wall tray, corner flaps glued inside;
* :class:`CartonSleeve` — an open sleeve; :class:`SleeveAndTray` slides one
  over a tray (``fold`` 1 = sleeve home).

Tuck flaps get two dust flaps each and friction-lock nicks (the tuck crease
stops short of the panel edge; the remainder is cut, so the dust-flap
shoulder catches the tuck).
"""

from __future__ import annotations

import math
from typing import ClassVar, List

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.library import Num, OneOf, assembly

from . import styles
from .board import BOXBOARD_NAMES, DEFAULT_BOXBOARD, resolve_board
from .dieline import Dieline
from .folded import FoldedPackage

__all__ = [
    "CartonSleeve",
    "CartonTray",
    "CrashLockCarton",
    "ReverseTuckEndCarton",
    "SleeveAndTray",
    "StraightTuckEndCarton",
]

_Dim = Num(min=10, max=600, step=0.5, unit="mm")
_Fold = Num(min=0, max=1, step=0.05)
_Caliper = Num(min=0, max=2, step=0.01, unit="mm")

_ARGS = """
    Args:
        length: internal length L (mm, the longer side of the tuck end).
        width: internal width W (mm).
        depth: internal depth D between the two ends (mm).
        board: boxboard grade and grammage.
        caliper: measured caliper override (0 = from the grammage).
        fold: 0 = flat blank, 1 = closed (follows the fold sequence).
"""


class _Carton(FoldedPackage):
    def _make(self, dl: Dieline, board, fold) -> None:
        self.board = dl.board
        self.internal = dl.internal
        self._setup(dl, fold)
        root = self.panels[dl.root]
        cx, cy = dl.panels[dl.root].centroid
        root.add_anchor(make_anchor("panel_in", (cx, cy, dl.t)))


@assembly(
    category="Cartons/Tuck end",
    name="ECMA A20.20 reverse tuck end carton",
    standard="ECMA A20.20",
    configurations={
        "Cosmetics 50x30x120": dict(length=50, width=30, depth=120),
        "Tea 120x60x75 SBS": dict(length=120, width=60, depth=75, board="SBS 300 g/m2"),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class ReverseTuckEndCarton(_Carton):
    __doc__ = (
        "ECMA A20.20 reverse tuck end (RTE): glue flap, front, side, back, side; "
        "the top tuck hinges on the back panel, the bottom tuck on the front."
        + _ARGS
        + "        tuck: tuck-flap depth (0 = auto).\n"
        + "        perforated: a perforated tear line across the front panel.\n"
    )

    REVERSE: ClassVar[bool] = True

    def __init__(
        self,
        length: _Dim = 80,
        width: _Dim = 40,
        depth: _Dim = 120,
        board: OneOf[BOXBOARD_NAMES] = DEFAULT_BOXBOARD,
        caliper: _Caliper = 0,
        fold: _Fold = 1.0,
        tuck: Num(min=0, max=100, step=0.5, unit="mm") = 0,
        perforated: bool = False,
    ):
        b = resolve_board(board, caliper)
        dl = styles.tuck_end_carton(
            float(length),
            float(width),
            float(depth),
            b,
            reverse=self.REVERSE,
            tuck=float(tuck) or None,
            perforated=bool(perforated),
        )
        self._make(dl, b, fold)


@assembly(
    category="Cartons/Tuck end",
    name="ECMA A15.20 straight tuck end carton",
    standard="ECMA A15.20",
    configurations={
        "Box 80x40x120": dict(length=80, width=40, depth=120),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class StraightTuckEndCarton(ReverseTuckEndCarton):
    __doc__ = (
        "ECMA A15.20 straight tuck end (STE): both tucks hinge on the back "
        "panel, so the carton opens the same way at both ends."
        + _ARGS
        + "        tuck: tuck-flap depth (0 = auto).\n"
        + "        perforated: a perforated tear line across the front panel.\n"
    )
    REVERSE: ClassVar[bool] = False


@assembly(
    category="Cartons/Auto bottom",
    name="ECMA A60.20 crash-lock carton",
    standard="ECMA A60.20",
    configurations={
        "Bottle 70x70x180": dict(length=70, width=70, depth=180, board="SBS 400 g/m2"),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class CrashLockCarton(_Carton):
    __doc__ = (
        "ECMA A60-family crash-lock (auto) bottom carton with a reverse-tuck "
        "top: the bottom erects itself when the glued tube is squared." + _ARGS
    )

    def __init__(
        self,
        length: _Dim = 80,
        width: _Dim = 40,
        depth: _Dim = 120,
        board: OneOf[BOXBOARD_NAMES] = DEFAULT_BOXBOARD,
        caliper: _Caliper = 0,
        fold: _Fold = 1.0,
    ):
        b = resolve_board(board, caliper)
        self._make(
            styles.crash_lock_carton(float(length), float(width), float(depth), b),
            b,
            fold,
        )


@assembly(
    category="Cartons/Trays",
    name="ECMA B-series tray",
    standard="ECMA B-series",
    configurations={
        "Tray 150x100x30": dict(length=150, width=100, depth=30),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class CartonTray(_Carton):
    __doc__ = (
        "ECMA B-series four-wall tray: base, long walls with corner flaps "
        "glued inside the end walls. ``depth`` is the floor's inner face to the "
        "wall top." + _ARGS
    )

    def __init__(
        self,
        length: _Dim = 150,
        width: _Dim = 100,
        depth: _Dim = 30,
        board: OneOf[BOXBOARD_NAMES] = DEFAULT_BOXBOARD,
        caliper: _Caliper = 0,
        fold: _Fold = 1.0,
    ):
        b = resolve_board(board, caliper)
        self._make(
            styles.tray(
                float(length), float(width), float(depth), b, style="ECMA B tray"
            ),
            b,
            fold,
        )


@assembly(
    category="Cartons/Sleeves",
    name="ECMA sleeve",
    standard="ECMA sleeve",
    configurations={
        "Sleeve 150x100x30": dict(length=150, width=100, depth=30),
        "Flat (glued, unopened)": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class CartonSleeve(_Carton):
    __doc__ = (
        "An open sleeve (tube): bottom, side, top, side and a glue flap; "
        "``length`` along the tube, internal ``width x depth`` section." + _ARGS
    )

    def __init__(
        self,
        length: _Dim = 150,
        width: _Dim = 100,
        depth: _Dim = 30,
        board: OneOf[BOXBOARD_NAMES] = DEFAULT_BOXBOARD,
        caliper: _Caliper = 0,
        fold: _Fold = 1.0,
    ):
        b = resolve_board(board, caliper)
        self._make(styles.sleeve(float(length), float(width), float(depth), b), b, fold)


@assembly(
    category="Cartons/Sleeves",
    name="Sleeve and tray",
    configurations={
        "Gift box 150x100x30": dict(length=150, width=100, depth=30),
        "Half open": dict(fold=0.5),
    },
    bom={"procurement": "make"},
)
class SleeveAndTray(_Carton):
    """A B-series tray with a sleeve slid over it: the sleeve's inside is the
    tray's outside plus ``clearance``; ``fold`` folds both and slides the
    sleeve home (1 = closed).

    Args:
        length: internal length of the tray (mm).
        width: internal width of the tray (mm).
        depth: internal depth of the tray (mm).
        clearance: sleeve inside minus tray outside (mm, each side).
        board: boxboard grade.
        caliper: measured caliper override (0 = from the grammage).
        fold: 0 = both flat, 1 = tray folded and sleeve home.
    """

    def __init__(
        self,
        length: _Dim = 150,
        width: _Dim = 100,
        depth: _Dim = 30,
        clearance: Num(min=0, max=5, step=0.1, unit="mm") = 0.5,
        board: OneOf[BOXBOARD_NAMES] = DEFAULT_BOXBOARD,
        caliper: _Caliper = 0,
        fold: _Fold = 1.0,
    ):
        b = resolve_board(board, caliper)
        t, c = b.t, float(clearance)
        L, W, D = float(length), float(width), float(depth)
        tray = styles.tray(L, W, D, b, style="ECMA B tray")
        sl = styles.sleeve(L + 2 * t, W + 2 * t + 2 * c, D + t + c, b)
        self._make(tray, b, fold)
        object.__setattr__(self, "_sleeve", sl)
        bx, by = tray.panels[tray.root].centroid
        slide = (1.0 - float(fold)) * (L + 2 * t) * 0.75
        # the sleeve's tube axis (its +Y) along the tray length (+X); its
        # bottom's inside face under the tray floor
        sp = self._fold_up(
            sl,
            fold,
            prefix="sleeve_",
            place=((bx + slide, by, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
        )
        self.sleeve_panels = sp
        self.slide = slide

    @property
    def sleeve(self) -> Dieline:
        return self.__dict__["_sleeve"]

    def dielines(self) -> List[Dieline]:
        return [self.dieline, self.sleeve]
