"""Board model: corrugated flutes and walls, folding boxboard by grammage.

Every dieline reads one :class:`Board`: its **caliper** ``t`` sets the
crease-to-crease allowances, the 3D panel thickness and the McKee estimate;
its ``ect`` feeds the box compression estimate; ``min_flap`` /
``min_glue_flap`` feed the checks; ``as_sheet()`` turns it into a flatpack
:class:`~cadbuildr.flatpack.Sheet` for nesting and export.

Sources:

* Flute calipers (single-wall board thickness, mm) and flutes per metre:
  A 4.8 / 108, B 3.2 / 154, C 4.0 / 128, E 1.6 / 295, F 0.8 / 420 —
  "Corrugated fiberboard", flute-size table,
  https://en.wikipedia.org/wiki/Corrugated_fiberboard ; THIMM gives the
  European height ranges (A 4.0-5.0, C 3.1-3.9, B 2.2-3.0, E 1.0-1.8,
  F 0.6-0.9 mm), https://www.thimm.com/en/knowledge/corrugated-cardboard/ .
* Double wall = the sum of its two flutes (BC 7.2, EB 4.8 mm).
* Crease-to-crease allowances: FEFCO Recommendation No. 101 (July 2006),
  §6.3 — internal length / breadth = crease-centre distance minus **one**
  board thickness; internal height of a flap case = distance between the
  horizontal creases minus **two** thicknesses.
  https://www.fefco.org/sites/default/files/documents/RECOMMENDATIONS__101.pdf
* Folding boxboard (GC1) caliper: 300 g/m2 -> 475 um (Performa White GC1),
  500 um (White Peak GC1), i.e. a bulk of about 1.6 cm3/g,
  https://store.paper.co.uk/pub/pdfs/Performa-White-GC1-data-sheet-7-20.pdf .
* ECT grades: 32 / 44 / 48 ECT (lbf/in) are the Rule 41 / Item 222
  edge-crush grades (1 lbf/in = 0.1751 kN/m).

Estimated: the SBS bulk (1.3 cm3/g) and GD2 bulk (1.45 cm3/g); the
corrugated grammages (liners + medium x take-up factor); ``min_flap`` and
``min_glue_flap`` (shop practice: a corrugated manufacturer's joint of about
1.25 in / 30-35 mm, a carton glue flap of 12-15 mm); prices per m2.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, Optional, Tuple, Union

from cadbuildr.flatpack import Machine, Sheet

from .errors import UnknownBoard

LBF_PER_IN = 0.1751268  # kN/m per lbf/in


@dataclass(frozen=True)
class Flute:
    """One corrugated flute profile (single-wall board values)."""

    name: str
    caliper: float  # mm, single-wall combined board
    per_metre: int  # flutes per metre
    take_up: float  # medium length / board length (Estimated)

    @property
    def pitch(self) -> float:
        return 1000.0 / self.per_metre


FLUTES: Dict[str, Flute] = {
    f.name: f
    for f in (
        Flute("A", 4.8, 108, 1.56),
        Flute("B", 3.2, 154, 1.36),
        Flute("C", 4.0, 128, 1.48),
        Flute("E", 1.6, 295, 1.27),
        Flute("F", 0.8, 420, 1.25),
    )
}

# Boxboard bulk (cm3/g): caliper (um) = grammage (g/m2) x bulk.
BOXBOARD_BULK: Dict[str, float] = {
    "GC1": 1.6,  # folding boxboard, cited above
    "GC2": 1.55,  # Estimated
    "SBS": 1.3,  # solid bleached sulphate (GZ), Estimated
    "GD2": 1.45,  # white-lined chipboard, Estimated
}


def flute_caliper(flute: str) -> float:
    """Caliper (mm) of a single-wall flute (``"C"``) or a double wall (``"BC"``)."""
    try:
        return sum(FLUTES[f].caliper for f in flute)
    except KeyError:
        raise UnknownBoard(
            f"unknown flute {flute!r}: use {sorted(FLUTES)} or a double wall such as 'BC', 'EB'"
        ) from None


def boxboard_caliper(grammage: float, grade: str = "GC1") -> float:
    """Caliper (mm) of folding boxboard of ``grammage`` g/m2 (bulk table)."""
    if grade not in BOXBOARD_BULK:
        raise UnknownBoard(f"unknown boxboard grade {grade!r}: {sorted(BOXBOARD_BULK)}")
    if grammage <= 0:
        raise UnknownBoard(f"grammage must be > 0 g/m2, got {grammage}")
    return float(grammage) * BOXBOARD_BULK[grade] / 1000.0


@dataclass(frozen=True)
class Board:
    """A board grade as the dieline sees it.

    Args:
        name: table key.
        kind: ``"corrugated"`` or ``"boxboard"``.
        caliper: thickness ``t`` (mm).
        grammage: basis weight (g/m2), for weight and cost.
        ect: edge crush resistance (kN/m), 0 when not rated (boxboard).
        flute: flute(s) (``"C"``, ``"BC"``) or the boxboard grade (``"GC1"``).
        min_flap: narrowest flap that folds cleanly (mm).
        min_glue_flap: narrowest manufacturer's joint / glue flap (mm).
        price_m2: price per m2 (0 = unknown).
        color: display colour of the 3D panels.
    """

    name: str
    kind: str
    caliper: float
    grammage: float
    ect: float = 0.0
    flute: str = ""
    min_flap: float = 20.0
    min_glue_flap: float = 30.0
    price_m2: float = 0.0
    color: str = "#c49a6c"

    @property
    def t(self) -> float:
        return float(self.caliper)

    @property
    def ect_lbf_in(self) -> float:
        return self.ect / LBF_PER_IN

    def with_caliper(self, caliper: Optional[float]) -> "Board":
        """This board with a measured caliper (``None`` / ``0`` keeps it)."""
        if not caliper:
            return self
        if caliper <= 0:
            raise UnknownBoard(f"caliper must be > 0, got {caliper}")
        return replace(self, caliper=float(caliper))

    def with_ect(self, ect: Optional[float]) -> "Board":
        if not ect:
            return self
        return replace(self, ect=float(ect))

    def crease_allowance(self, axis: str = "L") -> float:
        """FEFCO Rec. 101 crease-to-crease allowance: ``t`` for a length or
        breadth panel, ``2 t`` for the height of a flap case."""
        return (2.0 if axis in ("H", "D") else 1.0) * self.t

    def as_sheet(self, size: Tuple[float, float] = (1600.0, 1200.0)) -> Sheet:
        """A flatpack :class:`~cadbuildr.flatpack.Sheet` of this board (nesting / export)."""
        density = self.grammage / self.t  # kg/m3 = (g/m2) / mm
        return Sheet(
            material=self.name,
            nominal=round(self.t, 3),
            measured=self.t,
            size_x=float(size[0]),
            size_y=float(size[1]),
            color=self.color,
            min_web=max(2.0, 1.5 * self.t),
            max_interference=0.0,
            density=density,
            price=self.price_m2 * size[0] * size[1] * 1e-6,
        )


_KRAFT = "#c49a6c"
_WHITE = "#ece8df"


def _corrugated(
    flute: str, ect_lbf: float, liner: float, medium: float, price: float
) -> Board:
    t = flute_caliper(flute)
    walls = len(flute)
    grammage = (walls + 1) * liner + sum(medium * FLUTES[f].take_up for f in flute)
    return Board(
        name=(
            f"{flute} flute {ect_lbf:g} ECT"
            if walls == 1
            else f"{flute} double wall {ect_lbf:g} ECT"
        ),
        kind="corrugated",
        caliper=t,
        grammage=round(grammage, 1),
        ect=round(ect_lbf * LBF_PER_IN, 3),
        flute=flute,
        min_flap=round(max(10.0, 5.0 * t), 1),
        min_glue_flap=30.0 if t < 6 else 35.0,
        price_m2=price,
        color=_KRAFT,
    )


def _boxboard(grade: str, grammage: float, price: float) -> Board:
    return Board(
        name=f"{grade} {grammage:g} g/m2",
        kind="boxboard",
        caliper=round(boxboard_caliper(grammage, grade), 3),
        grammage=float(grammage),
        ect=0.0,
        flute=grade,
        min_flap=8.0,
        min_glue_flap=12.0,
        price_m2=price,
        color=_WHITE,
    )


BOARDS: Dict[str, Board] = {
    b.name: b
    for b in (
        _corrugated("C", 32, 125, 112, 0.45),
        _corrugated("B", 32, 125, 112, 0.42),
        _corrugated("E", 32, 125, 112, 0.40),
        _corrugated("F", 32, 120, 100, 0.40),
        _corrugated("A", 44, 175, 127, 0.60),
        _corrugated("BC", 48, 150, 112, 0.75),
        _corrugated("EB", 48, 150, 112, 0.70),
        _boxboard("GC1", 300, 0.55),
        _boxboard("GC1", 350, 0.62),
        _boxboard("SBS", 300, 0.70),
        _boxboard("SBS", 400, 0.85),
        _boxboard("GD2", 400, 0.45),
    )
}

DEFAULT_CORRUGATED = "C flute 32 ECT"
DEFAULT_MAILER_BOARD = "E flute 32 ECT"
DEFAULT_BOXBOARD = "GC1 350 g/m2"

CORRUGATED_NAMES = [k for k, b in BOARDS.items() if b.kind == "corrugated"]
BOXBOARD_NAMES = [k for k, b in BOARDS.items() if b.kind == "boxboard"]


def resolve_board(
    board: Union[str, Board],
    caliper: Optional[float] = None,
    ect: Optional[float] = None,
) -> Board:
    """A :class:`Board` from a table key or an instance, with optional
    measured caliper / ECT overrides (``0`` / ``None`` keeps the table value)."""
    if isinstance(board, Board):
        base = board
    elif board in BOARDS:
        base = BOARDS[board]
    else:
        raise UnknownBoard(
            f"unknown board {board!r}: one of {sorted(BOARDS)} or a Board(...)"
        )
    return base.with_caliper(caliper).with_ect(ect)


# --------------------------------------------------------------------------- #
# Converting: sheet sizes and cutting machines
# --------------------------------------------------------------------------- #

# Standard sheet sizes (mm). Carton press sheets: ISO 216 B1 / B2 and the
# 70 x 100 cm format. Corrugated: Estimated flatbed die-cutter formats.
SHEET_SIZES: Dict[str, Tuple[float, float]] = {
    "B1 707 x 1000": (1000.0, 707.0),
    "B2 500 x 707": (707.0, 500.0),
    "70 x 100 cm": (1000.0, 700.0),
    "Corrugated 1200 x 800": (1200.0, 800.0),
    "Corrugated 1600 x 1200": (1600.0, 1200.0),
    "Corrugated 2000 x 1400": (2000.0, 1400.0),
    "Corrugated 2500 x 1600": (2500.0, 1600.0),
}


def resolve_sheet_size(size: Union[str, Tuple[float, float]]) -> Tuple[float, float]:
    if isinstance(size, str):
        if size not in SHEET_SIZES:
            raise UnknownBoard(f"unknown sheet size {size!r}: {sorted(SHEET_SIZES)}")
        return SHEET_SIZES[size]
    w, h = size
    if w <= 0 or h <= 0:
        raise UnknownBoard(f"sheet size must be positive, got {size}")
    return float(w), float(h)


# A steel-rule die cuts on the drawn line (no kerf, no relief): flatpack's
# "cnc" process with a zero bit exports nominal contours. Estimated speeds.
DIE_CUTTER = Machine(
    "Steel-rule die",
    process="cnc",
    kerf=0.0,
    bit_diameter=0.0,
    relief="none",
    clearance=0.0,
    cut_speed=1000.0,
    pierce_time=0.0,
)
SAMPLE_TABLE = Machine(
    "Digital cutting table",
    process="cnc",
    kerf=0.0,
    bit_diameter=0.0,
    relief="none",
    clearance=0.0,
    cut_speed=300.0,
    pierce_time=0.3,
    rate=90.0,
)
MACHINES: Dict[str, Machine] = {m.name: m for m in (DIE_CUTTER, SAMPLE_TABLE)}
