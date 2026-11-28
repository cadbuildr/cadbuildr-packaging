"""Demos: a 0427 mailer that folds closed with the ``fold`` slider, and a
reverse tuck end carton with its printable dieline.

::

    from cadbuildr.packaging.demos import MailerFoldDemo, RteCartonDemo
    show(MailerFoldDemo(fold=0.5))            # drag fold 0 -> 1 in the viewer
    open("rte.svg", "w").write(RteCartonDemo().dieline_svg())
"""

from __future__ import annotations

from cadbuildr.foundation.library import Num, assembly

from .boxes import EcommerceMailer
from .cartons import ReverseTuckEndCarton

__all__ = ["MailerFoldDemo", "RteCartonDemo"]


@assembly(
    category="Demos",
    name="Demo: 0427 mailer folding closed",
    configurations={
        "Flat": dict(fold=0.0),
        "Half": dict(fold=0.5),
        "Closed": dict(fold=1.0),
    },
)
class MailerFoldDemo(EcommerceMailer):
    """A FEFCO 0427 e-commerce mailer (250 x 180 x 80 inside, E flute): drag
    ``fold`` from 0 to 1 and the blank folds in its real sequence — front and
    rear walls, ears, side walls, the rolled front and sides, the tuck and
    dust flaps, then the lid.

    Args:
        fold: 0 = flat blank, 1 = closed.
    """

    def __init__(self, fold: Num(min=0, max=1, step=0.02) = 0.5):
        super().__init__(length=250, width=180, depth=80, fold=fold)


@assembly(
    category="Demos",
    name="Demo: reverse tuck end carton and dieline",
    configurations={"Closed": dict(fold=1.0), "Flat": dict(fold=0.0)},
)
class RteCartonDemo(ReverseTuckEndCarton):
    """An ECMA A20.20 reverse tuck end carton (80 x 40 x 120 inside, GC1
    350 g/m2) with a perforated tear line; ``dieline_svg()`` /
    ``dieline_dxf()`` give the printable dieline (CUT red, CREASE blue
    dashed, PERF green, GLUE yellow) on a B2 press sheet.

    Args:
        fold: 0 = flat blank, 1 = closed.
    """

    def __init__(self, fold: Num(min=0, max=1, step=0.05) = 1.0):
        super().__init__(length=80, width=40, depth=120, fold=fold, perforated=True)

    def dieline_svg(self, sheet="B2 500 x 707") -> str:
        return super().dieline_svg(sheet)

    def dieline_dxf(self, sheet="B2 500 x 707") -> str:
        return super().dieline_dxf(sheet)
