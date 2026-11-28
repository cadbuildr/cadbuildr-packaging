"""Corrugated boxes (FEFCO / ESBO International Fibreboard Case Code).

Every item takes the **internal** dimensions ``length x width x depth`` (mm),
a board, and ``fold`` (0 = flat blank, 1 = closed; the fold sequence runs
step by step in between). Each one has:

* ``self.dieline`` — the :class:`~cadbuildr.packaging.dieline.Dieline`
  (``dieline_svg()`` / ``dieline_dxf()`` export CUT / CREASE / PERF / GLUE);
* the folded 3D model — one :class:`~cadbuildr.packaging.folded.BoardPanel`
  per panel, revolute fold joints;
* ``__checks__`` — fold collisions, flap and glue-flap widths, McKee BCT
  against the stacking requirement (``content_mass``, ``stack``).

Codes: https://www.fefco.org/sites/default/files/documents/FEFCO_Codes_of_Designs.pdf
Allowances: FEFCO Recommendation No. 101 (see :mod:`.board`).
"""

from __future__ import annotations

from typing import ClassVar, List

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.library import Num, OneOf, assembly

from . import styles
from .board import (
    CORRUGATED_NAMES,
    DEFAULT_CORRUGATED,
    DEFAULT_MAILER_BOARD,
    resolve_board,
)
from .dieline import Dieline
from .folded import FoldedPackage

__all__ = [
    "CrashLockCase",
    "EcommerceMailer",
    "FullOverlapContainer",
    "MailerBox",
    "RegularSlottedContainer",
    "TelescopeBox",
    "WrapAroundBlank",
]

_COMMON = """
    Args:
        length: internal length L (mm, the longer side at the opening).
        width: internal width W (mm).
        depth: internal depth D (mm).
        board: board grade (flute and ECT).
        caliper: measured caliper override (0 = the table value).
        ect: edge crush override, kN/m (0 = the table value).
        fold: 0 = flat blank, 1 = closed (follows the fold sequence).
        content_mass: mass packed in one box (kg), for the stacking check.
        stack: boxes stacked (the bottom box carries stack - 1).
"""

_Dim = Num(min=20, max=2000, step=1, unit="mm")
_Fold = Num(min=0, max=1, step=0.05)
_Caliper = Num(min=0, max=15, step=0.1, unit="mm")
_Ect = Num(min=0, max=30, step=0.1, unit="kN/m")
_Mass = Num(min=0, max=100, step=0.5, unit="kg")
_Stack = Num(min=1, max=20, step=1)


class _CorrugatedBox(FoldedPackage):
    def _make(
        self,
        builder,
        length,
        width,
        depth,
        board,
        caliper,
        ect,
        fold,
        content_mass,
        stack,
        **kw,
    ):
        b = resolve_board(board, caliper, ect)
        dl = builder(float(length), float(width), float(depth), b, **kw)
        self.board = b
        self.internal = (float(length), float(width), float(depth))
        self._setup(
            dl, fold, dict(content_mass=float(content_mass), stack=int(round(stack)))
        )
        self._outer_anchors(dl)

    def _outer_anchors(self, dl: Dieline) -> None:
        """``floor`` (centre of the inside of the root panel, +Z into the box)."""
        root = self.panels[dl.root]
        p = dl.panels[dl.root]
        cx, cy = p.centroid
        root.add_anchor(make_anchor("floor", (cx, cy, dl.t)))


