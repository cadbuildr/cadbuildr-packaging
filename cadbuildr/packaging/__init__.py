"""cadbuildr-packaging: folding cartons and corrugated boxes, as dielines
plus folded 3D models.

* Board model (:mod:`.board`): corrugated flutes A/B/C/E/F and double walls
  (BC, EB) with caliper and ECT; folding boxboard (GC1/GC2/SBS/GD2) caliper
  by grammage; FEFCO Rec. 101 crease allowances; :data:`BOARDS`.
* Dielines (:mod:`.dieline`, :mod:`.styles`): panels, folds with the fold
  sequence, cut / crease / perforation / glue lines; derived cut contour,
  blank area, rule lengths, fold kinematics and collision samples.
* Corrugated boxes (FEFCO): :class:`RegularSlottedContainer` (0201),
  :class:`FullOverlapContainer` (0203), :class:`TelescopeBox` (0310),
  :class:`WrapAroundBlank` (0409), :class:`MailerBox` (0421),
  :class:`EcommerceMailer` (0427), :class:`CrashLockCase` (0711).
* Folding cartons (ECMA): :class:`ReverseTuckEndCarton` (A20.20),
  :class:`StraightTuckEndCarton` (A15.20), :class:`CrashLockCarton` (A60.20),
  :class:`CartonTray` (B tray), :class:`CartonSleeve`, :class:`SleeveAndTray`.
* Inserts: :class:`PartitionSet`, :class:`DieCutInsert`.
* Every box: ``fold`` 0..1 (revolute fold joints, flat to closed),
  ``dieline_svg()`` / ``dieline_dxf()`` (flatpack writers + CREASE / PERF /
  GLUE layers), ``__checks__`` (fold collisions, flap / glue-flap widths,
  McKee BCT), ``__bom__``.
* Nesting and costing: :func:`layout`, :func:`board_usage` (flatpack nesting
  on standard sheets, board area per box).
"""

from .board import (
    BOARDS,
    BOXBOARD_BULK,
    FLUTES,
    MACHINES,
    SHEET_SIZES,
    Board,
    Flute,
    boxboard_caliper,
    flute_caliper,
    resolve_board,
)
from .boxes import (
    CrashLockCase,
    EcommerceMailer,
    FullOverlapContainer,
    MailerBox,
    RegularSlottedContainer,
    TelescopeBox,
    WrapAroundBlank,
)
from .cartons import (
    CartonSleeve,
    CartonTray,
    CrashLockCarton,
    ReverseTuckEndCarton,
    SleeveAndTray,
    StraightTuckEndCarton,
)
from .checks import box_perimeter, mckee_bct, package_checks, required_bct
from .demos import MailerFoldDemo, RteCartonDemo
from .dieline import BlankPart, Dieline, Fold, Panel2D
from .errors import (
    DielineError,
    DimensionError,
    InsertError,
    PackagingError,
    UnknownBoard,
)
from .export import (
    blanks,
    board_usage,
    dieline_dxf,
    dieline_svg,
    layout,
    perforation_segments,
)
from .folded import BoardPanel, Crease, FoldedPackage, FoldEdge
from .inserts import DieCutInsert, PartitionSet, partition_strips
from . import styles

LIBRARY_ID = "packaging"
LIBRARY_NAME = "Packaging (cartons & corrugated boxes)"
LIBRARY_TAB = "Packaging"

TOOLBAR = {
    "tab": "Packaging",
    "sections": [
        {
            "id": "corrugated",
            "label": "Corrugated (FEFCO)",
            "items": [
                "RegularSlottedContainer",
                "FullOverlapContainer",
                "CrashLockCase",
                "TelescopeBox",
                "WrapAroundBlank",
                "MailerBox",
                "EcommerceMailer",
            ],
        },
        {
            "id": "cartons",
            "label": "Cartons (ECMA)",
            "items": [
                "ReverseTuckEndCarton",
                "StraightTuckEndCarton",
                "CrashLockCarton",
                "CartonTray",
                "CartonSleeve",
                "SleeveAndTray",
            ],
        },
        {
            "id": "inserts",
            "label": "Inserts",
            "items": ["PartitionSet", "DieCutInsert"],
        },
        {"id": "demos", "label": "Demos", "items": ["MailerFoldDemo", "RteCartonDemo"]},
    ],
}

__all__ = [
    "BOARDS",
    "BOXBOARD_BULK",
    "BlankPart",
    "Board",
    "BoardPanel",
    "CartonSleeve",
    "CartonTray",
    "CrashLockCarton",
    "CrashLockCase",
    "Crease",
    "DieCutInsert",
    "Dieline",
    "DielineError",
    "DimensionError",
    "EcommerceMailer",
    "FLUTES",
    "Flute",
    "Fold",
    "FoldEdge",
    "FoldedPackage",
    "FullOverlapContainer",
    "InsertError",
    "MACHINES",
    "MailerBox",
    "MailerFoldDemo",
    "PackagingError",
    "Panel2D",
    "PartitionSet",
    "RegularSlottedContainer",
    "ReverseTuckEndCarton",
    "RteCartonDemo",
    "SHEET_SIZES",
    "SleeveAndTray",
    "StraightTuckEndCarton",
    "TelescopeBox",
    "UnknownBoard",
    "WrapAroundBlank",
    "blanks",
    "board_usage",
    "box_perimeter",
    "boxboard_caliper",
    "dieline_dxf",
    "dieline_svg",
    "flute_caliper",
    "layout",
    "mckee_bct",
    "package_checks",
    "partition_strips",
    "perforation_segments",
    "required_bct",
    "resolve_board",
    "styles",
]