@assembly(
    category="Corrugated/Slotted",
    name="FEFCO 0201 regular slotted container",
    standard="FEFCO 0201",
    configurations={
        "Shipper 400x300x250 C flute": dict(length=400, width=300, depth=250),
        "Small 200x150x100 B flute": dict(
            length=200, width=150, depth=100, board="B flute 32 ECT"
        ),
        "Heavy 600x400x400 BC": dict(
            length=600,
            width=400,
            depth=400,
            board="BC double wall 48 ECT",
            content_mass=20,
            stack=5,
        ),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class RegularSlottedContainer(_CorrugatedBox):
    __doc__ = (
        "FEFCO 0201 RSC: four body panels in a row, a glued manufacturer's "
        "joint, top and bottom flaps (W + t) / 2 deep — the outer flaps meet "
        "in the middle, the inner flaps fold first." + _COMMON
    )

    def __init__(
        self,
        length: _Dim = 300,
        width: _Dim = 200,
        depth: _Dim = 150,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_CORRUGATED,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
    ):
        self._make(
            styles.fefco_0201,
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
        )


@assembly(
    category="Corrugated/Slotted",
    name="FEFCO 0203 full-overlap slotted container",
    standard="FEFCO 0203",
    configurations={
        "Long 600x200x200": dict(length=600, width=200, depth=200),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class FullOverlapContainer(_CorrugatedBox):
    __doc__ = (
        "FEFCO 0203 FOL: as the 0201, but the outer flaps are the full width "
        "(W + t) and lie one on the other — a double-thickness top and bottom "
        "for stacking or rough handling." + _COMMON
    )

    def __init__(
        self,
        length: _Dim = 400,
        width: _Dim = 180,
        depth: _Dim = 150,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_CORRUGATED,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
    ):
        self._make(
            styles.fefco_0203,
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
        )


@assembly(
    category="Corrugated/Ready-glued",
    name="FEFCO 0711 crash-lock bottom case",
    standard="FEFCO 0711",
    configurations={
        "300x200x150": dict(length=300, width=200, depth=150),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class CrashLockCase(_CorrugatedBox):
    __doc__ = (
        "FEFCO 0711 ready-glued case: RSC top flaps and a crash-lock (auto) "
        "bottom — two side flaps with a tongue and lugs that interlock, two end "
        "flaps with the pre-glued 45-degree crease and glue area (drawn on "
        "CREASE / GLUE). The 3D bottom closes as plain 90-degree flaps." + _COMMON
    )

    def __init__(
        self,
        length: _Dim = 300,
        width: _Dim = 200,
        depth: _Dim = 150,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_CORRUGATED,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
    ):
        self._make(
            styles.fefco_0711,
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
        )


@assembly(
    category="Corrugated/Folders",
    name="FEFCO 0409 wrap-around blank",
    standard="FEFCO 0409",
    configurations={
        "Book wrap 300x220x60": dict(
            length=300, width=220, depth=60, board="E flute 32 ECT"
        ),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class WrapAroundBlank(_CorrugatedBox):
    __doc__ = (
        "FEFCO 0409 wrap-around: the product lies on the bottom panel and the "
        "blank wraps round it — side, top, side, then the closing flap glued "
        "inside the bottom; end flaps close the two ends. ``length`` runs along "
        "the wrap axis." + _COMMON
    )

    def __init__(
        self,
        length: _Dim = 300,
        width: _Dim = 200,
        depth: _Dim = 80,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_CORRUGATED,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
    ):
        self._make(
            styles.fefco_0409,
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
        )


class _Mailer(_CorrugatedBox):
    REINFORCED: ClassVar[bool] = True

    def _mailer(
        self,
        length,
        width,
        depth,
        board,
        caliper,
        ect,
        fold,
        content_mass,
        stack,
        tear_strip,
    ):
        self._make(
            styles.mailer,
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
            reinforced=self.REINFORCED,
            tear_strip=bool(tear_strip),
        )


@assembly(
    category="Corrugated/Folders",
    name="FEFCO 0421 mailer box",
    standard="FEFCO 0421",
    configurations={
        "Small 200x150x50": dict(length=200, width=150, depth=50),
        "Flat blank": dict(fold=0.0),
    },
    bom={"procurement": "make"},
)
class MailerBox(_Mailer):
    __doc__ = (
        "FEFCO 0421 one-piece mailer: base, double side walls rolled over a "
        "spine with locking tabs into base slots, ears on the front and rear "
        "walls between the side layers, a lid on the rear wall with a front "
        "tuck flap. Single front wall, no lid dust flaps (the top corners stay "
        "open)."
        + _COMMON
        + "        tear_strip: perforated tear line across the lid.\n"
    )
    REINFORCED: ClassVar[bool] = False

    def __init__(
        self,
        length: _Dim = 250,
        width: _Dim = 180,
        depth: _Dim = 80,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_MAILER_BOARD,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
        tear_strip: bool = False,
    ):
        self._mailer(
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
            tear_strip,
        )


@assembly(
    category="Corrugated/Folders",
    name="FEFCO 0427 die-cut mailer",
    standard="FEFCO 0427",
    configurations={
        "E-commerce 250x180x80": dict(length=250, width=180, depth=80),
        "Shoe box 330x200x110 B flute": dict(
            length=330, width=200, depth=110, board="B flute 32 ECT"
        ),
        "Pizza style 300x300x50": dict(length=300, width=300, depth=50),
        "Flat blank": dict(fold=0.0),
        "Half folded": dict(fold=0.5),
    },
    bom={"procurement": "make"},
)
class EcommerceMailer(_Mailer):
    __doc__ = (
        "FEFCO 0427 die-cut mailer (the e-commerce / pizza-style box): as the "
        "0421 with a double (rolled) front wall and lid dust flaps that close "
        "the top corners; side walls lock with tabs into base slots, no tape "
        "or glue."
        + _COMMON
        + "        tear_strip: perforated tear line across the lid.\n"
    )
    REINFORCED: ClassVar[bool] = True

    def __init__(
        self,
        length: _Dim = 250,
        width: _Dim = 180,
        depth: _Dim = 80,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_MAILER_BOARD,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
        tear_strip: bool = False,
    ):
        self._mailer(
            length,
            width,
            depth,
            board,
            caliper,
            ect,
            fold,
            content_mass,
            stack,
            tear_strip,
        )


@assembly(
    category="Corrugated/Telescope",
    name="FEFCO 0310 telescope box (lid and base)",
    standard="FEFCO 0310",
    configurations={
        "Full telescope 300x200x100": dict(length=300, width=200, depth=100),
        "Shallow lid": dict(length=300, width=200, depth=100, lid_depth=40),
        "Lid lifted": dict(fold=0.6),
    },
    bom={"procurement": "make"},
)
class TelescopeBox(_CorrugatedBox):
    """FEFCO 0310-style telescope box: two trays, the lid's inside equal to
    the base's outside plus ``clearance``; the lid comes down over the base
    as ``fold`` reaches 1 (both trays fold up on the way).

    Args:
        length: internal length of the base (mm).
        width: internal width of the base (mm).
        depth: internal depth of the base (mm).
        lid_depth: lid depth (0 = full telescope, the base depth).
        clearance: gap between the base outside and the lid inside (mm, each side).
        board: board grade.
        caliper: measured caliper override (0 = table value).
        ect: edge crush override, kN/m (0 = table value).
        fold: 0 = both blanks flat, 1 = closed.
        content_mass: mass packed (kg), for the stacking check.
        stack: boxes stacked.
    """

    def __init__(
        self,
        length: _Dim = 300,
        width: _Dim = 200,
        depth: _Dim = 100,
        lid_depth: Num(min=0, max=2000, step=1, unit="mm") = 0,
        clearance: Num(min=0, max=10, step=0.5, unit="mm") = 1.0,
        board: OneOf[CORRUGATED_NAMES] = DEFAULT_CORRUGATED,
        caliper: _Caliper = 0,
        ect: _Ect = 0,
        fold: _Fold = 1.0,
        content_mass: _Mass = 0,
        stack: _Stack = 1,
    ):
        b = resolve_board(board, caliper, ect)
        base, lid = styles.telescope(
            float(length),
            float(width),
            float(depth),
            b,
            lid_depth=float(lid_depth) or None,
            clearance=float(clearance),
        )
        self.board = b
        self.internal = (float(length), float(width), float(depth))
        self._setup(
            base, fold, dict(content_mass=float(content_mass), stack=int(round(stack)))
        )
        self._outer_anchors(base)
        object.__setattr__(self, "_lid", lid)
        t = b.t
        lx, ly = lid.panels[lid.root].centroid
        bx, by = base.panels[base.root].centroid
        top = float(depth) + t  # base wall top (the floor's outer face is z = 0)
        lift = (1.0 - float(fold)) * (lid.internal[2] + 60.0)
        # the lid's inside face rests on the base wall tops, upside down
        lid_panels = self._fold_up(
            lid,
            fold,
            prefix="lid_",
            place=((bx, by, top + lift), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)),
        )
        self.lid_panels = lid_panels
        self.lid_lift = lift

    @property
    def lid(self) -> Dieline:
        return self.__dict__["_lid"]

    def dielines(self) -> List[Dieline]:
        return [self.dieline, self.lid]
